from __future__ import annotations

import io
import json
import os
import uuid
from pathlib import Path, PurePosixPath
from typing import Protocol


def safe_key(key: str) -> str:
    path = PurePosixPath(key)
    if path.is_absolute() or ".." in path.parts or "\\" in key:
        raise ValueError("Storage keys must be relative paths without traversal")
    return str(path)


class Store(Protocol):
    def read(self, key: str) -> bytes: ...
    def write(self, key: str, data: bytes) -> None: ...
    def exists(self, key: str) -> bool: ...
    def list(self, prefix: str) -> list[str]: ...


class FileStore:
    """Persistent volume filesystem, or explicit test/fallback directory."""

    def __init__(self, root: str | Path):
        self.root = Path(root)

    def path(self, key: str) -> Path:
        return self.root / safe_key(key)

    def read(self, key: str) -> bytes:
        return self.path(key).read_bytes()

    def write(self, key: str, data: bytes) -> None:
        target = self.path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        # UC volumes support regular file writes. Commit markers are written last;
        # readers verify their hashes and never consume uncommitted batches.
        if str(self.root).replace("\\", "/").startswith("/Volumes/"):
            target.write_bytes(data)
        else:
            temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
            temporary.write_bytes(data)
            os.replace(temporary, target)

    def exists(self, key: str) -> bool:
        return self.path(key).is_file()

    def list(self, prefix: str) -> list[str]:
        root = self.path(prefix)
        if not root.exists():
            return []
        return sorted(p.relative_to(self.root).as_posix() for p in root.rglob("*") if p.is_file())


class VolumeAPIStore:
    """External-ingestion fallback: write directly to UC without a local dataset."""

    def __init__(self, root: str, client=None):
        from databricks.sdk import WorkspaceClient

        self.client = client or WorkspaceClient()
        if not root.startswith("/Volumes/"):
            raise ValueError("A fully qualified /Volumes/catalog/schema/volume path is required")
        self.root = root.rstrip("/")

    def path(self, key: str) -> str:
        return f"{self.root}/{safe_key(key)}"

    def read(self, key: str) -> bytes:
        response = self.client.files.download(self.path(key))
        if response.contents is None:
            raise OSError("Empty response from Databricks Files API")
        with response.contents as stream:
            return stream.read()

    def write(self, key: str, data: bytes) -> None:
        path = self.path(key)
        self.client.files.create_directory(str(PurePosixPath(path).parent))
        self.client.files.upload(path, io.BytesIO(data), overwrite=True)

    def exists(self, key: str) -> bool:
        from databricks.sdk.errors import NotFound

        try:
            self.client.files.get_metadata(self.path(key))
            return True
        except NotFound:
            return False

    def list(self, prefix: str) -> list[str]:
        from databricks.sdk.errors import NotFound

        result = []

        def walk(path):
            try:
                entries = self.client.files.list_directory_contents(path)
                for item in entries:
                    if item.is_directory:
                        walk(item.path)
                    else:
                        result.append(item.path[len(self.root) + 1:])
            except NotFound:
                return

        walk(self.path(prefix))
        return sorted(result)


def read_json(store: Store, key: str):
    return json.loads(store.read(key))


def write_json(store: Store, key: str, value) -> None:
    store.write(key, json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode())
