import hashlib
import hmac
import secrets
from base64 import urlsafe_b64decode, urlsafe_b64encode

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_SALT_BYTES = 16
_PREFIX = "scrypt"

# One throwaway hash so a missing user still costs a scrypt verification.
_DUMMY_HASH = None


def _b64(raw: bytes) -> str:
    return urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return urlsafe_b64decode(value + padding)


def hash_password(password: str) -> str:
    """Return a scrypt string. The plaintext password is not retained."""
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    return f"{_PREFIX}${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def _dummy_hash() -> str:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password(secrets.token_urlsafe(32))
    return _DUMMY_HASH


def _digest_for(password: str, stored: str) -> bytes | None:
    parts = stored.split("$")
    if len(parts) != 6 or parts[0] != _PREFIX:
        return None
    try:
        n = int(parts[1])
        r = int(parts[2])
        p = int(parts[3])
        salt = _b64decode(parts[4])
        expected = _b64decode(parts[5])
    except (ValueError, TypeError):
        return None
    if n != _SCRYPT_N or r != _SCRYPT_R or p != _SCRYPT_P or not salt or not expected:
        return None
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=len(expected))


def verify_password(password: str, stored: str | None) -> bool:
    """Compare a password with a stored scrypt string in constant time."""
    candidate = stored if stored else _dummy_hash()
    actual = _digest_for(password, candidate)
    if actual is None:
        actual = _digest_for(password, _dummy_hash())
        return False
    parts = candidate.split("$")
    try:
        expected = _b64decode(parts[5])
    except (ValueError, IndexError, TypeError):
        return False
    if len(actual) != len(expected):
        return False
    matched = hmac.compare_digest(actual, expected)
    if stored is None:
        return False
    return matched
