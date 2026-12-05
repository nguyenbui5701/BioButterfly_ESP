"""FCF-V1 read-only RX viewer. Python stdlib + installed pyserial; no TX commands."""
import argparse
import re
import time
import zlib

MAX_LINE = 320
STALE = 0.5


def parse(line):
    if len(line) > MAX_LINE or not line.startswith(b'VCO1,'):
        raise ValueError('schema')
    body, crc = line.rsplit(b',', 1)
    if not re.fullmatch(rb'[0-9a-f]{8}', crc) or zlib.crc32(body) != int(crc, 16):
        raise ValueError('crc')
    p = body.decode('ascii').split(',')
    if len(p) != 28 or not re.fullmatch('[0-9a-f]{16}', p[1]) or int(p[1], 16) == 0 or not re.fullmatch('[0-9a-f]{40}', p[2]):
        raise ValueError('identity')
    if any(not re.fullmatch(r'-?[0-9]+', x) for x in p[3:]):
        raise ValueError('number')
    n = list(map(int, p[3:]))
    names = ('sample', 'ms', 'phase', 'session', 'generation', 'seq', 'age', 'mode', 'reason', 'flags', 'valid', 'lx', 'ly', 'rx', 'ry', 'buttons', 'rt', 'rs', 'et', 'es', 'enable', 'fault', 'exhausted', 'drops', 'radio')
    d = dict(zip(names, n), boot=p[1], build=p[2])
    for k in ('ms', 'session', 'seq', 'age'):
        if not 0 <= d[k] <= 0xffffffff:
            raise ValueError(k)
    for k in ('sample', 'generation', 'drops'):
        if not 0 <= d[k] <= 0xffffffffffffffff or (k == 'sample' and not d[k]):
            raise ValueError(k)
    if not (0 <= d['phase'] <= 3 and 0 <= d['mode'] <= 5 and 0 <= d['reason'] <= 14 and d['flags'] in (1, 3, 5, 7) and 0 <= d['buttons'] <= 63):
        raise ValueError('state')
    for k in ('valid', 'enable', 'fault', 'exhausted', 'radio'):
        if d[k] not in (0, 1):
            raise ValueError(k)
    if not all(-1000 <= d[k] <= 1000 for k in ('lx', 'ly', 'rx', 'ry', 'rs', 'es')) or not all(0 <= d[k] <= 1000 for k in ('rt', 'et')):
        raise ValueError('range')
    if (d['seq'] == 0) != (d['age'] == 0xffffffff):
        raise ValueError('seq/age')
    if d['valid'] and (d['phase'] != 3 or not d['session'] or not d['seq'] or d['age'] >= 450 or d['mode'] in (4, 5) or d['fault'] or not d['radio']):
        raise ValueError('input validity')
    if d['enable'] and (d['phase'] != 3 or d['mode'] != 3 or not d['session'] or d['age'] >= 450 or d['fault'] or not d['radio'] or d['flags'] != 7 or not d['et'] or d['et'] != d['rt'] or d['es'] != d['rs']):
        raise ValueError('effective state')
    if not d['enable'] and (d['et'] or d['es']):
        raise ValueError('disabled output')
    return d


class Stream:
    def __init__(self):
        self.buf = bytearray()
        self.overflow = False
        self.last = None
        self.at = None
        self.ready = False

    def invalidate(self):
        self.ready = False
        self.at = None

    def feed(self, raw, now):
        for c in raw:
            if c == 10:
                if not self.overflow and self.buf:
                    try:
                        d = parse(bytes(self.buf).removesuffix(b'\r'))
                        old = self.last
                        if old is not None and (d['boot'], d['build']) == (old['boot'], old['build']):
                            dt = (d['ms'] - old['ms']) & 0xffffffff
                            if d['sample'] <= old['sample'] or not 0 < dt < 0x80000000:
                                raise ValueError('replayed sample')
                            # Require distinct observations paced by the device and host.
                            elapsed = now - self.at if self.at is not None else -1
                            self.ready = 0.04 <= elapsed <= STALE and abs(dt / 1000 - elapsed) <= 0.25
                        else:
                            self.ready = False
                        self.last, self.at = d, now
                    except (ValueError, UnicodeError):
                        self.invalidate()
                elif self.overflow:
                    self.invalidate()
                self.buf.clear()
                self.overflow = False
            elif not self.overflow:
                if len(self.buf) >= MAX_LINE:
                    self.buf.clear()
                    self.overflow = True
                    self.invalidate()
                else:
                    self.buf.append(c)

    def view(self, now):
        if self.ready and self.at is not None:
            horizon = STALE
            if self.last['valid'] or self.last['mode'] in (2, 3):
                horizon = min(horizon, (450 - self.last['age']) / 1000)
            if 0 <= now - self.at < horizon:
                return self.last
        return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--port', required=True)
    a = p.parse_args()
    import serial
    import tkinter as tk
    root = tk.Tk()
    root.title('BioButterfly — RX virtual only')
    status = tk.StringVar(value='UNKNOWN — chưa có dữ liệu RX')
    tk.Label(root, textvariable=status, justify='left', font=('Consolas', 11)).pack(padx=12, pady=10)
    canvas = tk.Canvas(root, width=500, height=300, bg='#e9f0f5')
    canvas.pack()
    stream = Stream()
    handle = None
    last_attempt = -10.0
    phase = 0.0

    def tick():
        nonlocal handle, last_attempt, stream, phase
        now = time.monotonic()
        if handle is None and now-last_attempt >= 1:
            last_attempt = now
            try:
                h = serial.Serial(port=None, baudrate=115200, timeout=0, write_timeout=0)
                h.dtr = False
                h.rts = False
                h.port = a.port
                h.open()
                handle, stream = h, Stream()
            except (OSError, serial.SerialException):
                handle = None
        if handle is not None:
            try:
                stream.feed(handle.read(4096), now)
            except (OSError, serial.SerialException):
                try:
                    handle.close()
                except (OSError, serial.SerialException):
                    pass
                handle = None
                stream.invalidate()
        d = stream.view(now) if handle is not None else None
        canvas.delete('all')
        if d is None:
            status.set('UNKNOWN / STALE — không có mẫu RX mới hợp lệ; animation dừng')
            width, turn = 80, 0
        else:
            modes = ('BOOTING','DISARMED','ARMED_IDLE','ACTIVE','FAILSAFE_STOP','FAULT_LATCHED')
            axes = ' '.join(f'{k.upper()}={d[k]:+5}' for k in ('lx','ly','rx','ry')) if d['valid'] else 'INPUT UNKNOWN'
            buttons = ' '.join(f'{k}={int(bool(d["buttons"] & (1 << i)))}' for i,k in enumerate(('B1','B2','B3','B4','LSW','RSW'))) if d['valid'] else 'BUTTONS UNKNOWN'
            status.set(f'RX {modes[d["mode"]]} reason={d["reason"]} phase={d["phase"]} age={d["age"]}ms\n{axes}\n{buttons}\nRequested throttle/steer: {d["rt"]}/{d["rs"]}\nEffective throttle/steer: {d["et"]}/{d["es"]} enable={d["enable"]}\nBENCH ONLY | fault={d["fault"]} history_full={d["exhausted"]} observer_drop={d["drops"]}')
            import math
            phase += 0.1 + d['et']/1000 if d['enable'] else 0
            width = 80 + 50*math.sin(phase) if d['enable'] else 80
            turn = d['es']/20 if d['enable'] else 0
        cx = 250 + turn
        canvas.create_oval(cx-8,110,cx+8,190,fill='#26364a')
        canvas.create_oval(cx-width,75,cx-8,185,fill='#4897c3',outline='')
        canvas.create_oval(cx+8,75,cx+width,185,fill='#4897c3',outline='')
        canvas.create_text(250,270,text='VIRTUAL ONLY — không phải mô phỏng khí động hoặc điều khiển servo')
        root.after(50,tick)

    def close():
        if handle is not None:
            try:
                handle.close()
            except (OSError, serial.SerialException):
                pass
        root.destroy()
    root.protocol('WM_DELETE_WINDOW',close)
    tick()
    root.mainloop()


if __name__ == '__main__':
    main()
