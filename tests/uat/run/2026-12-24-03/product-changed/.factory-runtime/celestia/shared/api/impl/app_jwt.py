"""RS256 JSON Web Token for a GitHub App, signed with the standard library only."""

import base64
import binascii
import hashlib
import json
from datetime import datetime, timedelta

# GitHub refuses a JWT whose `iat` is ahead of its own clock; dating it 60 s back absorbs clock drift.
ISSUED_AT_BACKDATE = timedelta(seconds=60)
# GitHub accepts at most 10 minutes; 9 leaves room for drift on the other side.
LIFETIME = timedelta(minutes=9)
# DER prefix of the DigestInfo for SHA-256 (RFC 8017, section 9.2, note 1).
SHA256_DIGEST_INFO = bytes.fromhex("3031300d060960864801650304020105000420")
# AlgorithmIdentifier of rsaEncryption (RFC 8017, appendix A.1), as PKCS#8 wraps an RSA key.
RSA_ENCRYPTION_ALGORITHM = bytes.fromhex("06092a864886f70d0101010500")
PKCS1_LABEL = "RSA PRIVATE KEY"
PKCS8_LABEL = "PRIVATE KEY"
_INTEGER, _OCTET_STRING, _SEQUENCE = 0x02, 0x04, 0x30


def app_jwt(private_key_pem: str, app_id: int, now: datetime) -> str:
    """A JWT that authenticates as the App, for minting installation tokens."""
    issued_at = int((now - ISSUED_AT_BACKDATE).timestamp())
    header = {"alg": "RS256", "typ": "JWT"}
    claims = {"iat": issued_at, "exp": int((now + LIFETIME).timestamp()), "iss": str(app_id)}
    signing_input = f"{_encode_json(header)}.{_encode_json(claims)}"
    modulus, private_exponent = _private_key(private_key_pem)
    return f"{signing_input}.{_base64url(_sign(signing_input.encode('ascii'), modulus, private_exponent))}"


def _sign(message: bytes, modulus: int, private_exponent: int) -> bytes:
    """RSASSA-PKCS1-v1_5 with SHA-256 (RFC 8017, section 8.2.1)."""
    size = (modulus.bit_length() + 7) // 8
    digest_info = SHA256_DIGEST_INFO + hashlib.sha256(message).digest()
    padding = b"\xff" * (size - len(digest_info) - 3)
    encoded = b"\x00\x01" + padding + b"\x00" + digest_info
    signature = pow(int.from_bytes(encoded, "big"), private_exponent, modulus)
    return signature.to_bytes(size, "big")


def _private_key(pem: str) -> tuple[int, int]:
    """Modulus and private exponent from an unencrypted PKCS#1 or PKCS#8 RSA PEM; else `ValueError`."""
    lines = [line.strip() for line in pem.strip().splitlines()]
    if len(lines) < 3 or lines[0] not in (f"-----BEGIN {PKCS1_LABEL}-----", f"-----BEGIN {PKCS8_LABEL}-----"):
        raise ValueError("the App key is not an unencrypted RSA private key PEM")
    try:
        der = base64.b64decode("".join(lines[1:-1]), validate=True)
        if PKCS1_LABEL not in lines[0]:
            # PrivateKeyInfo: version, algorithm, then the PKCS#1 key inside an OCTET STRING.
            _, algorithm, (tag, der) = _children(_read(der, _SEQUENCE))[:3]
            if algorithm[1] != RSA_ENCRYPTION_ALGORITHM or tag != _OCTET_STRING:
                raise ValueError("not rsaEncryption")
        children = _children(_read(der, _SEQUENCE))
        if any(tag != _INTEGER for tag, _ in children):
            raise ValueError("not an RSAPrivateKey")
        fields = [int.from_bytes(value, "big") for _, value in children]
        # RSAPrivateKey: version, modulus, publicExponent, privateExponent, …
        modulus, private_exponent = fields[1], fields[3]
    except IndexError, ValueError, binascii.Error:
        raise ValueError("the App key is not an unencrypted RSA private key PEM") from None
    if not 0 < private_exponent < modulus:
        raise ValueError("the App key is not an unencrypted RSA private key PEM")
    return modulus, private_exponent


def _read(der: bytes, tag: int) -> bytes:
    found, value, _ = _element(der, 0)
    if found != tag:
        raise ValueError("the App key is not an RSA private key")
    return value


def _children(der: bytes) -> list[tuple[int, bytes]]:
    children, offset = [], 0
    while offset < len(der):
        tag, value, offset = _element(der, offset)
        children.append((tag, value))
    return children


def _element(der: bytes, offset: int) -> tuple[int, bytes, int]:
    tag, length, offset = der[offset], der[offset + 1], offset + 2
    if length & 0x80:
        count = length & 0x7F
        length, offset = int.from_bytes(der[offset : offset + count], "big"), offset + count
    if offset + length > len(der):
        raise ValueError("DER element runs past the end")
    return tag, der[offset : offset + length], offset + length


def _encode_json(document: dict[str, object]) -> str:
    return _base64url(json.dumps(document, separators=(",", ":")).encode("utf-8"))


def _base64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")
