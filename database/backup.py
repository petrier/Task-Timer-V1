"""Database backup helpers."""

import os
import sqlite3
import tempfile
from io import BytesIO


def create_db_backup(db_path) -> BytesIO:
    fd, tmp_path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    try:
        src = sqlite3.connect(db_path)
        dst = sqlite3.connect(tmp_path)
        src.backup(dst)
        dst.close()
        src.close()
        with open(tmp_path, 'rb') as f:
            buffer = BytesIO(f.read())
    finally:
        os.unlink(tmp_path)
    buffer.seek(0)
    return buffer
