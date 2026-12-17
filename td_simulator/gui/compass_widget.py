import math
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor,QPainter,QPen
from PyQt6.QtWidgets import QWidget

class CompassWidget(QWidget):
    def __init__(self): super().__init__(); self.heading=None; self.setMinimumSize(120,120)
    def set_heading(self,value): self.heading=value; self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side=min(self.width(),self.height()); p.translate(self.width()/2,self.height()/2); r=side*.43
        p.setPen(QPen(QColor('#67809c'),2)); p.drawEllipse(int(-r),int(-r),int(2*r),int(2*r))
        for text,x,y in [('N',0,-r+12),('E',r-12,5),('S',0,r-5),('W',-r+12,5)]: p.drawText(int(x-6),int(y),text)
        if self.heading is not None:
            angle=math.radians(self.heading); p.setPen(QPen(QColor('#3ed49d'),4)); p.drawLine(0,0,int(math.sin(angle)*r*.72),int(-math.cos(angle)*r*.72))
