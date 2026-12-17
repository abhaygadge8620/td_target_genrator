"""Coordinates independent IMU, offline simulation, and target sender lifecycles."""
import logging
from PyQt6.QtCore import QObject,QTimer,pyqtSignal
from .network.imu_receiver import ImuReceiver
from .network.target_publisher import TargetPublisher
from .simulation.synthetic_generator import SyntheticGenerator

class Controller(QObject):
    sample_ready=pyqtSignal(object)
    simulation_state=pyqtSignal(str)
    error=pyqtSignal(str)
    def __init__(self,config,parent=None):
        super().__init__(parent); self.config=config; self.imu=None; self.target=None; self.sim=self._make_sim(); self.timer=QTimer(self); self.timer.timeout.connect(self.tick)
    def _make_sim(self):
        c=self.config
        return SyntheticGenerator(c.get('simulation','mode'),c.values['visualization'],c.get('simulation','random_seed'),c.get('simulation','history_size'))
    def start_imu(self):
        self.stop_imu(); self.imu=ImuReceiver(self.config.values['imu_receiver']); self.imu.failure.connect(self.error); QTimer.singleShot(0,self.imu.start); logging.getLogger(__name__).info('IMU receiver started')
    def stop_imu(self):
        if self.imu: self.imu.stop(); self.imu=None; logging.getLogger(__name__).info('IMU receiver stopped')
    def start_target(self):
        if self.sim.state!='RUNNING': raise ValueError('Start offline simulation before target transmission')
        self.stop_target(); self.target=TargetPublisher(self.config.values['target_network'],self.config.values['visualization']); self.target.failure.connect(self.error)
        if self.sim.history: self.target.update_sample(self.sim.history[-1])
        QTimer.singleShot(0,self.target.start); logging.getLogger(__name__).info('Target transmission started')
    def stop_target(self):
        if self.target: self.target.stop(); self.target=None; logging.getLogger(__name__).info('Target transmission stopped')
    def start_simulation(self,pan,tilt,pan_speed=None,tilt_speed=None,pan_direction=None,tilt_direction=None):
        self.sim.set_manual(pan,tilt); self.sim.set_static(pan,tilt)
        if self.sim.mode=='linear':
            s=self.config.values['simulation']
            self.sim.set_linear(pan,tilt,pan_speed if pan_speed is not None else s['linear_pan_speed_dps'],tilt_speed if tilt_speed is not None else s['linear_tilt_speed_dps'],pan_direction or s['linear_pan_direction'],tilt_direction or s['linear_tilt_direction'])
        self.sim.start(); self.timer.start(self.config.get('simulation','interval_ms')); self.simulation_state.emit('RUNNING'); self.tick()
    def tick(self):
        try:
            sample=self.sim.next_sample()
            if sample:
                self.sample_ready.emit(sample)
                if self.target: self.target.update_sample(sample)
        except ValueError as exc: self.error.emit(str(exc)); self.stop_simulation()
    def stop_simulation(self): self.timer.stop(); self.sim.stop(); self.stop_target(); self.simulation_state.emit('STOPPED')
    def pause_simulation(self):
        self.timer.stop(); self.sim.pause()
        if self.target: self.target.pause()
        self.simulation_state.emit(self.sim.state)
    def resume_simulation(self):
        self.sim.resume()
        if self.target: self.target.resume()
        self.timer.start(self.config.get('simulation','interval_ms')); self.simulation_state.emit(self.sim.state)
    def reset_simulation(self): self.timer.stop(); self.stop_target(); self.sim.reset(); self.simulation_state.emit('STOPPED')
    def apply(self,config):
        imu_running=self.imu is not None
        self.stop_imu(); self.stop_target(); self.stop_simulation(); self.config=config; self.sim=self._make_sim()
        if imu_running and config.get('imu_receiver','enabled'): self.start_imu()
    def close(self): self.timer.stop(); self.stop_imu(); self.stop_target()
