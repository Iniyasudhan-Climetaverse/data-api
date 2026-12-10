"""
save_upload() - saves one uploaded file to disk, safely.

Checks:
  * the file name ends with an allowed extension
  * the file is not empty and not bigger than MAX_UPLOAD_BYTES
  * the first bytes look like that file type (a .docx really is a .docx, ...)

The file is first written as "<name>.part" and renamed only when all checks pass,
so a failed upload never leaves a broken file behind.
"""
from __future__ import annotations

import re
from pathlib import Path

from fastapi import UploadFile

from app.core.errors import BadRequestError

CHUNK_SIZE = 1024 * 1024   # read 1 MB at a time

# First bytes of each file type. None = no check (plain text such as .csv).
FILE_SIGNATURES: dict[str, tuple[bytes, ...] | None] = {
    ".docx": (b"PK\x03\x04",),          # .docx and .xlsx are zip files
    ".xlsx": (b"PK\x03\x04",),
    ".sav": (b"$FL2", b"$FL3"),          # SPSS .sav (FL3 = compressed .sav)
    ".csv": None,
}


def clean_file_name(name: str) -> str:
    """Keep only the file name (no folders) and only safe characters."""
    name = Path(name or "").name
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name) or "file"


def extension_of(name: str) -> str:
    return Path(name or "").suffix.lower()


async def save_upload(upload: UploadFile, dest: Path, allowed_extensions: list[str], max_bytes: int) -> int:
    """Save `upload` to `dest`. Returns the size in bytes. Raises BadRequestError (400) on a bad file."""
    original_name = Path(upload.filename or "").name
    ext = extension_of(original_name)
    if ext not in allowed_extensions:
        allowed = " or ".join(allowed_extensions)
        raise BadRequestError(f"Please upload a {allowed} file (got '{original_name or 'no name'}').")

    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = dest.with_name(dest.name + ".part")
    size = 0
    first_bytes = b""
    try:
        with open(temp, "wb") as fh:
            while chunk := await upload.read(CHUNK_SIZE):
                if not first_bytes:
                    first_bytes = chunk[:8]
                size += len(chunk)
                if size > max_bytes:
                    raise BadRequestError("The file is larger than the allowed upload size.")
                fh.write(chunk)

        if size == 0:
            raise BadRequestError(f"'{original_name}' is empty.")
        signatures = FILE_SIGNATURES.get(ext)
        if signatures and not first_bytes.startswith(signatures):
            raise BadRequestError(f"'{original_name}' does not look like a real {ext} file.")

        temp.replace(dest)   # all checks passed: put the file in place
    finally:
        temp.unlink(missing_ok=True)
    return size
