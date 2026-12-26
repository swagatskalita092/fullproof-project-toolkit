"""File contents on local disk, stored once per distinct content."""

import hashlib
import os
import tempfile
from pathlib import Path
from typing import BinaryIO, Iterator

CHUNK_SIZE = 64 * 1024


class StagedUpload:
    """An upload being received; it becomes stored content only when published."""

    def __init__(self, folder: Path):
        self._file = tempfile.NamedTemporaryFile(dir=folder, delete=False)
        self._hash = hashlib.sha256()
        self.path = Path(self._file.name)
        self.size = 0

    @property
    def digest(self) -> str:
        return self._hash.hexdigest()

    def write(self, chunk: bytes) -> None:
        self._file.write(chunk)
        self._hash.update(chunk)
        self.size += len(chunk)

    def finish(self) -> None:
        self._file.flush()
        os.fsync(self._file.fileno())
        self._file.close()

    def discard(self) -> None:
        self._file.close()
        self.path.unlink(missing_ok=True)


class BlobStorage:
    def __init__(self, root: Path):
        self.root = root
        self.incoming = root / "incoming"
        self.incoming.mkdir(parents=True, exist_ok=True)

    def publish(self, upload: StagedUpload) -> None:
        os.replace(upload.path, self.root / upload.digest)

    def open(self, digest: str) -> BinaryIO:
        return (self.root / digest).open("rb")

    def delete(self, digest: str) -> None:
        (self.root / digest).unlink(missing_ok=True)


def iterate(handle: BinaryIO) -> Iterator[bytes]:
    with handle:
        while chunk := handle.read(CHUNK_SIZE):
            yield chunk
