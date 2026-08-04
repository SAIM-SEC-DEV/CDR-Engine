"""
FORGE - Enterprise CDR (Content Disarm & Reconstruction) Engine
Abstract base class for file reconstructors.
"""

from abc import ABC, abstractmethod
from typing import Tuple, List


class Reconstructor(ABC):
    """
    Abstract base class for file reconstruction strategies.
    
    Subclasses must implement the reconstruct method to sanitize
    potentially malicious files while preserving their usability.
    """

    @abstractmethod
    def reconstruct(self, file_path: str) -> Tuple[str, List[str]]:
        """
        Reconstruct/sanitize a file to remove potential threats.
        
        Args:
            file_path: Path to the file to reconstruct
            
        Returns:
            Tuple of (safe_file_path, list_of_changes_made)
            
        Raises:
            ReconstructionError: If reconstruction fails
        """
        pass

    @classmethod
    @abstractmethod
    def supported_mime_types(cls) -> List[str]:
        """
        Return list of MIME types this reconstructor supports.
        
        Returns:
            List of supported MIME type strings
        """
        pass


class ReconstructionError(Exception):
    """Exception raised when file reconstruction fails."""

    def __init__(self, message: str, original_error: Exception | None = None):
        super().__init__(message)
        self.original_error = original_error
