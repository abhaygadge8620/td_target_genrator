"""Read-only multicast worker; Qt signals marshal results to the GUI thread."""
import logging
import socket
import time
from collections import deque
from threading import Event
from PyQt6.QtCore import QThread, pyqtSignal
from ..models import ImuTelemetry
from .socket_manager import ReceiverSocket
from .umc1_decoder import decode, TopicIgnored

class ImuReceiver(QThread):
    telemetry = pyqtSignal(object)
    state_changed = pyqtSignal(str)
    statistics = pyqtSignal(object)
    failure = pyqtSignal(str)
    def __init__(self,settings,socket_factory=ReceiverSocket):
        super().__init__(); self.settings=settings; self.socket_factory=socket_factory
        self.stop_event=Event(); self.state='DISCONNECTED'; self.received=0; self.invalid=0; self.duplicates=0; self.out_of_order=0; self.gaps=0; self.last_sequence=None; self.last_monotonic=None; self.last_timestamp=None; self.times=deque(maxlen=2000); self.last_ui_emit=0.; self.last_stats_emit=0.; self.last_error_emit=0.
    def set_state(self,value):
        if self.state!=value:
            self.state=value; logging.getLogger(__name__).info('IMU state: %s',value); self.state_changed.emit(value)
    def stats(self):
        now=time.monotonic(); cutoff=now-5
        while self.times and self.times[0]<cutoff: self.times.popleft()
        window=min(5.,max(1.,now-self.times[0])) if self.times else 1.
        return {'received':self.received,'invalid':self.invalid,'duplicates':self.duplicates,'out_of_order':self.out_of_order,'gaps':self.gaps,'sequence':self.last_sequence,'age_ms':None if self.last_monotonic is None else int((now-self.last_monotonic)*1000),'rate_hz':len(self.times)/window,'last_timestamp':self.last_timestamp}
    def process(self,data):
        try: packet=decode(data,self.settings['root_topic'])
        except TopicIgnored: return
        except ValueError as exc:
            self.invalid+=1; self.set_state('INVALID DATA')
            if time.monotonic()-self.last_error_emit>=1:
                self.last_error_emit=time.monotonic(); self.failure.emit(str(exc)); logging.getLogger(__name__).warning('Packet rejected: %s',exc)
            return
        if packet.sequence==self.last_sequence:
            self.duplicates+=1; return
        if self.last_sequence is not None:
            delta=(packet.sequence-self.last_sequence) & 0xffffffff
            if delta>0x80000000: self.out_of_order+=1; return
            if delta>1: self.gaps+=delta-1
        self.last_sequence=packet.sequence
        now=time.monotonic(); self.last_monotonic=now; self.last_timestamp=packet.timestamp_ms
        self.times.append(now); self.received+=1
        values=packet.payload['euler_deg' if packet.topic.endswith('NAV_PARA1') else 'angles_deg']
        if now-self.last_ui_emit>=0.1:
            self.last_ui_emit=now; self.telemetry.emit(ImuTelemetry(values[2],values[1],values[0],packet.sequence,packet.timestamp_ms,packet.payload))
        self.set_state('RECEIVING')
    def run(self):
        manager=self.socket_factory()
        try:
            manager.open(self.settings['multicast_group'],self.settings['port'],self.settings['iface'],self.settings['recv_buffer_bytes'])
            self.set_state('WAITING')
            while not self.stop_event.is_set():
                try: data,_=manager.recv()
                except socket.timeout:
                    if self.last_monotonic and (time.monotonic()-self.last_monotonic)*1000>self.settings['staleness_ms']: self.set_state('STALE')
                    self.statistics.emit(self.stats()); continue
                except OSError:
                    if self.stop_event.is_set(): break
                    raise
                self.process(data)
                if time.monotonic()-self.last_stats_emit>=0.2:
                    self.last_stats_emit=time.monotonic(); self.statistics.emit(self.stats())
        except (OSError,ValueError) as exc:
            self.set_state('SOCKET ERROR'); self.failure.emit(str(exc)); logging.getLogger(__name__).exception('IMU socket failure')
        finally:
            manager.close()
            if self.state!='SOCKET ERROR': self.set_state('DISCONNECTED')
    def stop(self): self.stop_event.set(); self.wait(1500)
