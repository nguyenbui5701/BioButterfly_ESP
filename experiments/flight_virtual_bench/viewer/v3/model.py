"""Independent host-only model. Units: degrees, seconds, microseconds."""
from dataclasses import dataclass, asdict
from collections import deque
import math

BUILD = '61e0c6ce86c2009337d4bfabe0c987316c0a9ada'
DT = .001
HZ = 333


def clip(x, lo, hi):
    return min(hi, max(lo, x))


@dataclass(frozen=True)
class Servo:
    trim: float = 0
    tau: float = .025
    delay_ms: int = 10
    speed: float = 750
    deadband: float = .25

    def __post_init__(self):
        if not (all(math.isfinite(x) for x in (self.trim,self.tau,self.speed,self.deadband)) and -5 <= self.trim <= 5 and .001 <= self.tau <= .2 and type(self.delay_ms) is int and 0 <= self.delay_ms <= 100 and 100 <= self.speed <= 750 and 0 <= self.deadband <= 2):
            raise ValueError('invalid simulation servo parameters')


@dataclass(frozen=True)
class Profile:
    wave: str = 'triangle'
    fixed: bool = True
    upper: float = 18
    lower: float = 20
    gain: float = .2
    left: Servo = Servo()
    right: Servo = Servo()

    def __post_init__(self):
        if not (self.wave in ('triangle','sine') and type(self.fixed) is bool and all(math.isfinite(x) for x in (self.upper,self.lower,self.gain)) and 0 <= self.upper <= 26 and 0 <= self.lower <= 26 and 0 <= self.gain <= .25 and isinstance(self.left,Servo) and isinstance(self.right,Servo)):
            raise ValueError('invalid simulation profile')


def provenance(p):
    return dict(parameters=asdict(p), reference={'neutral_us':1520,'advertised_endpoints_us':[800,2200],'refresh_hz':333,'advertised_speed_deg_s_at_7_4V':750}, assumed={'angle_endpoints_deg':[-90,90],'demo_pulse_us':[1320,1720],'flap_frequency_hz':[1,4],'servo_dynamics':'delay, first order lag, rate limit, deadband; all unmeasured','geometry':'mirrored rigid schematic; no clearance or load claim','activation_ramp_s':.15,'step_s':DT,'scheduler_max_gap_s':.1}, measured={})


LO, HI = -25., 200*90/680


def pulse(angle):
    angle=clip(angle,LO,HI)
    return int(round(1520+angle*(720 if angle<0 else 680)/90))


def angle_from_pulse(us):
    return (us-1520)*90/(720 if us<1520 else 680)


def waveform(phase, kind):
    p=phase%1
    return math.sin(math.tau*p) if kind=='sine' else 1-4*abs(p-.25) if p<.5 else -1+4*abs(p-.75)


def admitted(d):
    return d is not None and d['build']==BUILD and d['phase']==3 and d['mode']==3 and d['session']>0 and d['valid']==d['radio']==d['enable']==1 and d['flags']==7 and d['fault']==d['exhausted']==0 and 0<=d['age']<450 and 0<d['et']<=1000 and -1000<=d['es']<=1000


class Plant:
    def __init__(self, p, bounds=(LO,HI)):
        self.p=p
        self.bounds=bounds
        self.angle=0.
        self.velocity=0.
        self.reset()

    def reset(self):
        self.queue=deque([self.angle]*self.p.delay_ms)
        self.velocity=0.

    def step(self, target):
        self.queue.append(target)
        error=self.queue.popleft()-self.angle
        raw=0. if abs(error)<=self.p.deadband else -math.expm1(-DT/self.p.tau)*error
        delta=clip(raw,-self.p.speed*DT,self.p.speed*DT)
        old=self.angle
        self.angle=clip(old+delta,*self.bounds)
        self.velocity=(self.angle-old)/DT
        return abs(raw-delta)>1e-12


class Model:
    def __init__(self, profile=Profile()):
        self.p=profile
        self.plants=(Plant(profile.left),Plant(profile.right))
        self.identity=None
        self.blocked=None
        self.last=None
        self.observed_at=None
        self.accepted_token=None
        self.seen_boot=None
        self.seen_sample=0
        self.model_steps=0
        self.remainder=0.
        self.disable()

    def disable(self):
        self.active=False
        self.input=None
        self.phase=self.ramp=self.carrier=self.remainder=0.
        self.frequency=0.
        self.targets=[None,None]
        self.pulses=[None,None]
        self.saturation=[False,False]
        self.rate_limited=[False,False]
        self.travel_limited=[False,False]
        self.demand=[0.,0.]
        self.peak_demand=[0.,0.]
        self.raw_targets=[None,None]
        self.raw_peak=[0.,0.]
        self.frame_count=0
        self.observed_at=None
        self.accepted_token=None
        for p in self.plants: p.reset()

    def step(self,d):
        u,s=d['et']/1000,d['es']/1000
        self.ramp=min(1,self.ramp+DT/.15)
        self.frequency=(1+3*u)*self.ramp
        self.phase=(self.phase+self.frequency*DT)%1
        w=waveform(self.phase,self.p.wave)
        centers=[self.p.left.trim,self.p.right.trim]
        factors=[1+self.p.gain*s,1-self.p.gain*s]
        limits=[HI-centers[0],centers[1]-LO] if w>=0 else [centers[0]-LO,HI-centers[1]]
        base=(self.p.lower if w>=0 else self.p.upper)*self.ramp*(1 if self.p.fixed else u)
        desired=[base*x for x in factors]
        raw=[centers[0]+desired[0]*w,centers[1]-desired[1]*w]
        self.raw_peak=[max(q,abs(a-b)/DT if b is not None else 0.) for q,a,b in zip(self.raw_peak,raw,self.raw_targets)]
        self.raw_targets=raw
        # Common scale preserves differential ratio when a travel limit binds.
        scale=min([1]+[l/a for l,a in zip(limits,desired) if a>0])
        amps=[a*scale for a in desired]
        previous=self.targets
        self.targets=[centers[0]+amps[0]*w,centers[1]-amps[1]*w]
        # Sampled demand includes input/activation transients as well as wave motion.
        slope=4 if self.p.wave=='triangle' else math.tau*abs(math.cos(math.tau*self.phase))
        self.demand=[max(a*slope*self.frequency,abs(target-old)/DT if old is not None else 0.)
                     for a,target,old in zip(amps,self.targets,previous)]
        self.peak_demand=[max(a,b) for a,b in zip(self.peak_demand,self.demand)]
        # Integer millisecond accumulator: 333 frames per 1000 elapsed steps.
        # The activation frame is at t=0, not an extra elapsed integration tick.
        # Integrate the interval with the previously held pulse. The new frame
        # is latched at the interval endpoint, never applied retroactively.
        self.rate_limited=[p.step(angle_from_pulse(us)) for p,us in zip(self.plants,self.pulses)]
        self.carrier+=HZ
        if self.carrier>=1000:
            self.carrier-=1000
            self.pulses=[pulse(a) for a in self.targets]
            self.frame_count+=1
        self.travel_limited=[scale<1]*2
        self.saturation=[r or q for r,q in zip(self.rate_limited,self.travel_limited)]
        self.model_steps+=1

    def eligible(self,d):
        return admitted(d)

    def activate(self,d):
        self.targets=[self.p.left.trim,self.p.right.trim]
        self.raw_targets=list(self.targets)
        self.pulses=[pulse(a) for a in self.targets]
        self.frame_count=1

    def accept(self,d,first=False):
        pass

    def held_angle(self,us):
        return angle_from_pulse(us)

    @staticmethod
    def horizon(d):
        return min(.5,(450-d['age'])/1000)

    def update(self,d,now,new=False):
        if not math.isfinite(now):
            self.disable()
            raise ValueError('clock')
        elapsed=0 if self.last is None else now-self.last
        self.last=now
        key=None if d is None else (d['boot'],d['session'],d['generation'])
        token=None if d is None else (key,d['sample'])
        # Independent monotonic watermark survives disable within a boot.
        fresh_new=bool(new and d is not None and d['build']==BUILD and
                       (d['boot']!=self.seen_boot or d['sample']>self.seen_sample))
        if fresh_new:
            self.seen_boot,self.seen_sample=d['boot'],d['sample']
        gap=elapsed<0 or elapsed>.100000001
        changed=key!=self.identity
        self.identity=key
        expired=self.active and now-self.observed_at>=self.horizon(self.input)
        replayed=self.active and (token!=self.accepted_token and
                  (not fresh_new or (not changed and token[1]<=self.accepted_token[1]))) if d is not None else False
        if gap or changed or expired or replayed or not self.eligible(d):
            self.disable()
            self.blocked=token
            return self.snapshot()
        if not self.active:
            if not fresh_new or token==self.blocked: return self.snapshot()
            self.active=True
            self.input=dict(d)
            self.observed_at=now
            self.accepted_token=token
            # Neutral crossing; no artificial 1ms advance at the observation.
            self.activate(d)
            return self.snapshot()
        self.remainder+=elapsed
        count=int((self.remainder+1e-12)/DT)
        self.remainder=max(0,self.remainder-count*DT)
        for _ in range(count): self.step(self.input)
        if fresh_new and token!=self.accepted_token:
            self.input=dict(d)
            self.observed_at=now
            self.accepted_token=token
            self.accept(d)
        return self.snapshot()

    def snapshot(self):
        out=dict(model_state='ACTIVE' if self.active else 'DISABLED',phase_model=self.phase,flap_hz=self.frequency,model_elapsed_s=self.model_steps*DT,pwm_frames=self.frame_count)
        for i,k in enumerate(('left','right')):
            p=self.plants[i]
            out.update({k+'_target_deg':self.targets[i],k+'_raw_target_deg':self.raw_targets[i],k+'_peak_raw_demand_deg_s':self.raw_peak[i],k+'_pwm_us':self.pulses[i],k+'_held_deg':None if self.pulses[i] is None else self.held_angle(self.pulses[i]),k+'_angle_deg':p.angle,k+'_speed_deg_s':p.velocity,k+'_error_deg':None if self.targets[i] is None else self.targets[i]-p.angle,k+'_limited':int(self.saturation[i]),k+'_rate_limited':int(self.rate_limited[i]),k+'_travel_limited':int(self.travel_limited[i]),k+'_demand_deg_s':self.demand[i],k+'_peak_demand_deg_s':self.peak_demand[i],k+'_demand_exceeds_speed':int(self.peak_demand[i]>p.p.speed)})
        return out
