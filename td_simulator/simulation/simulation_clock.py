import time

class SimulationClock:
    def __init__(self,clock=time.monotonic): self.clock=clock; self.reset()
    def reset(self): self.accumulated=0.; self.started=None
    def start(self): self.started=self.clock()
    def pause(self):
        if self.started is not None: self.accumulated+=self.clock()-self.started; self.started=None
    @property
    def elapsed(self): return self.accumulated+(self.clock()-self.started if self.started is not None else 0.)
