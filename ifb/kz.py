"""Kazakhstan requisites: BIN/IIN control digit and IBAN (ISO 13616 mod-97)."""
import re

_W1 = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
_W2 = [3, 4, 5, 6, 7, 8, 9, 10, 11, 1, 2]
_IBAN_KZ = re.compile(r"^KZ\d{2}[0-9A-Z]{16}$")


def bin_control_digit(first11: str) -> int | None:
    """Control digit for 11 digits, or None when no valid number has that prefix."""
    d = [int(c) for c in first11]
    s = sum(x * w for x, w in zip(d, _W1)) % 11
    if s == 10:
        s = sum(x * w for x, w in zip(d, _W2)) % 11
        if s == 10:
            return None
    return s


def bin_ok(value: str | None) -> bool:
    return bool(value) and re.fullmatch(r"\d{12}", value) is not None and bin_control_digit(value[:11]) == int(value[11])


def _numeric(s: str) -> int:
    return int("".join(str(int(c, 36)) for c in s))


def iban_with_checksum(country: str, bban: str) -> str:
    check = 98 - _numeric(bban + country + "00") % 97
    return f"{country}{check:02d}{bban}"


def iban_ok(value: str | None) -> bool:
    return bool(value) and _IBAN_KZ.match(value) is not None and _numeric(value[4:] + value[:4]) % 97 == 1
