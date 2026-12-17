from copy import deepcopy
from PyQt6.QtCore import QThread,pyqtSignal
from PyQt6.QtWidgets import QDialog,QVBoxLayout,QTabWidget,QFormLayout,QWidget,QLineEdit,QSpinBox,QDoubleSpinBox,QComboBox,QCheckBox,QPushButton,QHBoxLayout,QMessageBox
from ..configuration import Config,DEFAULTS
from ..network.interfaces import list_interfaces
from ..network.socket_manager import ReceiverSocket,SenderSocket

class SocketTest(QThread):
    result=pyqtSignal(str)
    def __init__(self,kind,settings): super().__init__(); self.kind=kind; self.settings=settings
    def run(self):
        sock=ReceiverSocket() if self.kind=='imu' else SenderSocket()
        try:
            s=self.settings
            if self.kind=='imu': sock.open(s['multicast_group'],s['port'],s['iface'],s['recv_buffer_bytes'])
            else: sock.open(s['multicast_group'],s['port'],s['iface'],s['ttl'],s['loopback'])
            self.result.emit('Socket opened successfully.')
        except Exception as exc: self.result.emit(str(exc))
        finally: sock.close()

class SettingsDialog(QDialog):
    def __init__(self,config,parent=None):
        super().__init__(parent); self.setWindowTitle('Settings'); self.resize(650,540); self.config=Config(deepcopy(config.values)); self.inputs={}; self.test_worker=None
        root=QVBoxLayout(self); self.tabs=QTabWidget(); root.addWidget(self.tabs)
        sections=[('IMU Network','imu_receiver'),('Target Network','target_network'),('Angular Visualization','visualization'),('Simulation','simulation'),('Application','application')]
        for title,section in sections:
            page=QWidget(); form=QFormLayout(page); self.tabs.addTab(page,title)
            keys=list(DEFAULTS[section]);
            if section=='application': keys+=list(DEFAULTS['logging'])
            for key in keys:
                source='logging' if key in DEFAULTS['logging'] and section=='application' else section
                if (source,key) in self.inputs: continue
                value=self.config.get(source,key)
                if key=='iface':
                    widget=QComboBox(); widget.setEditable(True); self._fill_interfaces(widget,value)
                elif key in ('mode','theme','log_level','linear_pan_direction','linear_tilt_direction'):
                    widget=QComboBox(); widget.addItems({'mode':['manual','static','random','linear','playback'],'theme':['dark','light'],'log_level':['DEBUG','INFO','WARNING','ERROR'],'linear_pan_direction':['right','left'],'linear_tilt_direction':['up','down']}[key]); widget.setCurrentText(str(value))
                elif isinstance(value,bool): widget=QCheckBox(); widget.setChecked(value)
                elif isinstance(value,int): widget=QSpinBox(); widget.setRange(-2147483647,2147483647); widget.setValue(value)
                elif isinstance(value,float): widget=QDoubleSpinBox(); widget.setRange(-1000000,1000000); widget.setDecimals(4); widget.setValue(value)
                else: widget=QLineEdit(str(value))
                self.inputs[(source,key)]=widget
                label='Send automatically when simulation starts' if (source,key)==('target_network','enabled') else key.replace('_',' ').title()
                form.addRow(label,widget)
            if section in ('imu_receiver','target_network'):
                row=QHBoxLayout(); refresh=QPushButton('Refresh Interfaces'); refresh.clicked.connect(self.refresh_interfaces); row.addWidget(refresh)
                test=QPushButton('Test Reception' if section=='imu_receiver' else 'Test Socket'); test.clicked.connect(lambda _,s=section:self.test_socket(s)); row.addWidget(test); form.addRow(row)
            if section=='application':
                restore=QPushButton('Restore Defaults'); restore.clicked.connect(self.restore_defaults); form.addRow(restore)
        row=QHBoxLayout(); root.addLayout(row); row.addStretch()
        for text,handler in [('Save and Apply',self.accept),('Cancel',self.reject)]:
            button=QPushButton(text); button.clicked.connect(handler); row.addWidget(button)
    def _fill_interfaces(self,combo,current):
        combo.clear(); combo.addItem('Automatic OS Default','auto')
        for item in list_interfaces(): combo.addItem(f'{item.description} | {item.address} | {item.netmask} | {"up" if item.up else "down"} | {"loopback" if item.loopback else "network"}',item.address)
        match=combo.findData(current)
        if match>=0: combo.setCurrentIndex(match)
        else: combo.setCurrentText(current)
    def refresh_interfaces(self):
        for section in ('imu_receiver','target_network'):
            combo=self.inputs[(section,'iface')]; current=combo.currentData() if combo.currentIndex()>=0 else combo.currentText(); self._fill_interfaces(combo,current)
    def collect(self):
        values=deepcopy(self.config.values)
        for (section,key),widget in self.inputs.items():
            if isinstance(widget,QCheckBox): value=widget.isChecked()
            elif isinstance(widget,(QSpinBox,QDoubleSpinBox)): value=widget.value()
            elif isinstance(widget,QComboBox): value=widget.currentData() if key=='iface' and widget.currentIndex()>=0 else widget.currentText()
            else: value=widget.text().strip()
            values[section][key]=value
        return Config(values).validate()
    def restore_defaults(self):
        self.config=Config().validate()
        for (section,key),widget in self.inputs.items():
            value=self.config.get(section,key)
            if isinstance(widget,QCheckBox): widget.setChecked(value)
            elif isinstance(widget,(QSpinBox,QDoubleSpinBox)): widget.setValue(value)
            elif isinstance(widget,QComboBox):
                if key=='iface': self._fill_interfaces(widget,value)
                else: widget.setCurrentText(str(value))
            else: widget.setText(str(value))
    def test_socket(self,section):
        try: config=self.collect()
        except ValueError as exc: QMessageBox.warning(self,'Invalid settings',str(exc)); return
        self.test_worker=SocketTest('imu' if section=='imu_receiver' else 'target',config.values[section]); self.test_worker.result.connect(lambda message:QMessageBox.information(self,'Socket test',message)); self.test_worker.start()
    def accept(self):
        try: self.config=self.collect()
        except ValueError as exc: QMessageBox.warning(self,'Invalid settings',str(exc)); return
        super().accept()
