from pathlib import Path
from typing import Protocol

from app.core.config import get_settings


class Storage(Protocol):
    def save_file(self, key: str, data: bytes) -> None: ...
    def get_file(self, key: str) -> bytes: ...
    def get_url(self, key: str) -> str: ...


class LocalStorage:
    """Filesystem backend. Swap for S3 later without changing resume code."""

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        if not key or key.startswith("/") or ".." in Path(key).parts:
            raise ValueError("Invalid storage key")
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("Invalid storage key")
        return path

    def save_file(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def get_file(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def get_url(self, key: str) -> str:
        return str(self._path(key))


def get_storage() -> Storage:
    return LocalStorage(Path(get_settings().storage_dir))
