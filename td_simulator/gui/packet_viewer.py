import json
from PyQt6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QPlainTextEdit,QPushButton,QTabWidget,QFileDialog,QApplication

class PacketViewer(QWidget):
    def __init__(self):
        super().__init__(); layout=QVBoxLayout(self); self.tabs=QTabWidget(); layout.addWidget(self.tabs)
        self.imu=QPlainTextEdit(); self.target=QPlainTextEdit()
        for widget,title in [(self.imu,'Received IMU JSON'),(self.target,'Target Generator packet')]: widget.setReadOnly(True); self.tabs.addTab(widget,title)
        row=QHBoxLayout(); layout.addLayout(row)
        for name,callback in [('Copy JSON',self.copy),('Clear output',self.clear),('Export target JSON',self.export)]:
            button=QPushButton(name); button.clicked.connect(callback); row.addWidget(button)
    def show_imu(self,value): self.imu.setPlainText(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False))
    def show_target(self,value): self.target.setPlainText(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False))
    def copy(self): QApplication.clipboard().setText(self.tabs.currentWidget().toPlainText())
    def clear(self): self.tabs.currentWidget().clear()
    def export(self):
        path,_=QFileDialog.getSaveFileName(self,'Export target JSON','','JSON (*.json)')
        if path: open(path,'w',encoding='utf-8').write(self.target.toPlainText())
