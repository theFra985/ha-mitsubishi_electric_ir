"""Mitsubishi Electric AC <-> Tuya/MOES IR codec.

Encodes the classic Mitsubishi 144-bit (18-byte) protocol and serialises
it to the Tuya base64 IR format used by MOES/Tuya IR blasters
(38 kHz carrier).

Frame = [hdr] + 144 bits (LSB-first) + trailing mark, GAP, then sent again.

18-byte layout:
  [0:5]  23 CB 26 01 00     fixed preamble
  [5]    power              0x20 = ON, 0x00 = OFF (inferred; unverified)
  [6]    mode               0x18 = COOL (only COOL observed)
  [7]    temperature        value = degreesC - 16 (e.g. 23 -> 0x07)
  [8]    0x36               constant (horizontal-vane/fixed)
  [9]    fan + vane         bit6=1 fixed, bits[5:3]=vane, bits[2:0]=fan
                              vane: 0 = open, 1..4 = tilt pos, 7 = swing
                              fan : 0 = auto, 1..4 = speed
  [10:17] 00                timer/clock/flags (zero)
  [17]   checksum           sum(bytes[0:17]) & 0xFF
"""

import base64
import struct
from typing import Literal

HDR_MARK = 3400
HDR_SPACE = 1750
BIT_MARK = 450
ONE_SPACE = 1300
ZERO_SPACE = 420
GAP = 17100

VaneValue = Literal["open", 1, 2, 3, 4, "swing"]
FanValue = Literal["auto", 1, 2, 3, 4]

_VANE_BITS: dict[VaneValue, int] = {"open": 0, 1: 1, 2: 2, 3: 3, 4: 4, "swing": 7}
_FAN_BITS: dict[FanValue, int] = {"auto": 0, 1: 1, 2: 2, 3: 3, 4: 4}


def build_state(
    temp_c: int,
    vane: VaneValue,
    fan: FanValue,
    power: bool,
) -> bytes:
    """Build the 18-byte Mitsubishi state frame."""
    b = bytearray(18)
    b[0:5] = bytes([0x23, 0xCB, 0x26, 0x01, 0x00])
    b[5] = 0x20 if power else 0x00
    b[6] = 0x18
    b[7] = (temp_c - 16) & 0xFF
    b[8] = 0x36
    b[9] = (1 << 6) | (_VANE_BITS[vane] << 3) | _FAN_BITS[fan]
    b[17] = sum(b[:17]) & 0xFF
    return bytes(b)


def _state_to_timings(state: bytes) -> list[int]:
    timings: list[int] = []

    def emit_frame() -> None:
        timings.extend([HDR_MARK, HDR_SPACE])
        for byte in state:
            for bit in range(8):
                timings.append(BIT_MARK)
                timings.append(ONE_SPACE if (byte >> bit) & 1 else ZERO_SPACE)
        timings.append(BIT_MARK)

    emit_frame()
    timings.append(GAP)
    emit_frame()
    return timings


def _tuya_compress(payload: bytes) -> bytes:
    """Greedy LZ compression matching the Tuya IR format."""
    out = bytearray()
    literals = bytearray()
    window = 8192

    def emit_pending() -> None:
        k = 0
        while k < len(literals):
            chunk = literals[k : k + 32]
            out.append(len(chunk) - 1)
            out.extend(chunk)
            k += 32
        del literals[:]

    i = 0
    n = len(payload)
    while i < n:
        best_len = 0
        best_dist = 0
        lo = max(0, i - window)
        for j in range(lo, i):
            length = 0
            maxl = min(n - i, 264)
            while length < maxl and payload[j + length] == payload[i + length]:
                length += 1
            if length > best_len:
                best_len = length
                best_dist = i - j
        if best_len >= 3:
            emit_pending()
            length = best_len
            dist = best_dist - 1
            l_field = length - 2
            if l_field < 7:
                out.append((l_field << 5) | ((dist >> 8) & 0x1F))
                out.append(dist & 0xFF)
            else:
                ext = min(length - 9, 255)
                out.append((7 << 5) | ((dist >> 8) & 0x1F))
                out.append(ext)
                out.append(dist & 0xFF)
                length = 9 + ext
            i += length
        else:
            literals.append(payload[i])
            i += 1
    emit_pending()
    return bytes(out)


def encode_ir_code(
    temp_c: int,
    vane: VaneValue,
    fan: FanValue,
    power: bool,
) -> str:
    """Build a compressed Tuya base64 IR code for the given AC state."""
    state = build_state(temp_c, vane, fan, power)
    timings = _state_to_timings(state)
    payload = b"".join(struct.pack("<H", min(t, 0xFFFF)) for t in timings)
    return base64.b64encode(_tuya_compress(payload)).decode()
