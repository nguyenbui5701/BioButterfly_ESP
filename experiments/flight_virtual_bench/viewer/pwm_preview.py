"""Host-only SDS1601 PWM illustration; never generates electrical output."""
import math

CARRIER_HZ = 333
CENTER_US = 1520
PERIOD_US = 1e6 / CARRIER_HZ
DEMO_AMPLITUDE_US = 200
PWM_FIELDS = ('sim_pwm_state', 'sim_left_us', 'sim_right_us', 'sim_flap_hz')


class Preview:
    def __init__(self):
        self.identity = None
        self.phase = 0.0
        self.at = None

    def update(self, d, now):
        state = 'UNKNOWN' if d is None else 'DISABLED'
        active = d is not None and d['phase'] == 3 and d['mode'] == 3 and d['valid'] and d['radio'] and d['enable'] and not d['fault'] and not d['exhausted'] and 0 <= d['age'] < 450 and 0 < d['et'] <= 1000 and -1000 <= d['es'] <= 1000
        if not active:
            self.identity, self.phase, self.at = None, 0.0, None
            return dict(zip(PWM_FIELDS, (state, None, None, 0.0 if d is not None else None)))
        identity = (d['boot'], d['build'], d['session'], d['generation'])
        throttle = d['et'] / 1000
        steer = d['es'] / 1000
        hz = 1 + 3 * throttle
        if identity != self.identity or self.at is None or now < self.at or now-self.at > .5:
            self.phase = 0.0
        else:
            self.phase = (self.phase + math.tau * hz * min(.1, now-self.at)) % math.tau
        self.identity, self.at = identity, now
        swing = DEMO_AMPLITUDE_US * throttle * math.sin(self.phase)
        left = round(CENTER_US + swing * (1 - max(0, -steer)))
        right = round(CENTER_US - swing * (1 - max(0, steer)))
        return dict(zip(PWM_FIELDS, ('SIM_ACTIVE', left, right, round(hz, 3))))


def draw_scope(canvas, pwm):
    """Draw one illustrative PWM period, not an oscilloscope measurement."""
    canvas.delete('all')
    w, h = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
    x0, x1 = 95, max(96, w-18)
    canvas.create_text(x0, 10, anchor='w', fill='#cbd5e1', text='333 Hz reference | one period = 3003 us | simulated only')
    for i, (key, label, color) in enumerate((('sim_left_us','LEFT','#5eead4'),('sim_right_us','RIGHT','#60a5fa'))):
        y = 40 + i*43
        pulse = pwm[key]
        canvas.create_text(8, y, anchor='w', fill=color, text=label)
        canvas.create_line(x0, y+10, x1, y+10, fill='#475569', dash=(3,3))
        if pulse is not None:
            edge = x0 + (x1-x0)*pulse/PERIOD_US
            canvas.create_line(x0,y+10,x0,y-10,edge,y-10,edge,y+10,x1,y+10,fill=color,width=2)
            canvas.create_text(edge, y-15, anchor='s', fill=color, text=f'{pulse} us / {100*pulse/PERIOD_US:.1f}%')
        else:
            canvas.create_text((x0+x1)/2,y-4,fill='#94a3b8',text=pwm['sim_pwm_state']+' / NO SIMULATED PULSE')
