from ..utils.validators import finite_number

def validate_angles(pan,tilt,limits):
    pan=finite_number(pan,'Pan'); tilt=finite_number(tilt,'Tilt')
    if not limits['pan_min_deg'] <= pan <= limits['pan_max_deg']: raise ValueError(f"Pan must be {limits['pan_min_deg']} to {limits['pan_max_deg']} degrees")
    if not limits['tilt_min_deg'] <= tilt <= limits['tilt_max_deg']: raise ValueError(f"Tilt must be {limits['tilt_min_deg']} to {limits['tilt_max_deg']} degrees")
    return pan,tilt

def local_sector(pan):
    return 'LEFT' if pan<0 else 'RIGHT' if pan>0 else 'CENTER'
