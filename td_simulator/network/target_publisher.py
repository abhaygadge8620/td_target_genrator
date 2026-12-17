"""Opt-in Target Generator v1 sender driven solely by offline samples."""
import json
import logging
import time
from threading import Event,Lock
from PyQt6.QtCore import QThread,pyqtSignal
from ..models import utc_now
from ..simulation.angle_validator import validate_angles
from .socket_manager import SenderSocket

def build_packet(sample,sequence,target_id,range_m,elapsed_s,limits):
    if sample is None: raise ValueError('Start offline simulation before target transmission')
    pan,tilt=validate_angles(sample.pan,sample.tilt,limits)
    return {
        'protocol_version':1,
        'target_id':target_id.strip(),
        'sequence':sequence,
        'timestamp':utc_now(),
        'mode':'range_bearing_elevation',
        'dimension':3,
        'elapsed_s':round(elapsed_s,3),
        'coordinates':{
            'range':round(range_m,3),
            'bearing':round(pan % 360,6),
            'elevation':round(tilt,6),
        },
        'units':{'range':'m','bearing':'deg','elevation':'deg'},
    }

def encode_packet(packet):
    return json.dumps(packet,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')

class TargetPublisher(QThread):
    transmitted=pyqtSignal(object,int)
    state_changed=pyqtSignal(str)
    failure=pyqtSignal(str)
    def __init__(self,settings,limits,socket_factory=SenderSocket):
        super().__init__(); self.settings=settings; self.limits=limits; self.socket_factory=socket_factory; self.stop_event=Event(); self.lock=Lock(); self.sample=None; self.sequence=0; self.count=0; self.bytes_sent=0; self.paused=False; self.paused_at=None; self.started_at=None
    def update_sample(self,sample):
        with self.lock: self.sample=sample
    def run(self):
        manager=self.socket_factory(); failed=False; self.started_at=time.monotonic()
        try:
            s=self.settings; manager.open(s['multicast_group'],s['port'],s['iface'],s['ttl'],s['loopback']); self.state_changed.emit('TRANSMITTING')
            while not self.stop_event.is_set():
                with self.lock:
                    sample=self.sample; paused=self.paused
                    elapsed=time.monotonic()-self.started_at if self.started_at is not None else 0
                if paused:
                    self.stop_event.wait(0.05); continue
                if sample is not None:
                    packet=build_packet(sample,self.sequence+1,s['target_id'],s['range_m'],elapsed,self.limits)
                    size=manager.send(encode_packet(packet)); self.sequence+=1; self.count+=1; self.bytes_sent+=size; self.transmitted.emit(packet,size)
                self.stop_event.wait(s['interval_ms']/1000)
        except (OSError,ValueError) as exc:
            failed=True; self.failure.emit(str(exc)); self.state_changed.emit('SOCKET ERROR'); logging.getLogger(__name__).exception('Target socket failure')
        finally:
            manager.close()
            if not failed: self.state_changed.emit('OFF')
    def stop(self): self.stop_event.set(); self.wait(1500)
    def pause(self):
        with self.lock:
            if not self.paused: self.paused=True; self.paused_at=time.monotonic()
        self.state_changed.emit('PAUSED')
    def resume(self):
        with self.lock:
            if self.paused:
                if self.started_at is not None: self.started_at+=time.monotonic()-self.paused_at
                self.paused=False; self.paused_at=None
        self.state_changed.emit('TRANSMITTING')
