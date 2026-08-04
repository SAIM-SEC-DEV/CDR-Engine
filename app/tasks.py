"""
FORGE - Enterprise CDR (Content Disarm & Reconstruction) Engine
Celery tasks for asynchronous file scanning and reconstruction.
"""

import os
import json
from datetime import datetime
from typing import Tuple, List, Optional, Dict, Any

from sqlalchemy.orm import Session

from app.celery_app import celery_app
from app.config import get_settings
from app.database import SessionLocal
from app.models import Job, JobStatus
from app.reconstructors.base import Reconstructor, ReconstructionError
from app.reconstructors.pdf import PDFReconstructor
from app.reconstructors.office import OfficeReconstructor

settings = get_settings()

# Registry of supported reconstructors by MIME type
RECONSTRUCTOR_REGISTRY: Dict[str, type[Reconstructor]] = {}

# Register PDF reconstructor
for mime_type in PDFReconstructor.supported_mime_types():
    RECONSTRUCTOR_REGISTRY[mime_type] = PDFReconstructor

# Register Office reconstructor
for mime_type in OfficeReconstructor.supported_mime_types():
    RECONSTRUCTOR_REGISTRY[mime_type] = OfficeReconstructor


def get_clamd_connection():
    """
    Establish a connection to ClamAV daemon.
    Tries Unix socket first, falls back to TCP if unavailable.
    
    Returns:
        ClamD connection object (Unix or TCP)
        
    Raises:
        Exception: If ClamAV is not reachable
    """
    import clamd
    
    # Try Unix socket first
    if os.path.exists(settings.CLAMD_UNIX_SOCKET):
        try:
            cd = clamd.ClamdUnixSocket(path=settings.CLAMD_UNIX_SOCKET)
            cd.ping()
            return cd
        except Exception:
            pass

    # Fallback to TCP
    cd = clamd.ClamdNetworkSocket(host=settings.CLAMD_TCP_HOST, port=settings.CLAMD_TCP_PORT)
    cd.ping()
    return cd


def detect_mime_type(file_path: str) -> str:
    """
    Detect the MIME type of a file using python-magic.
    
    Args:
        file_path: Path to the file
        
    Returns:
        MIME type string
    """
    import magic
    mime = magic.Magic(mime=True)
    return mime.from_file(file_path)


def scan_file(file_path: str) -> Tuple[bool, List[str]]:
    """
    Scan a file using ClamAV.
    
    Args:
        file_path: Path to the file to scan
        
    Returns:
        Tuple of (is_malicious, list_of_signatures)
    """
    cd = get_clamd_connection()
    scan_result = cd.scan(file_path)

    # Parse scan result
    for path, (status_flag, reason) in scan_result.items():
        if status_flag == "FOUND":
            return True, [reason]
        elif status_flag == "OK":
            return False, []

    # Default to safe if no clear result
    return False, []


def get_reconstructor_for_mime_type(mime_type: str) -> Optional[type[Reconstructor]]:
    """
    Get the appropriate reconstructor class for a given MIME type.
    
    Args:
        mime_type: The MIME type of the file
        
    Returns:
        Reconstructor class or None if not supported
    """
    return RECONSTRUCTOR_REGISTRY.get(mime_type)


def reconstruct_file(file_path: str, mime_type: str) -> Tuple[Optional[str], List[str], bool]:
    """
    Reconstruct a file if a reconstructor is available for its MIME type.
    
    Args:
        file_path: Path to the file to reconstruct
        mime_type: MIME type of the file
        
    Returns:
        Tuple of (reconstructed_file_path, changes_log, success)
    """
    reconstructor_class = get_reconstructor_for_mime_type(mime_type)
    
    if not reconstructor_class:
        return None, ["No reconstructor available for this MIME type"], False
    
    try:
        reconstructor = reconstructor_class()
        safe_path, changes_log = reconstructor.reconstruct(file_path)
        return safe_path, changes_log, True
    except ReconstructionError as e:
        return None, [f"Reconstruction failed: {str(e)}"], False
    except Exception as e:
        return None, [f"Unexpected error during reconstruction: {str(e)}"], False


@celery_app.task(bind=True, max_retries=3)
def scan_file_task(self, job_id: int, file_path: str, filename: str) -> dict:
    """
    Celery task to scan a file for malware and reconstruct if necessary.
    
    Args:
        job_id: The database ID of the job
        file_path: Path to the file to scan
        filename: Original filename
        
    Returns:
        Dictionary with scan and reconstruction results
    """
    db = SessionLocal()
    try:
        # Update job status to PROCESSING
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found")
        
        job.status = JobStatus.PROCESSING.value
        job.file_path = file_path
        db.commit()
        
        # Detect MIME type
        mime_type = detect_mime_type(file_path)
        job.mime_type = mime_type
        db.commit()
        
        # Scan file with ClamAV
        is_malicious, signatures = scan_file(file_path)
        
        # Update job with initial scan results
        job.is_malicious = is_malicious
        job.signatures = json.dumps(signatures)
        db.commit()
        
        # Initialize reconstruction tracking
        reconstruction_applied = False
        reconstructed_file_path = None
        reconstruction_changes: List[str] = []
        post_reconstruction_safe: Optional[bool] = None
        
        # If file is malicious and we have a reconstructor for this MIME type, reconstruct it
        if is_malicious:
            reconstructor_class = get_reconstructor_for_mime_type(mime_type)
            if reconstructor_class:
                print(f"File is malicious. Applying {reconstructor_class.__name__} reconstruction...")
                
                safe_path, changes_log, success = reconstruct_file(file_path, mime_type)
                
                if success and safe_path:
                    reconstruction_applied = True
                    reconstructed_file_path = safe_path
                    reconstruction_changes = changes_log
                    
                    # Update job with reconstruction info
                    job.reconstructed_file_path = safe_path
                    job.reconstruction_changes = json.dumps(changes_log)
                    job.reconstruction_applied = True
                    db.commit()
                    
                    # Rescan the reconstructed file to confirm safety
                    print(f"Rescanning reconstructed file: {safe_path}")
                    post_is_malicious, post_signatures = scan_file(safe_path)
                    post_reconstruction_safe = not post_is_malicious
                    job.post_reconstruction_scan = post_reconstruction_safe
                    
                    # Update signatures if new threats found (unlikely but possible)
                    if post_is_malicious:
                        print(f"WARNING: Reconstructed file still contains threats: {post_signatures}")
                        # Append to existing signatures
                        all_signatures = signatures + post_signatures
                        job.signatures = json.dumps(all_signatures)
                    
                    db.commit()
                else:
                    reconstruction_changes = changes_log
                    print(f"Reconstruction failed or not applicable: {changes_log}")
            else:
                reconstruction_changes = [f"No reconstructor available for MIME type: {mime_type}"]
                print(f"No reconstructor available for MIME type: {mime_type}")
        
        # Finalize job status
        job.status = JobStatus.COMPLETED.value
        job.completed_at = datetime.utcnow()
        db.commit()
        
        # Cleanup temporary input file (but keep reconstructed file)
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
            # Remove temp directory if empty
            temp_dir = os.path.dirname(file_path)
            if temp_dir and os.path.exists(temp_dir) and not os.listdir(temp_dir):
                os.rmdir(temp_dir)
        except Exception as e:
            print(f"Warning: Failed to cleanup temp file: {e}")
        
        # Build reconstruction result
        reconstruction_result = None
        if reconstruction_applied or reconstruction_changes:
            reconstruction_result = {
                "applied": reconstruction_applied,
                "safe_file_path": reconstructed_file_path,
                "changes_log": reconstruction_changes,
                "post_reconstruction_safe": post_reconstruction_safe,
            }
        
        return {
            "job_id": job_id,
            "filename": filename,
            "mime_type": mime_type,
            "is_malicious": is_malicious,
            "signatures": signatures,
            "safe": not is_malicious,
            "reconstruction": reconstruction_result,
            "status": JobStatus.COMPLETED.value,
        }
        
    except Exception as exc:
        # Update job status to FAILED
        try:
            job = db.query(Job).filter(Job.id == job_id).first()
            if job:
                job.status = JobStatus.FAILED.value
                job.completed_at = datetime.utcnow()
                db.commit()
        except Exception:
            pass
        
        # Retry logic
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))
        
        raise
    finally:
        db.close()
