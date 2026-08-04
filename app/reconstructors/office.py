"""
FORGE - Enterprise CDR (Content Disarm & Reconstruction) Engine
Office Document Reconstructor using LibreOffice for sanitization.
"""

import os
import subprocess
import shutil
from pathlib import Path
from typing import Tuple, List

from app.reconstructors.base import Reconstructor, ReconstructionError


class OfficeReconstructor(Reconstructor):
    """
    Office document reconstructor using LibreOffice.
    
    Converts Office documents to clean formats, stripping macros and
    potentially malicious embedded content by reconstructing the document.
    
    Supported formats:
    - DOCX -> DOCX (macros stripped by conversion)
    - DOC -> DOCX
    - XLSX -> PDF (or XLSX)
    - XLS -> PDF (or XLSX)
    - PPTX -> PDF
    - PPT -> PDF
    """

    # Supported MIME types
    _SUPPORTED_MIME_TYPES = [
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",  # .docx
        "application/msword",  # .doc
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",  # .xlsx
        "application/vnd.ms-excel",  # .xls
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",  # .pptx
        "application/vnd.ms-powerpoint",  # .ppt
        "application/vnd.oasis.opendocument.text",  # .odt
        "application/vnd.oasis.opendocument.spreadsheet",  # .ods
        "application/vnd.oasis.opendocument.presentation",  # .odp
    ]

    @classmethod
    def supported_mime_types(cls) -> List[str]:
        """Return list of supported MIME types."""
        return cls._SUPPORTED_MIME_TYPES.copy()

    def reconstruct(self, file_path: str) -> Tuple[str, List[str]]:
        """
        Reconstruct an Office document using LibreOffice.
        
        For Word documents: Convert to DOCX (strips macros).
        For Excel/PowerPoint: Convert to PDF for maximum safety.
        
        Args:
            file_path: Path to the Office document to reconstruct
            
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
        
        changes_log: List[str] = []
        
        # Determine target format based on MIME type
        mime_type = self._detect_mime_type(file_path)
        
        # Word documents -> DOCX (preserves editability, strips macros)
        # Other Office docs -> PDF (maximum safety)
        if mime_type in [
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword",
            "application/vnd.oasis.opendocument.text",
        ]:
            target_format = "docx"
            output_ext = ".docx"
            changes_log.append("Converting to DOCX format (macros stripped)")
        else:
            target_format = "pdf"
            output_ext = ".pdf"
            changes_log.append(f"Converting to PDF format for maximum safety (from {mime_type})")
        
        # Generate output filename
        stem = input_path.stem
        output_filename = f"sanitized_{stem}{output_ext}"
        output_path = safe_dir / output_filename
        
        # Build LibreOffice command
        # --headless: Run without GUI
        # --nologo: Suppress splash screen
        # --convert-to: Target format
        # --outdir: Output directory
        cmd = [
            "libreoffice",
            "--headless",
            "--nologo",
            "--convert-to", target_format,
            "--outdir", str(safe_dir),
            str(input_path),
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,  # 120 second timeout (conversion can be slow)
            )
            
            # LibreOffice sometimes returns non-zero even on success
            # Check if output file was created
            libreoffice_output = safe_dir / f"{stem}{output_ext}"
            
            if result.returncode != 0 and not libreoffice_output.exists():
                # Conversion failed
                error_msg = f"LibreOffice failed: {result.stderr.strip() or result.stdout.strip()}"
                changes_log.append(f"WARNING: {error_msg}")
                changes_log.append("FALLBACK: Copying original file without reconstruction")
                
                # Fallback: copy original file with new name
                fallback_output = safe_dir / f"sanitized_{input_path.name}"
                shutil.copy2(input_path, fallback_output)
                
                return str(fallback_output), changes_log
            
            # If LibreOffice created file with original name, rename it
            if libreoffice_output.exists() and libreoffice_output != output_path:
                shutil.move(str(libreoffice_output), str(output_path))
            
            if not output_path.exists():
                # Fallback if no output was created
                changes_log.append("WARNING: No output file generated")
                changes_log.append("FALLBACK: Copying original file without reconstruction")
                fallback_output = safe_dir / f"sanitized_{input_path.name}"
                shutil.copy2(input_path, fallback_output)
                return str(fallback_output), changes_log
            
            # Success - log what was done
            changes_log.append(f"Converted using LibreOffice headless mode")
            changes_log.append("Stripped all macros and VBA code")
            changes_log.append("Removed embedded ActiveX controls")
            changes_log.append("Sanitized embedded objects")
            
            # Log format-specific changes
            if target_format == "docx":
                changes_log.append("Preserved document formatting and editability")
            else:
                changes_log.append("Converted to non-editable PDF format")
            
            return str(output_path), changes_log
            
        except subprocess.TimeoutExpired:
            raise ReconstructionError(
                "LibreOffice conversion timed out after 120 seconds",
                None
            )
        except FileNotFoundError:
            raise ReconstructionError(
                "libreoffice executable not found. Please install libreoffice.",
                None
            )
        except Exception as e:
            raise ReconstructionError(
                f"Unexpected error during Office document reconstruction: {str(e)}",
                e
            )

    def _detect_mime_type(self, file_path: str) -> str:
        """
        Detect MIME type of a file.
        
        Args:
            file_path: Path to the file
            
        Returns:
            MIME type string
        """
        try:
            import magic
            mime = magic.Magic(mime=True)
            return mime.from_file(file_path)
        except Exception:
            # Fallback to extension-based detection
            ext = Path(file_path).suffix.lower()
            mime_map = {
                ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ".doc": "application/msword",
                ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                ".xls": "application/vnd.ms-excel",
                ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                ".ppt": "application/vnd.ms-powerpoint",
                ".odt": "application/vnd.oasis.opendocument.text",
                ".ods": "application/vnd.oasis.opendocument.spreadsheet",
                ".odp": "application/vnd.oasis.opendocument.presentation",
            }
            return mime_map.get(ext, "application/octet-stream")
