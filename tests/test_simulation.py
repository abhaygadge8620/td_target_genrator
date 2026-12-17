import math
import pytest
from td_simulator.simulation.angle_validator import validate_angles
from pathlib import Path
from td_simulator.simulation.synthetic_generator import SyntheticGenerator,load_playback
from td_simulator.simulation.simulation_clock import SimulationClock

LIMITS={'pan_min_deg':-110.,'pan_max_deg':110.,'tilt_min_deg':0.,'tilt_max_deg':70.}

@pytest.mark.parametrize('pan',[-110,0,110])
@pytest.mark.parametrize('tilt',[0,35,70])
def test_boundaries(pan,tilt): assert validate_angles(pan,tilt,LIMITS)==(pan,tilt)

@pytest.mark.parametrize('pan,tilt',[(111,35),(-111,35),(0,-1),(0,71),(math.nan,35),(0,math.inf)])
def test_out_of_range(pan,tilt):
    with pytest.raises(ValueError): validate_angles(pan,tilt,LIMITS)

def test_states():
    g=SyntheticGenerator(); g.start(); assert g.next_sample().sequence==1
    g.pause(); assert g.next_sample() is None; g.resume(); assert g.next_sample().sequence==2
    g.stop(); assert g.next_sample() is None; g.reset(); assert g.sequence==0 and not g.history

def test_random_determinism():
    a=SyntheticGenerator('random',seed=42); b=SyntheticGenerator('random',seed=42)
    a.start(); b.start(); assert [(a.next_sample().pan,a.history[-1].tilt) for _ in range(5)]==[(b.next_sample().pan,b.history[-1].tilt) for _ in range(5)]

def test_playback(tmp_path):
    path=tmp_path/'samples.csv'; path.write_text('pan,tilt\n-110,0\n110,70\n',encoding='utf-8')
    g=SyntheticGenerator('playback'); g.set_playback(load_playback(path,LIMITS)); g.start()
    assert (g.next_sample().pan,g.next_sample().tilt)==(-110,70)

def test_linear_pan_and_tilt_reflect_at_limits():
    class FakeTime:
        now=0.0
        def __call__(self): return self.now
    now=FakeTime(); g=SyntheticGenerator('linear',LIMITS); g.clock=SimulationClock(now)
    g.set_linear(-110,0,110,35,'right','up'); g.start()
    assert (g.next_sample().pan,g.history[-1].tilt)==(-110,0)
    now.now=1; assert (g.next_sample().pan,g.history[-1].tilt)==(0,35)
    now.now=2; assert (g.next_sample().pan,g.history[-1].tilt)==(110,70)
    now.now=3; assert (g.next_sample().pan,g.history[-1].tilt)==(0,35)
    now.now=4; assert (g.next_sample().pan,g.history[-1].tilt)==(-110,0)
    g.pause(); now.now=104; assert g.next_sample() is None
    g.resume(); assert (g.next_sample().pan,g.history[-1].tilt)==(-110,0)

def test_linear_left_and_down_and_invalid_speed():
    class FakeTime:
        now=0.0
        def __call__(self): return self.now
    now=FakeTime(); g=SyntheticGenerator('linear',LIMITS); g.clock=SimulationClock(now)
    g.set_linear(110,70,10,5,'left','down'); g.start(); g.next_sample(); now.now=1
    sample=g.next_sample(); assert (sample.pan,sample.tilt)==(100,65)
    for invalid in (0,-1,float('nan'),float('inf')):
        with pytest.raises(ValueError): g.set_linear(0,35,invalid,5)

def test_demo_csv_tracks_stay_within_limits():
    folder=Path(__file__).resolve().parents[1]/'demo_tracks'
    for name in ('left_to_right_rising.csv','right_to_left_falling.csv','fast_cross_sweep.csv'):
        samples=load_playback(folder/name,LIMITS)
        assert len(samples)==61
        assert samples[0][0]!=samples[1][0] and samples[0][1]!=samples[1][1]
        assert all(-110<=pan<=110 and 0<=tilt<=70 for pan,tilt in samples)
