"""Content-addressed artifact storage (architecture.md §5; deployment.md D-2).

Files are named by their SHA-256, so a caller can never choose a path (no traversal) and identical
content is stored once. `LocalArtifactStore` now; a Supabase-backed store can replace it later.
"""

import re
from pathlib import Path

from labeltwin.domain.hashing import sha256_hex

_HEX = re.compile(r"^[0-9a-f]{64}$")
_EXT = re.compile(r"^[a-z0-9]{1,8}$")


class ArtifactNotFound(FileNotFoundError):
    pass


class LocalArtifactStore:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, digest: str, ext: str) -> Path:
        if not _HEX.match(digest) or not _EXT.match(ext):
            raise ValueError("invalid artifact reference")
        return self.root / digest[:2] / f"{digest}.{ext}"

    def put(self, data: bytes, ext: str) -> str:
        """Store bytes; returns 'sha256:<hex>'."""
        digest = sha256_hex(data)
        path = self._path(digest, ext)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return f"sha256:{digest}"

    def get(self, ref: str, ext: str) -> bytes:
        digest = ref.removeprefix("sha256:")
        path = self._path(digest, ext)
        if not path.exists():
            raise ArtifactNotFound(ref)
        data = path.read_bytes()
        if sha256_hex(data) != digest:  # a tampered file on disk is not silently served
            raise ArtifactNotFound(f"{ref} failed its integrity check")
        return data
