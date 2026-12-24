import unicodedata


def login_code_shape(text: str | None) -> bool:
    """True when a clipboard value can be a login code: one token of 1 to 512 characters after trim.

    Whitespace and control characters make the value prose or a broken copy, not a code, so the login
    helper never sends it to the login child.
    """
    if text is None:
        return False
    token = text.strip()
    if not 1 <= len(token) <= 512:
        return False
    return all(
        char != "\ufffd"
        and not char.isspace()
        and ord(char) >= 0x20
        and not 0x7F <= ord(char) <= 0x9F
        and unicodedata.category(char) not in {"Cc", "Cf", "Cs"}
        for char in token
    )
