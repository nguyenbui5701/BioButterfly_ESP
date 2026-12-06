"""Host-only adaptation of ESP-FLUTTER direct-flap numeric algorithm.
Copyright © 2026 Max Imagination (upstream); adapted for BioButterfly_ESP.
SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
Upstream 7ea77d8eaf7b1db67f2c018e3623eaa8998d3809; see FLUTTER_NOTICE.md.
"""
from dataclasses import dataclass
import math
from model import Model, Plant, Profile, Servo, DT, LO, HI, clip, admitted, provenance

UPSTREAM = '7ea77d8eaf7b1db67f2c018e3623eaa8998d3809'
PRESETS = {'Cruise': (75, 75, 1.15, .12, 4., 90., 1.),
           'Sport': (90, 90, 2.20, .18, 4., 96., 1.35),
           'Hover': (75, 75, .85, .24, 4., 84., .90)}
# (angle min,max; pulse min,neutral,max; carrier Hz). All virtual only.
ENVELOPES = {'demo': (LO, HI, 1320, 1520, 1720, 333),
             'full': (-90., 90., 800, 1520, 2200, 333),
             'reference': (-90., 90., 500, 1500, 2500, 50)}


@dataclass(frozen=True)
class FlutterProfile:
    wave: str = 'triangle'
    fixed: bool = True
    upper: float = 18.
    lower: float = 20.
    gain: float = 1.15
    left: Servo = Servo()
    right: Servo = Servo()
    envelope: str = 'demo'
    flight_profile: str = 'Cruise'
    boost: float = .12
    frequency_cap: float = 4.
    pitch: float = 90.
    steering_trim: float = 0.

    def __post_init__(self):
        if self.envelope not in ENVELOPES or self.flight_profile not in PRESETS:
            raise ValueError('unknown virtual envelope/profile')
        if not (self.wave in ('triangle','sine') and type(self.fixed) is bool and
                isinstance(self.left,Servo) and isinstance(self.right,Servo) and
                all(math.isfinite(v) for v in (self.upper,self.lower,self.gain,self.boost,self.frequency_cap,self.pitch,self.steering_trim)) and
                0 <= self.upper <= 90 and 0 <= self.lower <= 90 and 0 <= self.gain <= 2.5 and
                0 <= self.boost <= .30 and 2 <= self.frequency_cap <= 6 and 80 <= self.pitch <= 100 and -5 <= self.steering_trim <= 5):
            raise ValueError('invalid FLUTTER simulation profile')


def preset(name, envelope='demo', **kwargs):
    upper,lower,gain,boost,cap,pitch,_=PRESETS[name]
    if envelope=='demo': upper,lower=18.,20.
    return FlutterProfile(upper=upper,lower=lower,gain=gain,boost=boost,frequency_cap=cap,pitch=pitch,flight_profile=name,envelope=envelope,**kwargs)


def frequency(u, cap):
    return 0. if u<=.05 else 1.+clip((u-.05)/.95,0.,1.)*(cap-1.)


def authority(u, name):
    return min((10.+50.*u*u)*PRESETS[name][-1],70.)


def wave(phase, kind):
    p=phase%1.
    return math.sin(math.tau*p-math.pi*.5) if kind=='sine' else -1.+4.*p if p<.5 else 3.-4.*p


def mix(p, phase, u, pilot):
    """Pure translation of wing_motion.cpp 685-716; numeric angles relative to 90 deg."""
    w=wave(phase,p.wave)
    scale=1. if p.fixed else (40.+50.*u)/90.
    norm=clip((0. if abs(pilot)<.05 else pilot)+p.steering_trim,-70.,70.)/70.
    base=(p.upper if w<0. else p.lower)*scale*(1.+abs(norm)*p.boost)
    max_delta=base*.50*.5
    delta=clip(norm*p.gain*max_delta,-max_delta,max_delta)
    raw=[90.-p.pitch+p.left.trim+w*max(0.,base+delta),p.pitch-90.+p.right.trim-w*max(0.,base-delta)]
    return raw, norm


def encode(angle, envelope):
    lo,hi,low,neutral,high,_=ENVELOPES[envelope]
    a=clip(angle,lo,hi)
    # upstream reference linear 0..180; SDS1601 piecewise hypothesis.
    return int(math.floor(neutral+a*((neutral-low)/(-lo) if a<0 else (high-neutral)/hi)+.5))


def decode(us, envelope):
    lo,hi,low,neutral,high,_=ENVELOPES[envelope]
    return (us-neutral)*((-lo)/(neutral-low) if us<neutral else hi/(high-neutral))


class FlutterModel(Model):
    def __init__(self,p):
        super().__init__(p)
        self.plants=(Plant(p.left,ENVELOPES[p.envelope][:2]),Plant(p.right,ENVELOPES[p.envelope][:2]))

    def disable(self):
        super().disable()
        self.pilot=0.
        self.raw_targets=[None,None]
        self.pending=[None,None]
        self.written=[None,None]
        self.raw_peak=[0.,0.]
        self.steering_norm=0.
        self.write_count=0

    def eligible(self,d):
        # Upstream throttle idle branch never produces a host command here.
        return admitted(d) and d['et']>50

    def accept(self,d,first=False):
        u,s=d['et']/1000.,d['es']/1000.
        # x=-effective steer; upstream setPilotSteering(-x*authority).
        pilot=s*authority(u,self.p.flight_profile)
        # Upstream first command when wingsIdle or !amplitudeActive takes lean branch.
        # Only numeric steering is retained; no idle pose, release lock or safety import.
        self.pilot=clip(pilot*3.,-15.,15.) if first else clip(pilot,-60.,60.)
        self.frequency=frequency(u,self.p.frequency_cap)

    def plan(self,d,elapsed):
        raw,self.steering_norm=mix(self.p,self.phase,d['et']/1000.,self.pilot)
        lo,hi=ENVELOPES[self.p.envelope][:2]
        target=[clip(a,lo,hi) for a in raw]
        self.travel_limited=[a!=b for a,b in zip(raw,target)]
        self.demand=[abs(a-b)/elapsed if b is not None and elapsed else 0. for a,b in zip(raw,self.raw_targets)]
        self.raw_peak=[max(a,b) for a,b in zip(self.raw_peak,self.demand)]
        self.peak_demand=list(self.raw_peak)
        self.raw_targets=raw
        self.targets=target
        for i,a in enumerate(target):
            if self.written[i] is None or abs(a-self.written[i])>.12:
                self.written[i]=a
                self.pending[i]=encode(a,self.p.envelope)
                self.write_count+=1

    def activate(self,d):
        self.phase=.75  # actual setFrequency assignment, not adjacent stale comment
        self.accept(d,first=True)
        self.plan(d,0.)
        self.pulses=list(self.pending)
        self.frame_count=1

    def step(self,d):
        self.phase=(self.phase+self.frequency*DT)%1.
        self.plan(d,DT)
        self.rate_limited=[p.step(decode(us,self.p.envelope)) for p,us in zip(self.plants,self.pulses)]
        self.carrier+=ENVELOPES[self.p.envelope][-1]
        if self.carrier>=1000:
            self.carrier-=1000
            self.pulses=list(self.pending)
            self.frame_count+=1
        self.saturation=[a or b for a,b in zip(self.rate_limited,self.travel_limited)]
        self.model_steps+=1

    def held_angle(self,us):
        return decode(us,self.p.envelope)

    def snapshot(self):
        out=super().snapshot()
        out.update(algorithm='flutter',virtual_envelope=self.p.envelope,carrier_hz=ENVELOPES[self.p.envelope][-1],steering_norm=self.steering_norm,servo_writes=self.write_count)
        for i,k in enumerate(('left','right')):
            out[k+'_raw_target_deg']=self.raw_targets[i]
        return out


def make_model(p):
    return FlutterModel(p) if isinstance(p,FlutterProfile) else Model(p)


def profile_provenance(p):
    if not isinstance(p,FlutterProfile):
        v=provenance(p);v['algorithm']='legacy';return v
    v=provenance(p)
    v['algorithm']='flutter'
    v['upstream']=UPSTREAM
    v['virtual_envelope']=dict(zip(('angle_min','angle_max','pulse_min','pulse_neutral','pulse_max','carrier_hz'),ENVELOPES[p.envelope]))
    v['assumed'].pop('demo_pulse_us',None)
    v['assumed'].update(activation_ramp_s=0.,flap_frequency_hz=[1,p.frequency_cap],write_deadband_deg=.12,upstream_idle_output='suppressed',pitch_hover_bias='static profile pitch; no stabilization',steering_adapter='x=-R1 effective steer')
    return v
