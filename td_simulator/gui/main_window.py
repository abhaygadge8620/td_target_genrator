import csv
import logging
from collections import deque
from datetime import datetime,timezone
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QGroupBox,QLabel,QPushButton,QComboBox,QLineEdit,QPlainTextEdit,QCheckBox,QFileDialog,QMessageBox,QScrollArea,QSplitter,QDoubleSpinBox
from ..configuration import save
from ..controller import Controller
from ..simulation.synthetic_generator import load_playback
from ..simulation.angle_validator import local_sector
from .compass_widget import CompassWidget
from .pan_widget import PanWidget
from .tilt_widget import TiltWidget
from .packet_viewer import PacketViewer
from .status_panel import StatusLabel
from .settings_dialog import SettingsDialog

class MainWindow(QMainWindow):
    def __init__(self,config,config_path):
        super().__init__(); self.config=config; self.config_path=config_path; self.controller=Controller(config,self); self.events=deque(maxlen=2000)
        self.setWindowTitle(config.get('application','name')); self.resize(1366,768); self._build(); self._connect(); self._theme()
        if config.get('application','auto_start') and config.get('imu_receiver','enabled'): self.start_imu()
    def _build(self):
        scroll=QScrollArea(); scroll.setWidgetResizable(True); self.setCentralWidget(scroll); root=QWidget(); scroll.setWidget(root); layout=QVBoxLayout(root); layout.setSpacing(10)
        header=QVBoxLayout(); layout.addLayout(header); title=QLabel('TD SIMULATOR'); title.setObjectName('title'); title.setAlignment(Qt.AlignmentFlag.AlignHCenter); header.addWidget(title)
        status_row=QHBoxLayout(); status_row.addStretch(); header.addLayout(status_row)
        self.imu_status=StatusLabel('IMU'); self.imu_status.set_status('DISCONNECTED'); self.target_status=StatusLabel('Target'); self.sim_status=StatusLabel('Simulation'); self.sim_status.set_status('STOPPED')
        for label in (self.imu_status,self.target_status,self.sim_status): status_row.addWidget(label)
        settings=QPushButton('Settings'); settings.clicked.connect(self.open_settings); status_row.addWidget(settings)
        splitter=QSplitter(Qt.Orientation.Horizontal); layout.addWidget(splitter,2)
        left=QWidget(); left_layout=QVBoxLayout(left); splitter.addWidget(left)
        right=QWidget(); right_layout=QVBoxLayout(right); splitter.addWidget(right); splitter.setSizes([680,680])
        imu=QGroupBox('IMU telemetry · read only'); left_layout.addWidget(imu); grid=QGridLayout(imu)
        self.compass=CompassWidget(); grid.addWidget(self.compass,0,4,5,1)
        self.imu_values={}
        for i,(key,name) in enumerate([('heading','Heading'),('pitch','Pitch'),('roll','Roll'),('rate_hz','Packet frequency'),('age_ms','Packet age'),('sequence','Last sequence'),('received','Received packets'),('invalid','Invalid packets'),('duplicates','Duplicates'),('out_of_order','Out of order'),('gaps','Sequence gaps'),('last_timestamp','Source timestamp')]):
            value=QLabel('—'); self.imu_values[key]=value; row=i//2; col=(i%2)*2; grid.addWidget(QLabel(name),row,col); grid.addWidget(value,row,col+1)
        imu_buttons=QHBoxLayout(); grid.addLayout(imu_buttons,5,0,1,5)
        for text,handler in [('Start IMU reception',self.start_imu),('Stop IMU reception',self.stop_imu)]:
            b=QPushButton(text); b.clicked.connect(handler); imu_buttons.addWidget(b)
        sim=QGroupBox('Offline angular simulation'); left_layout.addWidget(sim); form=QGridLayout(sim)
        self.mode=QComboBox(); self.mode.addItems(['manual','static','random','linear','playback']); self.mode.setCurrentText(self.config.get('simulation','mode')); form.addWidget(QLabel('Mode'),0,0); form.addWidget(self.mode,0,1)
        self.sample_id=QLabel('—'); form.addWidget(QLabel('Sample ID'),0,2); form.addWidget(self.sample_id,0,3)
        self.pan_input=QLineEdit('0'); self.tilt_input=QLineEdit('35'); form.addWidget(QLabel('Local pan °'),1,0); form.addWidget(self.pan_input,1,1); form.addWidget(QLabel('Local tilt °'),1,2); form.addWidget(self.tilt_input,1,3)
        self.input_status=QLabel('Valid input'); form.addWidget(self.input_status,2,0,1,2); self.sector=QLabel('CENTER'); form.addWidget(QLabel('Local sector'),2,2); form.addWidget(self.sector,2,3)
        self.pan_speed=QDoubleSpinBox(); self.tilt_speed=QDoubleSpinBox()
        for widget,key in ((self.pan_speed,'linear_pan_speed_dps'),(self.tilt_speed,'linear_tilt_speed_dps')):
            widget.setRange(0.01,360.0); widget.setDecimals(2); widget.setSuffix(' °/s'); widget.setValue(self.config.get('simulation',key)); widget.setToolTip('Applied when the simulation starts')
        self.pan_direction=QComboBox(); self.pan_direction.addItems(['right','left']); self.pan_direction.setCurrentText(self.config.get('simulation','linear_pan_direction'))
        self.tilt_direction=QComboBox(); self.tilt_direction.addItems(['up','down']); self.tilt_direction.setCurrentText(self.config.get('simulation','linear_tilt_direction'))
        form.addWidget(QLabel('Pan speed'),3,0); form.addWidget(self.pan_speed,3,1); form.addWidget(QLabel('Pan direction'),3,2); form.addWidget(self.pan_direction,3,3)
        form.addWidget(QLabel('Tilt speed'),4,0); form.addWidget(self.tilt_speed,4,1); form.addWidget(QLabel('Tilt direction'),4,2); form.addWidget(self.tilt_direction,4,3)
        self.pan_widget=PanWidget(); self.tilt_widget=TiltWidget(); form.addWidget(QLabel('Pan'),5,0); form.addWidget(self.pan_widget,5,1,1,3); form.addWidget(QLabel('Tilt'),6,0); form.addWidget(self.tilt_widget,6,1,1,3)
        limits=self.config.values['visualization']; self.pan_widget.set_values(limits['pan_min_deg'],limits['pan_max_deg'],0); self.tilt_widget.set_values(limits['tilt_min_deg'],limits['tilt_max_deg'],35)
        self.history=QPlainTextEdit(); self.history.setReadOnly(True); self.history.setMaximumHeight(105); form.addWidget(QLabel('Sample history'),7,0); form.addWidget(self.history,7,1,1,3)
        controls=QHBoxLayout(); form.addLayout(controls,8,0,1,4)
        for name,handler in [('Load playback',self.load_playback),('Start',self.start_sim),('Stop',self.controller.stop_simulation),('Pause',self.controller.pause_simulation),('Resume',self.controller.resume_simulation),('Reset',self.reset_sim)]:
            b=QPushButton(name); b.clicked.connect(handler); controls.addWidget(b)
        diag=QGroupBox('Target Generator multicast · offline samples'); left_layout.addWidget(diag); drow=QHBoxLayout(diag)
        for name,handler in [('Start Target Transmission',self.start_target),('Stop Target Transmission',self.stop_target)]:
            b=QPushButton(name); b.clicked.connect(handler); drow.addWidget(b)
        self.target_stats=QLabel('0 packets · 0 bytes · last: —'); drow.addWidget(self.target_stats)
        target_details=QGridLayout(); left_layout.addLayout(target_details)
        self.target_endpoint=QLabel(); self.target_endpoint.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.current_sample=QLabel('Current offline sample: —')
        target_details.addWidget(QLabel('Target destination'),0,0); target_details.addWidget(self.target_endpoint,0,1)
        target_details.addWidget(self.current_sample,1,0,1,2)
        self._update_target_endpoint()
        right_layout.addWidget(QLabel('Packet inspector')); self.packet_viewer=PacketViewer(); right_layout.addWidget(self.packet_viewer,2)
        right_layout.addWidget(QLabel('Event log')); self.event_log=QPlainTextEdit(); self.event_log.setReadOnly(True); right_layout.addWidget(self.event_log,1)
        log_controls=QHBoxLayout(); right_layout.addLayout(log_controls); self.autoscroll=QCheckBox('Auto-scroll'); self.autoscroll.setChecked(True); log_controls.addWidget(self.autoscroll)
        for name,handler in [('Clear log',self.clear_log),('Export log',self.export_log)]:
            b=QPushButton(name); b.clicked.connect(handler); log_controls.addWidget(b)
    def _connect(self):
        self.controller.sample_ready.connect(self.on_sample); self.controller.simulation_state.connect(self.on_sim_state); self.controller.error.connect(self.on_error)
        self.mode.currentTextChanged.connect(self.change_mode); self.pan_input.textChanged.connect(self.validate_input); self.tilt_input.textChanged.connect(self.validate_input)
        self.change_mode(self.mode.currentText())
    def _theme(self):
        if self.config.get('application','theme')=='light': self.setStyleSheet('QMainWindow,QWidget {background:#f4f7fb;color:#172435} QGroupBox {border:1px solid #b7c6d7;border-radius:7px;margin-top:10px;padding:8px} QPushButton {padding:5px} QTabBar::tab {background:#e3eaf3;color:#172435;padding:7px} QTabBar::tab:selected {background:#b8d4e7;color:#102238} QLineEdit,QPlainTextEdit,QComboBox {background:white;color:#172435;border:1px solid #aebed0;padding:4px}')
        else: self.setStyleSheet('QMainWindow,QWidget {background:#0b1725;color:#dbe8f5} QGroupBox {border:1px solid #31445c;border-radius:7px;margin-top:10px;padding:8px} QLineEdit,QPlainTextEdit,QComboBox {background:#14253a;color:#eaf3fc;border:1px solid #45617e;padding:4px} QPushButton {background:#1b3b56;color:#eaf3fc;border:1px solid #4e7999;border-radius:4px;padding:5px} QPushButton:hover {background:#285678} QLabel#title {font-size:18px;font-weight:bold;color:#65c9e7}')
    def log_event(self,severity,module,message):
        stamp=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC'); line=f'{stamp} | {severity} | {module} | {message}'; self.events.append(line); self.event_log.setPlainText('\n'.join(self.events))
        if self.autoscroll.isChecked(): self.event_log.verticalScrollBar().setValue(self.event_log.verticalScrollBar().maximum())
        getattr(logging.getLogger(module),severity.lower(),logging.getLogger(module).info)(message)
    def clear_log(self): self.events.clear(); self.event_log.clear()
    def export_log(self):
        path,_=QFileDialog.getSaveFileName(self,'Export event log','','Text (*.txt)')
        if path: open(path,'w',encoding='utf-8').write('\n'.join(self.events))
    def start_imu(self):
        self.controller.start_imu(); self._attach_imu(); self.log_event('INFO','imu',f"Reception started on {self.config.get('imu_receiver','iface')}")
    def _attach_imu(self):
        worker=self.controller.imu
        if worker: worker.telemetry.connect(self.on_telemetry); worker.state_changed.connect(self.imu_status.set_status); worker.statistics.connect(self.on_statistics); worker.failure.connect(lambda m:self.log_event('WARNING','imu',m))
    def stop_imu(self): self.controller.stop_imu(); self.imu_status.set_status('DISCONNECTED')
    def on_telemetry(self,item):
        precision=self.config.get('visualization','angle_precision')
        for key,value in [('heading',item.heading),('pitch',item.pitch),('roll',item.roll)]: self.imu_values[key].setText(f'{value:.{precision}f}°')
        self.compass.set_heading(item.heading); self.packet_viewer.show_imu(item.payload)
    def on_statistics(self,s):
        for key in ('received','invalid','duplicates','out_of_order','gaps','sequence','last_timestamp'):
            self.imu_values[key].setText(str(s[key]) if s[key] is not None else '—')
        self.imu_values['rate_hz'].setText(f"{s['rate_hz']:.1f} Hz"); self.imu_values['age_ms'].setText(f"{s['age_ms']} ms" if s['age_ms'] is not None else '—')
    def validate_input(self):
        try: self.controller.sim.set_manual(self.pan_input.text(),self.tilt_input.text()); self.input_status.setText('Valid input'); self.input_status.setStyleSheet('color:#3ed49d')
        except ValueError as exc: self.input_status.setText(str(exc)); self.input_status.setStyleSheet('color:#f27474')
    def change_mode(self,mode):
        self.controller.sim.mode=mode
        for widget in (self.pan_speed,self.tilt_speed,self.pan_direction,self.tilt_direction): widget.setEnabled(mode=='linear')
    def load_playback(self):
        path,_=QFileDialog.getOpenFileName(self,'Load recorded samples','','Samples (*.json *.csv)')
        if not path: return
        try: self.controller.sim.set_playback(load_playback(path,self.config.values['visualization'])); self.mode.setCurrentText('playback'); self.log_event('INFO','simulation',f'Loaded {len(self.controller.sim.playback)} samples')
        except (OSError,ValueError) as exc: self.on_error(str(exc))
    def start_sim(self):
        try:
            simulation=self.config.values['simulation']; simulation['mode']=self.mode.currentText()
            simulation['linear_pan_speed_dps']=self.pan_speed.value(); simulation['linear_tilt_speed_dps']=self.tilt_speed.value()
            simulation['linear_pan_direction']=self.pan_direction.currentText(); simulation['linear_tilt_direction']=self.tilt_direction.currentText()
            save(self.config,self.config_path)
            self.controller.start_simulation(self.pan_input.text(),self.tilt_input.text(),self.pan_speed.value(),self.tilt_speed.value(),self.pan_direction.currentText(),self.tilt_direction.currentText())
            if self.config.get('target_network','enabled'): self.start_target()
        except (ValueError,OSError) as exc: self.on_error(str(exc))
    def reset_sim(self): self.controller.reset_simulation(); self.history.clear(); self.sample_id.setText('—')
    def on_sample(self,sample):
        self.sample_id.setText(sample.sample_id); self.sector.setText(local_sector(sample.pan)); limits=self.config.values['visualization']
        self.current_sample.setText(f'Current offline sample: pan {sample.pan:.2f}° → bearing {sample.pan % 360:.2f}° · tilt {sample.tilt:.2f}° → elevation {sample.tilt:.2f}° · range {self.config.get("target_network","range_m"):g} m')
        self.pan_widget.set_values(limits['pan_min_deg'],limits['pan_max_deg'],sample.pan); self.tilt_widget.set_values(limits['tilt_min_deg'],limits['tilt_max_deg'],sample.tilt)
        self.history.setPlainText('\n'.join(f'{s.sequence:06d} | {s.pan:.2f}° | {s.tilt:.2f}° | {s.timestamp}' for s in self.controller.sim.history))
        self.history.verticalScrollBar().setValue(self.history.verticalScrollBar().maximum())
    def on_sim_state(self,state): self.sim_status.set_status(state); self.log_event('INFO','simulation',state)
    def start_target(self):
        try: self.controller.start_target()
        except ValueError as exc: self.on_error(str(exc)); return
        self._attach_target(); self.log_event('INFO','target',f"Transmission requested on {self.config.get('target_network','iface')}")
    def _attach_target(self):
        worker=self.controller.target
        if worker: worker.transmitted.connect(self.on_transmitted); worker.state_changed.connect(self.target_status.set_status); worker.failure.connect(lambda m:self.log_event('ERROR','target',m))
    def stop_target(self): self.controller.stop_target(); self.target_status.set_status('OFF')
    def on_transmitted(self,packet,size):
        self.packet_viewer.show_target(packet); self.packet_viewer.tabs.setCurrentWidget(self.packet_viewer.target); worker=self.controller.target
        if worker: self.target_stats.setText(f'{worker.count} packets · {worker.bytes_sent} bytes · last: {packet["timestamp"]}')
    def on_error(self,message): self.log_event('ERROR','application',message); QMessageBox.warning(self,'Simulator error',message)
    def open_settings(self):
        dialog=SettingsDialog(self.config,self)
        if dialog.exec():
            try: save(dialog.config,self.config_path)
            except (OSError,ValueError) as exc: self.on_error(f'Could not save settings: {exc}'); return
            self.config=dialog.config; self.controller.apply(self.config); self._attach_imu(); self._theme(); self._update_target_endpoint(); self.mode.setCurrentText(self.config.get('simulation','mode'))
            self.pan_speed.setValue(self.config.get('simulation','linear_pan_speed_dps')); self.tilt_speed.setValue(self.config.get('simulation','linear_tilt_speed_dps'))
            self.pan_direction.setCurrentText(self.config.get('simulation','linear_pan_direction')); self.tilt_direction.setCurrentText(self.config.get('simulation','linear_tilt_direction'))
            self.target_status.set_status('OFF'); self.log_event('INFO','configuration','Settings saved and applied')
    def _update_target_endpoint(self):
        self.target_endpoint.setText(f"{self.config.get('target_network','multicast_group')}:{self.config.get('target_network','port')} / UDP multicast")
    def closeEvent(self,event): self.controller.close(); self.log_event('INFO','application','Shutdown'); super().closeEvent(event)
