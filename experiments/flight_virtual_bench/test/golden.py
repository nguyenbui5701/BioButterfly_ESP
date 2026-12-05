#!/usr/bin/env python3
"""Independent oracle: Python stdlib HMAC, public synthetic fixtures only."""
import hashlib
import hmac
import struct

key = bytes(range(1, 33))
tx = bytes([2, 1, 2, 3, 4, 5])
rx = bytes([2, 1, 2, 3, 4, 6])
tn = bytes(range(16, 32))
rn = bytes(range(32, 48))
sid = 0x12345678
gen = 0x0102030405060708
inner = struct.pack('<HBBIIBBHhhhhHH', 0xB27E, 1, 1, sid, 7, 4, 6, 3, 100, -650, -500, -200, 1, 0)
state = struct.pack('<IIIBBBB HhHh', sid, 7, 50, 3, 5, 1, 7, 650, 500, 650, 500)
for kind in range(1, 7):
    body = b'' if kind == 1 else struct.pack('<I', sid) if kind <= 4 else inner if kind == 5 else state
    pre = struct.pack('<HBB16s16sQI32s', 0xB37E, 1, kind, tn, bytes(16) if kind == 1 else rn, gen if kind >= 4 else 0, 7 if kind == 5 else 9 if kind == 6 else 0, body)
    assert len(pre) == 80
    sender, receiver = (tx, rx) if kind in (1, 3, 5) else (rx, tx)
    print((pre + hmac.new(key, b'FC_LINK_V1' + sender + receiver + pre, hashlib.sha256).digest()[:16]).hex())
