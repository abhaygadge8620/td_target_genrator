from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter,QColor,QPen

class PanWidget(QWidget):
    def __init__(self): super().__init__(); self.low=-110; self.high=110; self.value=0; self.setMinimumHeight(54)
    def set_values(self,low,high,value): self.low,self.high,self.value=low,high,value; self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); w=self.width()-30; y=27
        p.setPen(QPen(QColor('#526985'),7)); p.drawLine(15,y,15+w,y)
        x=15+w*(self.value-self.low)/(self.high-self.low); p.setPen(QPen(QColor('#3ed49d'),12)); p.drawPoint(int(x),y)
        p.setPen(QColor('#a9bbd0')); p.drawText(10,50,f'{self.low:g}°'); p.drawText(self.width()-70,50,f'{self.high:g}°')
