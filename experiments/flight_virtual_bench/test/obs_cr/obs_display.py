"""Rate-bounded read-only monitor. Slow I/O is isolated from serial polling."""
import queue
import threading
from pathlib import Path
import os


class LatestDisplay:
    def __init__(self,writer):
        self.pending=queue.Queue(maxsize=1);self.failed=False;self.dropped=0;self.writer=writer
        self.thread=threading.Thread(target=self._worker,daemon=True);self.thread.start()
    def _worker(self):
        while True:
            text=self.pending.get()
            try:self.writer(text)
            except Exception:self.failed=True;return
    def offer(self,text):
        if self.failed:return False
        if type(text) is not str or len(text.encode())>2048:self.failed=True;return False
        try:self.pending.put_nowait(text)
        except queue.Full:
            self.dropped+=1
            try:self.pending.get_nowait()
            except queue.Empty:pass
            try:self.pending.put_nowait(text)
            except queue.Full:self.dropped+=1
        return not self.failed


def file_writer(path):
    """Separate live view avoids interleaving console prompts; no device API."""
    p=Path(path);tmp=p.with_suffix('.tmp')
    def write(text):
        tmp.write_text(text+'\n',encoding='utf-8');os.replace(tmp,p)
    return write


def read_view(path,now_ns):
    """The separate viewer never displays an old ACTIVE snapshot as fresh."""
    unknown='BENCH_ONLY | MOCK HEALTH | VIRTUAL OUTPUT ONLY\nUNKNOWN (monitor absent, stale or unavailable)'
    try:
        with Path(path).open('rb') as f:raw=f.read(2050)
        if len(raw)>2049:return unknown
        text=raw.decode('utf-8');first=text.splitlines()[0];prefix='Observed monotonic_ns='
        if not first.startswith(prefix) or 'BENCH_ONLY | MOCK HEALTH | VIRTUAL OUTPUT ONLY' not in text:return unknown
        t=int(first[len(prefix):].split(';',1)[0]);age=now_ns-t
        return text if 0<=age<450_000_000 else unknown
    except (OSError,ValueError,IndexError):return unknown


if __name__=='__main__':
    # Separate read-only console, not the operator prompt console or a device API.
    import argparse
    import time
    p=argparse.ArgumentParser();p.add_argument('--file',type=Path,required=True);a=p.parse_args()
    if a.file.name!='monitor.txt':raise SystemExit('monitor.txt required')
    try:
        while True:
            print(read_view(a.file,time.monotonic_ns()),flush=True);time.sleep(.2)
    except KeyboardInterrupt:pass
