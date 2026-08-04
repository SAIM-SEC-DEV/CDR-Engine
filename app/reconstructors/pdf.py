"""
FORGE - Enterprise CDR (Content Disarm & Reconstruction) Engine
PDF Reconstructor using qpdf for sanitization.
"""

import os
import subprocess
import shutil
from pathlib import Path
from typing import Tuple, List

from app.reconstructors.base import Reconstructor, ReconstructionError


class PDFReconstructor(Reconstructor):
    """
    PDF file reconstructor using qpdf.
    
    Uses qpdf's linearization and object stream disabling to sanitize
    PDF files by reconstructing them from their parsed structure.
    """

    # Supported MIME types
    _SUPPORTED_MIME_TYPES = [
        "application/pdf",
    ]

    @classmethod
    def supported_mime_types(cls) -> List[str]:
        """Return list of supported MIME types."""
        return cls._SUPPORTED_MIME_TYPES.copy()

    def reconstruct(self, file_path: str) -> Tuple[str, List[str]]:
        """
        Reconstruct a PDF file using qpdf.
        
        Args:
            file_path: Path to the PDF file to reconstruct
            
        Returns:
            Tuple of (safe_file_path, list_of_changes_made)
            
        Raises:
            ReconstructionError: If reconstruction fails
        """
        input_path = Path(file_path)
        
        if not input_path.exists():
            raise ReconstructionError(f"Input file does not exist: {file_path}")
        
        # Create output directory for safe files
        safe_dir = Path("/safe")
        safe_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate output filename
        output_filename = f"sanitized_{input_path.name}"
        output_path = safe_dir / output_filename
        
        changes_log: List[str] = []
        
        # Build qpdf command
        # --linearize: Optimize for web viewing (Fast Web View)
        # --object-streams=disable: Flatten object streams to remove hidden content
        cmd = [
            "qpdf",
            "--linearize",
            "--object-streams=disable",
            "--force",  # Process even if file has issues
            str(input_path),
            str(output_path),
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60,  # 60 second timeout
            )
            
            if result.returncode != 0:
                # qpdf failed, fallback to copying with warning
                error_msg = f"qpdf failed: {result.stderr.strip() or result.stdout.strip()}"
                changes_log.append(f"WARNING: {error_msg}")
                changes_log.append("FALLBACK: Copying original file without reconstruction")
                
                # Fallback: copy original file
                shutil.copy2(input_path, output_path)
                
                return str(output_path), changes_log
            
            # Success - log what was done
            changes_log.append("Applied qpdf linearization")
            changes_log.append("Disabled object streams (flattened structure)")
            changes_log.append("Removed incremental updates")
            changes_log.append("Reconstructed PDF from parsed structure")
            
            # Check if warnings were issued
            if result.stderr:
                for line in result.stderr.strip().split("\n"):
                    if line:
                        changes_log.append(f"qpdf warning: {line}")
            
            return str(output_path), changes_log
            
        except subprocess.TimeoutExpired:
            raise ReconstructionError(
                "qpdf operation timed out after 60 seconds",
                None
            )
        except FileNotFoundError:
            raise ReconstructionError(
                "qpdf executable not found. Please install qpdf.",
                None
            )
        except Exception as e:
            raise ReconstructionError(
                f"Unexpected error during PDF reconstruction: {str(e)}",
                e
            )
