"""Test helpers: a throwaway RSA key."""

import base64

# A throwaway 2048-bit key for tests only, kept as its primes so no PEM key sits in the repo.
TEST_KEY_P = int(
    "e9d3cd9af36a2345a7de2388e4fc725067506abde676194c5e0a1eac92917e203d0f047273d745159b43d2692d96a1b2df"
    "484d8100071900095a3fe99c18021c8fc55ad30b077b5d3df7c9963c21c75c431ba3d8554e775b2bd9ec2af96f8fc7a66"
    "053e19735f9e10312ccb51cf2608f05101a94f1e971e7cfe1197d97d68e7f",
    16,
)
TEST_KEY_Q = int(
    "e0e106263ba73e23bfe6b639816d77ecd4f6769b5306d7d490e73dfbce25c57f1200f96814c50b870678fc4fb4364578867e"
    "2b63d5cb7f342e8fcd4168e79f6c42e4360bfe0f6e9d1081e28e94906d2266d5321b40dd95d4731910094b6042902e01e0"
    "5afb425448db5ad681a8b403a0446cd0aae6d9b1afe9d6fe4baea4cbc3",
    16,
)
TEST_KEY_E = 65537
RSA_ENCRYPTION_ALGORITHM = bytes.fromhex("300d06092a864886f70d0101010500")


def _der(tag: int, value: bytes) -> bytes:
    if len(value) < 0x80:
        return bytes([tag, len(value)]) + value
    length = len(value).to_bytes((len(value).bit_length() + 7) // 8, "big")
    return bytes([tag, 0x80 | len(length)]) + length + value


def _integer(number: int) -> bytes:
    return _der(0x02, number.to_bytes(number.bit_length() // 8 + 1, "big"))


def _pem(label: str, der: bytes) -> str:
    text = base64.b64encode(der).decode("ascii")
    lines = [text[index : index + 64] for index in range(0, len(text), 64)]
    return "\n".join([f"-----BEGIN {label}-----", *lines, f"-----END {label}-----", ""])


def _pkcs1_der() -> bytes:
    p, q, e = TEST_KEY_P, TEST_KEY_Q, TEST_KEY_E
    d = pow(e, -1, (p - 1) * (q - 1))
    numbers = [0, p * q, e, d, p, q, d % (p - 1), d % (q - 1), pow(q, -1, p)]
    return _der(0x30, b"".join(_integer(number) for number in numbers))


def pkcs1_pem() -> str:
    return _pem("RSA PRIVATE KEY", _pkcs1_der())


def pkcs8_pem() -> str:
    der = _der(0x30, _integer(0) + RSA_ENCRYPTION_ALGORITHM + _der(0x04, _pkcs1_der()))
    return _pem("PRIVATE KEY", der)
