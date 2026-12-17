import csv
import json
import random
from collections import deque
from pathlib import Path
from ..models import Sample,utc_now
from .angle_validator import validate_angles
from .simulation_clock import SimulationClock

def reflected_position(start, speed, direction, elapsed, low, high):
    """Move at a constant angular speed, reversing exactly at each limit."""
    span=high-low
    travel=(start-low)+direction*speed*elapsed
    phase=travel%(2*span)
    value=low+phase if phase<=span else high-(phase-span)
    return min(high,max(low,value))

def load_playback(path,limits):
    path=Path(path)
    if path.suffix.lower()=='.json':
        data=json.loads(path.read_text(encoding='utf-8'))
        if isinstance(data,dict): data=data.get('samples')
    elif path.suffix.lower()=='.csv':
        with path.open(newline='',encoding='utf-8-sig') as handle: data=list(csv.DictReader(handle))
    else: raise ValueError('Playback file must be JSON or CSV')
    if not isinstance(data,list) or not data: raise ValueError('Playback file has no samples')
    result=[]
    for row in data:
        if not isinstance(row,dict): raise ValueError('Invalid playback row')
        result.append(validate_angles(row.get('pan'),row.get('tilt'),limits))
    return result

class SyntheticGenerator:
    def __init__(self,mode='manual',limits=None,seed=42,history_size=240):
        self.mode=mode; self.limits=limits or {'pan_min_deg':-110.,'pan_max_deg':110.,'tilt_min_deg':0.,'tilt_max_deg':70.}
        self.seed=seed; self.rng=random.Random(seed); self.history=deque(maxlen=history_size); self.clock=SimulationClock(); self.state='STOPPED'; self.sequence=0; self.manual=(0.,35.); self.static=(0.,35.); self.linear_start=(0.,35.); self.linear_pan_speed=10.; self.linear_tilt_speed=5.; self.linear_pan_direction=1; self.linear_tilt_direction=1; self.playback=[]; self.playback_index=0
    def set_manual(self,pan,tilt): self.manual=validate_angles(pan,tilt,self.limits)
    def set_static(self,pan,tilt): self.static=validate_angles(pan,tilt,self.limits)
    def set_linear(self,pan,tilt,pan_speed,tilt_speed,pan_direction='right',tilt_direction='up'):
        self.linear_start=validate_angles(pan,tilt,self.limits)
        try: pan_speed=float(pan_speed); tilt_speed=float(tilt_speed)
        except (TypeError,ValueError) as exc: raise ValueError('Linear speeds must be numeric degrees per second') from exc
        if not 0.01<=pan_speed<=360 or not 0.01<=tilt_speed<=360: raise ValueError('Linear pan and tilt speeds must each be 0.01–360 degrees per second')
        if pan_direction not in ('left','right') or tilt_direction not in ('up','down'): raise ValueError('Invalid linear movement direction')
        self.linear_pan_speed=pan_speed; self.linear_tilt_speed=tilt_speed
        self.linear_pan_direction=1 if pan_direction=='right' else -1
        self.linear_tilt_direction=1 if tilt_direction=='up' else -1
    def set_playback(self,rows):
        self.playback=[validate_angles(*row,self.limits) for row in rows]; self.playback_index=0
    def start(self):
        if self.mode=='playback' and not self.playback: raise ValueError('Load a playback file first')
        self.reset(); self.state='RUNNING'; self.clock.start()
    def stop(self): self.clock.pause(); self.state='STOPPED'
    def pause(self):
        if self.state=='RUNNING': self.clock.pause(); self.state='PAUSED'
    def resume(self):
        if self.state=='PAUSED': self.clock.start(); self.state='RUNNING'
    def reset(self): self.clock.reset(); self.sequence=0; self.playback_index=0; self.history.clear(); self.rng.seed(self.seed); self.state='STOPPED'
    def next_sample(self):
        if self.state!='RUNNING': return None
        if self.mode=='manual': pan,tilt=self.manual
        elif self.mode=='static': pan,tilt=self.static
        elif self.mode=='random': pan=self.rng.uniform(self.limits['pan_min_deg'],self.limits['pan_max_deg']); tilt=self.rng.uniform(self.limits['tilt_min_deg'],self.limits['tilt_max_deg'])
        elif self.mode=='linear':
            t=self.clock.elapsed
            pan=reflected_position(self.linear_start[0],self.linear_pan_speed,self.linear_pan_direction,t,self.limits['pan_min_deg'],self.limits['pan_max_deg'])
            tilt=reflected_position(self.linear_start[1],self.linear_tilt_speed,self.linear_tilt_direction,t,self.limits['tilt_min_deg'],self.limits['tilt_max_deg'])
        elif self.mode=='playback': pan,tilt=self.playback[self.playback_index%len(self.playback)]; self.playback_index+=1
        else: raise ValueError('Unknown simulation mode')
        pan,tilt=validate_angles(pan,tilt,self.limits); self.sequence+=1
        sample=Sample(f'LAB-{self.sequence:06d}',self.sequence,utc_now(),pan,tilt); self.history.append(sample); return sample
