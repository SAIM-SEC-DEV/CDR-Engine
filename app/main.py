"""
FORGE - Enterprise CDR (Content Disarm & Reconstruction) Engine
Main FastAPI application entry point.
"""

import os
import json
import tempfile
from typing import Optional

from fastapi import FastAPI, File, UploadFile, HTTPException, status, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db, init_db
from app.models import Job, JobStatus
from app.schemas import (
    HealthResponse,
    ErrorResponse,
    JobResponse,
    JobStatusResponse,
    ScanResult,
    UploadReport,
)
from app.tasks import scan_file_task

settings = get_settings()

# Create FastAPI application
app = FastAPI(
    title="FORGE CDR Engine",
    description="Enterprise Content Disarm & Reconstruction Engine with Async Processing",
    version=settings.APP_VERSION,
)


@app.on_event("startup")
async def startup_event() -> None:
    """Initialize database on startup."""
    init_db()


# =============================================================================
# API Endpoints
# =============================================================================


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["System"],
    summary="Health Check",
)
async def health_check() -> HealthResponse:
    """
    Perform a health check on the FORGE CDR Engine.
    
    Returns:
        Health status information
    """
    return HealthResponse(
        status="healthy",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
    )


@app.post(
    "/upload",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["CDR"],
    summary="Upload File for Scanning",
    responses={
        400: {"model": ErrorResponse, "description": "Bad request (e.g., no file)"},
        413: {"model": ErrorResponse, "description": "File too large"},
        503: {"model": ErrorResponse, "description": "Service unavailable"},
    },
)
async def upload_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """
    Upload a file for asynchronous virus scanning.
    
    The file will be:
    1. Saved to a temporary directory
    2. A job record will be created in the database
    3. The scan task will be enqueued to Celery
    4. A job_id will be returned for status tracking
    
    Args:
        file: The uploaded file (multipart/form-data)
        db: Database session
        
    Returns:
        JSON response with job_id and status PENDING
        
    Raises:
        HTTPException: If file is missing, too large, or service unavailable
    """
    # Validate file is provided
    if not file or not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No file provided",
        )
    
    # Read file content to check size
    content = await file.read()
    file_size = len(content)
    
    if file_size > settings.MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum size is {settings.MAX_FILE_SIZE // (1024 * 1024)}MB",
        )
    
    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty file uploaded",
        )
    
    # Create temporary file
    temp_dir = tempfile.mkdtemp(prefix="forge_cdr_")
    temp_file_path = os.path.join(temp_dir, file.filename or "uploaded_file")
    
    try:
        # Write file to temporary location
        with open(temp_file_path, "wb") as f:
            f.write(content)
        
        # Create job record in database
        job = Job(
            filename=file.filename or "unknown",
            status=JobStatus.PENDING.value,
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        
        # Enqueue Celery task
        scan_file_task.delay(
            job_id=job.id,
            file_path=temp_file_path,
            filename=file.filename or "unknown",
        )
        
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content={
                "job_id": job.id,
                "status": JobStatus.PENDING.value,
            },
        )
        
    except HTTPException:
        # Clean up temp file on error
        try:
            if os.path.exists(temp_file_path):
                os.remove(temp_file_path)
            if os.path.exists(temp_dir):
                os.rmdir(temp_dir)
        except Exception:
            pass
        raise
    except Exception as e:
        # Clean up temp file on error
        try:
            if os.path.exists(temp_file_path):
                os.remove(temp_file_path)
            if os.path.exists(temp_dir):
                os.rmdir(temp_dir)
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing file: {str(e)}",
        )


@app.get(
    "/status/{job_id}",
    response_model=JobStatusResponse,
    tags=["CDR"],
    summary="Get Job Status",
    responses={
        404: {"model": ErrorResponse, "description": "Job not found"},
    },
)
async def get_job_status(
    job_id: int,
    db: Session = Depends(get_db),
) -> JobStatusResponse:
    """
    Get the status and results of a file scanning job.
    
    Args:
        job_id: The ID of the job to query
        db: Database session
        
    Returns:
        Job status and results (if complete)
        
    Raises:
        HTTPException: If job is not found
    """
    job = db.query(Job).filter(Job.id == job_id).first()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job {job_id} not found",
        )
    
    # Parse signatures from JSON string if present
    signatures: Optional[list] = None
    if job.signatures:
        try:
            signatures = json.loads(job.signatures)
        except (json.JSONDecodeError, TypeError):
            signatures = [job.signatures] if isinstance(job.signatures, str) else None
    
    # Build safe flag
    safe: Optional[bool] = None
    if job.is_malicious is not None:
        safe = not job.is_malicious
    
    return JobStatusResponse(
        job_id=job.id,
        filename=job.filename,
        status=job.status,
        mime_type=job.mime_type,
        is_malicious=job.is_malicious,
        signatures=signatures,
        safe=safe,
        created_at=job.created_at,
        completed_at=job.completed_at,
    )


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(app, host="0.0.0.0", port=8000)
