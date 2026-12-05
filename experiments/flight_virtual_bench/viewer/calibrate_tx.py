"""Deliberate one-time TX configuration. Not part of the read-only viewer."""
import argparse
import re
import time


def wait_line(s, pattern, seconds=5):
    end = time.monotonic()+seconds
    pending = bytearray()
    while time.monotonic()<end:
        pending.extend(s.read(128))
        if len(pending)>4096:
            raise RuntimeError('serial record bound')
        while b'\n' in pending:
            line, rest = pending.split(b'\n',1)
            pending[:] = rest
            line = bytes(line).rstrip(b'\r')
            if line.startswith(b'FC_FAULT'):
                raise RuntimeError('TX fault')
            if re.fullmatch(pattern,line):
                print(line.decode('ascii'),flush=True)
                return
            if line.startswith((b'CAL_CENTER ok=0',b'CAL_RESULT ok=0')):
                raise RuntimeError('calibration rejected')
    raise RuntimeError('no complete calibration acknowledgement')


def main():
    p=argparse.ArgumentParser();p.add_argument('--port',required=True);a=p.parse_args()
    import serial
    s=serial.Serial(port=None,baudrate=115200,timeout=.1,write_timeout=1)
    s.dtr=False;s.rts=False;s.port=a.port;s.open()
    try:
        print('TX USB only. RX không kết nối. Chỉ hiệu chỉnh khi TX chưa có phiên điều khiển.')
        input('Đưa 2 joystick về giữa, thả mọi nút, rồi Enter: ')
        if s.write(b'cal center\n')!=11:raise RuntimeError('center write')
        wait_line(s,rb'CAL_CENTER ok=1 raw=[0-9]+,[0-9]+,[0-9]+,[0-9]+')
        input('Quét chậm đủ 4 trục tới cả hai đầu trong vài giây; về giữa, thả nút, rồi Enter: ')
        if s.write(b'cal finish\n')!=11:raise RuntimeError('finish write')
        wait_line(s,rb'CAL_RESULT ok=1')
        print('Calibration được firmware xác nhận. Không cần hiệu chỉnh lại mỗi lần cấp nguồn.')
    finally:
        s.close()


if __name__=='__main__':main()
