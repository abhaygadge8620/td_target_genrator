"""Validated persistent settings. Bad files are reported and never overwritten implicitly."""
import configparser
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from .constants import MODES
from .utils.validators import multicast_group, udp_port, finite_number

DEFAULTS = {
 'application': {'name':'TD Laboratory Simulator','theme':'dark','log_level':'INFO','auto_start':'false'},
 'imu_receiver': {'enabled':'true','multicast_group':'239.255.0.20','port':'50020','iface':'auto','root_topic':'IMU','staleness_ms':'500','recv_buffer_bytes':'0'},
 'visualization': {'pan_min_deg':'-110.0','pan_max_deg':'110.0','tilt_min_deg':'0.0','tilt_max_deg':'70.0','angle_precision':'2'},
 'simulation': {'mode':'manual','interval_ms':'1000','random_seed':'42','history_size':'240','linear_pan_speed_dps':'10.0','linear_tilt_speed_dps':'5.0','linear_pan_direction':'right','linear_tilt_direction':'up'},
 'target_network': {'enabled':'true','multicast_group':'239.255.2.10','port':'50110','iface':'auto','ttl':'1','loopback':'true','interval_ms':'1000','target_id':'TGT-001','range_m':'1000.0'},
 'logging': {'directory':'logs','max_file_size_mb':'10','backup_count':'5'},
}
INTS = {('imu_receiver','port'),('imu_receiver','staleness_ms'),('imu_receiver','recv_buffer_bytes'),('visualization','angle_precision'),('simulation','interval_ms'),('simulation','random_seed'),('simulation','history_size'),('target_network','port'),('target_network','ttl'),('target_network','interval_ms'),('logging','max_file_size_mb'),('logging','backup_count')}
FLOATS = {('visualization',k) for k in ('pan_min_deg','pan_max_deg','tilt_min_deg','tilt_max_deg')} | {('target_network','range_m'),('simulation','linear_pan_speed_dps'),('simulation','linear_tilt_speed_dps')}
BOOLS = {('application','auto_start'),('imu_receiver','enabled'),('target_network','enabled'),('target_network','loopback')}

@dataclass
class Config:
    values: dict = field(default_factory=lambda: {s: dict(v) for s,v in DEFAULTS.items()})

    def get(self, section, key): return self.values[section][key]
    def set(self, section, key, value): self.values[section][key] = value
    def validate(self):
        for section, defaults in DEFAULTS.items():
            for key in defaults:
                v = self.get(section,key)
                if (section,key) in INTS:
                    if isinstance(v,bool): raise ValueError(f'{section}.{key} must be an integer')
                    self.set(section,key,int(v))
                elif (section,key) in FLOATS: self.set(section,key,finite_number(v,key))
                elif (section,key) in BOOLS:
                    if isinstance(v,str):
                        if v.lower() not in ('true','false','yes','no','1','0','on','off'): raise ValueError(f'{section}.{key} must be boolean')
                        v = v.lower() in ('true','yes','1','on')
                    self.set(section,key,bool(v))
                else: self.set(section,key,str(v).strip())
        for section in ('imu_receiver','target_network'):
            multicast_group(self.get(section,'multicast_group'))
            udp_port(self.get(section,'port'))
            if not self.get(section,'iface'): raise ValueError(f'{section}.iface is empty')
        if not self.get('imu_receiver','root_topic') or '/' in self.get('imu_receiver','root_topic'): raise ValueError('Invalid IMU root topic')
        if self.get('visualization','pan_min_deg') >= self.get('visualization','pan_max_deg') or self.get('visualization','tilt_min_deg') >= self.get('visualization','tilt_max_deg'): raise ValueError('Angle minimum must be below maximum')
        for s,k,lo,hi in [('imu_receiver','staleness_ms',50,600000),('imu_receiver','recv_buffer_bytes',0,16777216),('visualization','angle_precision',0,6),('simulation','interval_ms',20,60000),('simulation','history_size',1,10000),('target_network','interval_ms',20,60000),('target_network','ttl',0,255),('target_network','range_m',0,10000000),('logging','max_file_size_mb',1,1000),('logging','backup_count',0,100)]:
            if not lo <= self.get(s,k) <= hi: raise ValueError(f'{s}.{k} must be {lo}–{hi}')
        if self.get('simulation','mode') not in MODES: raise ValueError('Invalid simulation mode')
        for key in ('linear_pan_speed_dps','linear_tilt_speed_dps'):
            if not 0.01<=self.get('simulation',key)<=360: raise ValueError(f'simulation.{key} must be 0.01–360 degrees per second')
        if self.get('simulation','linear_pan_direction') not in ('left','right'): raise ValueError('Linear pan direction must be left or right')
        if self.get('simulation','linear_tilt_direction') not in ('up','down'): raise ValueError('Linear tilt direction must be up or down')
        if not self.get('target_network','target_id') or len(self.get('target_network','target_id'))>64: raise ValueError('Target ID must be 1–64 characters')
        if self.get('application','theme') not in ('dark','light'): raise ValueError('Invalid theme')
        if self.get('application','log_level') not in ('DEBUG','INFO','WARNING','ERROR'): raise ValueError('Invalid log level')
        if not self.get('logging','directory'): raise ValueError('Log directory is empty')
        return self

def load(path):
    cfg = configparser.ConfigParser()
    path = Path(path)
    if path.exists():
        try:
            with path.open(encoding='utf-8') as handle: cfg.read_file(handle)
        except (OSError, configparser.Error) as exc: raise ValueError(f'Cannot read configuration: {exc}') from exc
    values = {s: {k: cfg.get(s,k,fallback=v) for k,v in defaults.items()} for s,defaults in DEFAULTS.items()}
    return Config(values).validate()

def save(config, path):
    config.validate()
    parser = configparser.ConfigParser()
    for section, values in config.values.items(): parser[section] = {k: str(v).lower() if isinstance(v,bool) else str(v) for k,v in values.items()}
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile('w',dir=path.parent,prefix='.config-',suffix='.tmp',encoding='utf-8',delete=False) as handle:
            name = handle.name
            parser.write(handle)
            handle.flush(); os.fsync(handle.fileno())
        os.replace(name,path)
    finally:
        if name and os.path.exists(name): os.unlink(name)
