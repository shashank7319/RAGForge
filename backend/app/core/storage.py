"""
RAGForge File Storage Manager

Handles safe, server-generated local file storage with:
- Organization and knowledge-base directory isolation
- Safe server-generated UUID file naming
- SHA-256 hash calculation during streaming
- File-size validation and upload limits
- File cleanup on deletion
"""

import hashlib
import shutil
import uuid
from pathlib import Path
from typing import BinaryIO

from app.core.config import settings
from app.core.exceptions import RAGForgeException
from app.core.logging import get_logger

logger = get_logger(__name__)


class StorageError(RAGForgeException):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message=message, error_code="STORAGE_ERROR", status_code=status_code)


class FileStorageManager:
    """Manages file storage operations on local filesystem."""

    def __init__(self, base_path: str | Path | None = None):
        self.base_path = Path(base_path or settings.file_storage_path).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def sanitize_filename(filename: str) -> str:
        """Sanitize filename to prevent null bytes, control chars, and path traversal."""
        import re

        clean = Path(filename).name.replace("\x00", "").strip()
        clean = re.sub(r"[\r\n\t]", "", clean)
        return clean or "document"

    def _get_kb_directory(self, organization_id: uuid.UUID, knowledge_base_id: uuid.UUID) -> Path:
        """Returns isolated storage directory for an organization's knowledge base."""
        kb_dir = self.base_path / str(organization_id) / str(knowledge_base_id)
        kb_dir.mkdir(parents=True, exist_ok=True)
        return kb_dir

    def save_file(
        self,
        file_obj: BinaryIO,
        filename: str,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
        max_size_bytes: int | None = None,
    ) -> tuple[Path, int, str]:
        """
        Stream and save an uploaded file with safe server-generated UUID filename.

        Returns:
            tuple[Path, int, str]: (absolute_file_path, file_size_bytes, sha256_hash)
        """
        # Validate extension
        suffix = Path(filename).suffix.lstrip(".").lower()
        allowed = (
            settings.file_allowed_extensions
            if isinstance(settings.file_allowed_extensions, list)
            else [settings.file_allowed_extensions]
        )
        if suffix not in allowed:
            raise StorageError(
                f"File extension '{suffix}' not allowed. Allowed extensions: {', '.join(allowed)}",
                status_code=400,
            )

        max_bytes = max_size_bytes or (settings.file_max_size_mb * 1024 * 1024)
        kb_dir = self._get_kb_directory(organization_id, knowledge_base_id)

        # Generate safe server filename: <uuid>.<ext>
        safe_filename = f"{uuid.uuid4().hex}.{suffix}"
        dest_path = kb_dir / safe_filename

        hasher = hashlib.sha256()
        total_bytes = 0

        try:
            with open(dest_path, "wb") as buffer:
                while True:
                    chunk = file_obj.read(1024 * 1024)  # 1MB chunks
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > max_bytes:
                        raise StorageError(
                            f"File size exceeds maximum limit of {settings.file_max_size_mb}MB",
                            status_code=413,
                        )
                    hasher.update(chunk)
                    buffer.write(chunk)
        except Exception:
            # Clean up partial file on failure
            if dest_path.exists():
                dest_path.unlink()
            raise

        file_hash = hasher.hexdigest()
        logger.info(
            "File saved successfully",
            extra={
                "organization_id": str(organization_id),
                "knowledge_base_id": str(knowledge_base_id),
                "path": str(dest_path),
                "size_bytes": total_bytes,
                "file_hash": file_hash,
            },
        )
        return dest_path, total_bytes, file_hash

    def delete_file(self, file_path: Path | str) -> bool:
        """Safely delete a stored document file."""
        path = Path(file_path).resolve()
        try:
            # Security: ensure file is inside base_path
            if self.base_path not in path.parents:
                logger.warning("Attempted path traversal deletion", extra={"path": str(path)})
                return False

            if path.exists():
                path.unlink()
                logger.info("File deleted from storage", extra={"path": str(path)})
                return True
            return False
        except Exception as exc:
            logger.error("Failed to delete file", extra={"path": str(path), "error": str(exc)})
            return False

    def delete_kb_directory(self, organization_id: uuid.UUID, knowledge_base_id: uuid.UUID) -> bool:
        """Delete entire knowledge base directory."""
        kb_dir = self.base_path / str(organization_id) / str(knowledge_base_id)
        if kb_dir.exists():
            shutil.rmtree(kb_dir, ignore_errors=True)
            return True
        return False


# Singleton instance
storage_manager = FileStorageManager()
