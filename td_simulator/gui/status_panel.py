from PyQt6.QtWidgets import QLabel

class StatusLabel(QLabel):
    def __init__(self,label): super().__init__(f'{label}: OFF'); self.label=label
    def set_status(self,status):
        color='#3ed49d' if status in ('RECEIVING','TRANSMITTING','RUNNING') else '#f0b95f' if status in ('WAITING','STALE','PAUSED') else '#f27474' if status in ('INVALID DATA','SOCKET ERROR') else '#a9bbd0'
        self.setText(f'{self.label}: {status}'); self.setStyleSheet(f'color:{color};font-weight:bold')
