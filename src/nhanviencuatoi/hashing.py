"""One digest everywhere."""

import hashlib


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def text_digest(data: bytes) -> str:
    """The same for a Windows and a Unix checkout of one file."""
    return sha256(data.replace(b"\r\n", b"\n"))
