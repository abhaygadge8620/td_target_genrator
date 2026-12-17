from .pan_widget import PanWidget

class TiltWidget(PanWidget):
    def __init__(self): super().__init__(); self.low=0; self.high=70; self.value=35
