"""Canonical JSON and checksums for DDS instances.

A linked instance is pinned by ``sha256:`` followed by the lowercase hex SHA-256 digest of the
instance's canonical JSON, as defined by RFC 8785, the JSON Canonicalization Scheme (JCS):

- object members sorted by their names' UTF-16 code units;
- no insignificant whitespace;
- strings escaped as ECMAScript ``JSON.stringify`` escapes them, everything else written as UTF-8;
- numbers written as ECMAScript writes an IEEE 754 double.

The whole instance is canonicalized, volatile fields such as ``creationDateTime`` included, so a
checksum pins exactly one serialization-independent content.
"""

from __future__ import annotations

import hashlib
import math
from decimal import Decimal
from pathlib import Path
from typing import Any

__all__ = ["canonicalize", "checksum", "file_checksum", "CHECKSUM_PREFIX"]

CHECKSUM_PREFIX = "sha256:"
_MAX_SAFE_INTEGER = 2 ** 53

_ESCAPES = {'"': '\\"', "\\": "\\\\", "\b": "\\b", "\f": "\\f", "\n": "\\n", "\r": "\\r", "\t": "\\t"}


def _string(value: str) -> str:
    out = ['"']
    for ch in value:
        code = ord(ch)
        if ch in _ESCAPES:
            out.append(_ESCAPES[ch])
        elif code < 0x20 or 0xD800 <= code <= 0xDFFF:   # control characters, lone surrogates
            out.append(f"\\u{code:04x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _number(value: int | float) -> str:
    if isinstance(value, int):
        if -_MAX_SAFE_INTEGER <= value <= _MAX_SAFE_INTEGER:
            return str(value)
        value = float(value)                 # JCS numbers are IEEE 754 doubles
    if math.isnan(value) or math.isinf(value):
        raise ValueError("canonical JSON has no representation for NaN or Infinity")
    if value == 0:
        return "0"                           # also -0
    sign = "-" if value < 0 else ""
    # repr gives the shortest digit string that round-trips, as ECMAScript requires.
    _, digit_tuple, exponent = Decimal(repr(abs(value))).as_tuple()
    digits = "".join(str(d) for d in digit_tuple).lstrip("0")
    stripped = digits.rstrip("0")
    exponent += len(digits) - len(stripped)
    digits = stripped
    k = len(digits)
    n = exponent + k                         # value = 0.digits * 10^n
    if k <= n <= 21:
        text = digits + "0" * (n - k)
    elif 0 < n <= 21:
        text = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        text = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        mantissa = digits[0] + ("." + digits[1:] if k > 1 else "")
        text = f"{mantissa}e{'+' if e > 0 else '-'}{abs(e)}"
    return sign + text


def _serialize(value: Any, out: list[str]) -> None:
    if value is None:
        out.append("null")
    elif value is True:
        out.append("true")
    elif value is False:
        out.append("false")
    elif isinstance(value, (int, float)):
        out.append(_number(value))
    elif isinstance(value, str):
        out.append(_string(value))
    elif isinstance(value, (list, tuple)):
        out.append("[")
        for i, item in enumerate(value):
            if i:
                out.append(",")
            _serialize(item, out)
        out.append("]")
    elif isinstance(value, dict):
        out.append("{")
        for i, key in enumerate(sorted(value, key=lambda k: k.encode("utf-16-be"))):
            if not isinstance(key, str):
                raise TypeError(f"object member names must be strings, not {type(key).__name__}")
            if i:
                out.append(",")
            out.append(_string(key))
            out.append(":")
            _serialize(value[key], out)
        out.append("}")
    else:
        raise TypeError(f"cannot canonicalize {type(value).__name__}")


def canonicalize(value: Any) -> bytes:
    """Return the RFC 8785 canonical JSON of ``value`` as UTF-8 bytes."""
    out: list[str] = []
    _serialize(value, out)
    return "".join(out).encode("utf-8")


def checksum(value: Any) -> str:
    """``sha256:<hex>`` over the canonical JSON of a parsed instance."""
    return CHECKSUM_PREFIX + hashlib.sha256(canonicalize(value)).hexdigest()


def file_checksum(path: str | Path) -> str:
    """``sha256:<hex>`` over a file's bytes, for file inputs (``Input.checksum``)."""
    return CHECKSUM_PREFIX + hashlib.sha256(Path(path).read_bytes()).hexdigest()
