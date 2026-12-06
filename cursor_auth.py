"""Resolve Cursor access token from local desktop stores (read-only)."""
from __future__ import annotations

import base64
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT / "_vendor"
if VENDOR.is_dir() and str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))


def _appdata() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Cursor"


def _candidate_auth_files() -> list[Path]:
    home = Path.home()
    return [
        _appdata() / "auth.json",
        home / ".cursor" / "auth.json",
        home / ".config" / "cursor" / "auth.json",
    ]


def _state_db() -> Path:
    return _appdata() / "User" / "globalStorage" / "state.vscdb"


def _looks_like_jwt(value: str) -> bool:
    return value.count(".") == 2 and not value.startswith("cursor-safe-storage:")


def _token_from_auth_json(path: Path) -> str | None:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    for key in ("accessToken", "access_token", "token"):
        val = raw.get(key)
        if isinstance(val, str) and _looks_like_jwt(val):
            return val
    tokens = raw.get("tokens")
    if isinstance(tokens, dict):
        for key in ("access_token", "accessToken", "token"):
            val = tokens.get(key)
            if isinstance(val, str) and _looks_like_jwt(val):
                return val
    return None


def _dpapi_unprotect(data: bytes) -> bytes:
    import ctypes
    import ctypes.wintypes as wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_char)),
        ]

    blob_in = DATA_BLOB(len(data), ctypes.create_string_buffer(data, len(data)))
    blob_out = DATA_BLOB()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    if not crypt32.CryptUnprotectData(
        ctypes.byref(blob_in),
        None,
        None,
        None,
        None,
        0,
        ctypes.byref(blob_out),
    ):
        raise OSError("CryptUnprotectData failed")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def _os_crypt_key() -> bytes:
    local_state = _appdata() / "Local State"
    raw = json.loads(local_state.read_text(encoding="utf-8"))
    b64 = (raw.get("os_crypt") or {}).get("encrypted_key")
    if not b64:
        raise RuntimeError("Local State missing os_crypt.encrypted_key")
    wrapped = base64.b64decode(b64)
    if not wrapped.startswith(b"DPAPI"):
        raise RuntimeError("encrypted_key missing DPAPI prefix")
    return _dpapi_unprotect(wrapped[5:])


def _decrypt_safe_storage(value: str) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    prefix = "cursor-safe-storage:v1:"
    if not value.startswith(prefix):
        raise RuntimeError("not cursor-safe-storage")
    blob = base64.b64decode(value[len(prefix) :])
    if len(blob) < 3 + 12 + 16:
        raise RuntimeError("safeStorage blob too short")
    if blob[:3] not in (b"v10", b"v11"):
        raise RuntimeError(f"unsupported safeStorage version {blob[:3]!r}")
    key = _os_crypt_key()
    nonce = blob[3:15]
    ct_and_tag = blob[15:]
    plain = AESGCM(key).decrypt(nonce, ct_and_tag, None)
    return plain.decode("utf-8")


def _token_from_state_db() -> tuple[str | None, str | None]:
    db = _state_db()
    if not db.exists():
        return None, "state.vscdb missing"
    try:
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        try:
            row = con.execute(
                "SELECT value FROM ItemTable WHERE key = ?",
                ("cursorAuth/accessToken",),
            ).fetchone()
            email_row = con.execute(
                "SELECT value FROM ItemTable WHERE key = ?",
                ("cursorAuth/cachedEmail",),
            ).fetchone()
        finally:
            con.close()
    except sqlite3.Error as exc:
        return None, f"sqlite read failed: {exc}"
    if not row or row[0] is None:
        return None, "cursorAuth/accessToken missing"
    value = row[0]
    if isinstance(value, bytes):
        try:
            value = value.decode("utf-8")
        except UnicodeDecodeError:
            return None, "token bytes not utf-8"
    value = str(value)
    email = None
    if email_row and email_row[0] is not None:
        email = str(email_row[0])
    if value.startswith("cursor-safe-storage:"):
        try:
            value = _decrypt_safe_storage(value)
        except Exception as exc:  # noqa: BLE001
            return None, f"decrypt failed: {type(exc).__name__}: {exc}"
    if not _looks_like_jwt(value):
        return None, "token shape not JWT after unlock"
    return value, email


def resolve_token() -> tuple[str | None, dict[str, Any]]:
    meta: dict[str, Any] = {"sources_tried": []}
    for path in _candidate_auth_files():
        meta["sources_tried"].append(str(path))
        if not path.exists():
            continue
        token = _token_from_auth_json(path)
        if token:
            meta["source"] = str(path)
            return token, meta
    token, note = _token_from_state_db()
    meta["sources_tried"].append(str(_state_db()))
    if token:
        meta["source"] = "state.vscdb"
        if note and "@" in note:
            meta["email"] = note
        return token, meta
    meta["error"] = note or "no usable Cursor access token found"
    return None, meta
