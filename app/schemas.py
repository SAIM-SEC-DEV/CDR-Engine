"""
FORGE - Enterprise CDR (Content Disarm & Reconstruction) Engine
Pydantic schemas for API request/response validation.
"""

from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel


class ScanResult(BaseModel):
    """Represents the result of a ClamAV scan."""
    
    malicious: bool
    signatures: List[str]


class ReconstructionResult(BaseModel):
    """Represents the result of file reconstruction."""
    
    applied: bool
    safe_file_path: Optional[str] = None
    changes_log: Optional[List[str]] = None
    post_reconstruction_safe: Optional[bool] = None


class UploadReport(BaseModel):
    """Represents the full report returned after file scanning completes."""
    
    filename: str
    mime_type: str
    scan_result: ScanResult
    safe: bool
    reconstruction: Optional[ReconstructionResult] = None


class JobResponse(BaseModel):
    """Response model for job creation."""
    
    job_id: int
    status: str
    
    class Config:
        from_attributes = True


class JobStatusResponse(BaseModel):
    """Response model for job status queries."""
    
    job_id: int
    filename: str
    status: str
    mime_type: Optional[str] = None
    is_malicious: Optional[bool] = None
    signatures: Optional[List[str]] = None
    safe: Optional[bool] = None
    reconstruction_applied: Optional[bool] = None
    reconstructed_file_path: Optional[str] = None
    reconstruction_changes: Optional[List[str]] = None
    post_reconstruction_scan: Optional[bool] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class HealthResponse(BaseModel):
    """Health check response model."""
    
    status: str
    service: str
    version: str


class ErrorResponse(BaseModel):
    """Error response model."""
    
    detail: str
