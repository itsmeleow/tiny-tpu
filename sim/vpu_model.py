"""Reference for bypass/ReLU and the TPU's truncating E4M3FN output."""

from bisect import bisect_right
from math import isnan
from struct import unpack

from .fp8_model import fp8_to_float32

# Positive normal encodings are ordered by magnitude. Choosing the greatest
# representable magnitude <= the input implements truncation and saturation.
_NORMALS = tuple(float(fp8_to_float32(bits)) for bits in range(0x08, 0x7F))


def vpu_model(word: int, relu: bool) -> tuple[int, int]:
    negative = bool(word >> 31)
    if relu and negative:
        return 0, 0
    magnitude = abs(unpack(">f", word.to_bytes(4, "big"))[0])
    sign = 0x80 if negative else 0
    if isnan(magnitude):
        fp8 = sign | 0x7F
    elif magnitude < _NORMALS[0]:
        fp8 = 0
    else:
        fp8 = sign | (0x07 + bisect_right(_NORMALS, magnitude))
    return word, fp8
