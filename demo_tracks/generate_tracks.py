"""Regenerate three bounded, one-second-interval offline tracking demos."""
import csv
from pathlib import Path
import sys
if __package__ in (None,''):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from td_simulator.simulation.synthetic_generator import reflected_position

LOW_PAN,HIGH_PAN=-110.0,110.0
LOW_TILT,HIGH_TILT=0.0,70.0
TRACKS={
    'left_to_right_rising.csv':(-100.0,5.0,8.0,3.0,1,1),
    'right_to_left_falling.csv':(100.0,65.0,12.0,4.0,-1,-1),
    'fast_cross_sweep.csv':(0.0,35.0,20.0,6.0,1,-1),
}

def main():
    for filename,(pan0,tilt0,pan_speed,tilt_speed,pan_direction,tilt_direction) in TRACKS.items():
        path=Path(__file__).with_name(filename)
        with path.open('w',newline='',encoding='utf-8') as handle:
            writer=csv.writer(handle); writer.writerow(('time_s','pan','tilt'))
            for second in range(61):
                pan=reflected_position(pan0,pan_speed,pan_direction,second,LOW_PAN,HIGH_PAN)
                tilt=reflected_position(tilt0,tilt_speed,tilt_direction,second,LOW_TILT,HIGH_TILT)
                writer.writerow((second,f'{pan:.2f}',f'{tilt:.2f}'))

if __name__=='__main__': main()
