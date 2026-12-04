#!/usr/bin/env python3
"""Offline continuous phase plan; target adapter deliberately not released under I2 GO."""
import argparse,json,sys
PLAN=[
 ('admission','Exact frozen role/build banners and closed phase; USB only, no actuator; same physical pair; no synthetic pilot; capture raw bytes from both roles and trusted host times.'),
 ('calibration','TX cal center; hands off. Sweep left then right stick, release; cal finish. Require four complete axes and CAL_RESULT ok=1.'),
 ('normal','RX bench start then TX begin within 2s; require current DISARMED STATE. RX status/capture then TX status/capture. Rehearsed 14s physical neutral, B1 hold 1.2s/release, LY up and RX both directions, neutral. TX end/drain, RX end; status after pending=0; dump both. No live seq matching.'),
 ('stop_timeout','Fresh explicit session, same calibration. Capture RX then TX, rehearse outside capture. Neutral >=0.7s, B1 hold>=1.2s/release, active, B4 STOP, hold safe state observation, neutral recovery>=0.7s then full new ARM, active. TX pause>=2s while RX safe timeout observed, release all before resume, neutral recovery, full new ARM and active, release. Bound total capture <=23s; STOP if operator misses deadline. End/drain/dump.'),
 ('mock_fault','Fresh explicit session, capture; arm/motion then RX mock fault. Observe FAULT_LATCHED zero; mock restore, neutral accepted, mock clear ok=1; DISARMED zero, no auto-arm; full new gesture before active; release. End/drain/dump.'),
 ('tx_reboot_before','Fresh session, capture active then neutral and safe; end/dump TX before reset so prior trace preserved. RX still in old session; separately authorized one normal TX reset; prove exact banner/closed TX and RX stale zero; end/dump RX after safe state. No stale CONTROL injection.'),
 ('tx_reboot_after','Recalibrate TX because RAM lost; fresh explicit RX bench start + TX begin, new session and both nonce values from matched CONTROL prefix, no auto-motion; new physical gesture only. End/drain/dump.'),
 ('rx_reboot_before','Fresh session, capture active then neutral and safe; end/dump RX before reset; TX still old session, observe stale STATE UNKNOWN and suspended ordinary sends. Separately authorized one normal RX reset; closed phase; end/dump TX after safe evidence.'),
 ('rx_reboot_after','New explicit handshake, TX calibration retained; new nonce pair/session, disarmed zero, explicit ARM only. End/drain/dump.'),
 ('final','Preserve raw byte archive, receive/chunk and command event ledger, per-phase manifest, capture/status/trace counters and all STOPs; do not overwrite prior evidence. Full verifier cannot PASS unresolved actual rejected-frame and closed-state observation. SA disposition mandatory.')]
class Cursor:
    def __init__(self):self.i=0;self.stopped=False
    def complete(self,stage,ok):
        if self.stopped or self.i>=len(PLAN) or PLAN[self.i][0]!=stage or ok is not True:self.stopped=True;raise RuntimeError('STOP: phase order/qualification; no retry')
        self.i+=1
    def next(self):return None if self.stopped or self.i>=len(PLAN) else PLAN[self.i][0]
def main():
    p=argparse.ArgumentParser();p.add_argument('--plan',action='store_true');a=p.parse_args()
    if a.plan:print(json.dumps({'status':'HELD','stages':PLAN,'runtime_adapter':'NOT_RELEASED','actual_replay_rejection':'UNOBSERVABLE'},indent=2));return 0
    print('HELD: no serial, reset, flash or hardware execution under I2.');return 2
if __name__=='__main__':sys.exit(main())
