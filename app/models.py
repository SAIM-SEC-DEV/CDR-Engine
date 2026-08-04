"""
FORGE - Enterprise CDR (Content Disarm & Reconstruction) Engine
Database models.
"""

from datetime import datetime
from enum import Enum
from typing import Optional, List

from sqlalchemy import String, Boolean, DateTime, Text, ForeignKey, Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """SQLAlchemy declarative base."""
    pass


class JobStatus(str, Enum):
    """Enumeration of possible job statuses."""
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class Job(Base):
    """Represents a file scanning job in the database."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default=JobStatus.PENDING.value)
    mime_type: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    
    # Scan results
    is_malicious: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    signatures: Mapped[Optional[List[str]]] = mapped_column(Text, nullable=True)  # JSON encoded list
    
    # Reconstruction results
    reconstructed_file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    reconstruction_changes: Mapped[Optional[List[str]]] = mapped_column(Text, nullable=True)  # JSON encoded list
    reconstruction_applied: Mapped[Optional[bool]] = mapped_column(Boolean, default=False)
    post_reconstruction_scan: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)  # Rescan result
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    def __repr__(self) -> str:
        return f"<Job(id={self.id}, filename='{self.filename}', status='{self.status}')>"
