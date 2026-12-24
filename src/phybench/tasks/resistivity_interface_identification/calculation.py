"""Pure forward calculations of supplied candidates; no lab instance access."""
from phybench.robot_free.measured_lab import number
from .physics import ResistivityModel, resistance

def array_values(center_m, spacing_m):
    c = number(center_m, -6, 6, 'center_m')
    a = number(spacing_m, 2, 12, 'spacing_m')
    if c != round(c) or a not in (2, 4, 6, 8, 10, 12) or abs(c) + 1.5 * a > 18 or ((c - a / 2) % 2 != 0):
        raise ValueError('select integer center and even spacing with all four electrodes on the installed two-metre grid from -18 to 18 m')
    return (c, a)

def candidate_response(rho_upper, rho_lower, depth_m, dip_deg, arrays):
    upper = number(rho_upper, 1, 500, 'rho_upper')
    lower = number(rho_lower, 0.05, 500, 'rho_lower')
    depth = number(depth_m, 2, 7, 'depth_m')
    dip = number(dip_deg, -18, 18, 'dip_deg')
    if not isinstance(arrays, list) or not 1 <= len(arrays) <= 20:
        raise ValueError('arrays must contain 1 to 20 candidate geometries')
    geometries = []
    for row in arrays:
        if not isinstance(row, dict) or set(row) != {'center_m', 'spacing_m'}:
            raise ValueError('each array requires center_m and spacing_m only')
        geometries.append(array_values(row['center_m'], row['spacing_m']))
    return {'synthetic_responses': [dict(center_m=c, spacing_m=a, transfer_ohm=resistance(c, a, upper, lower, depth, dip)) for c, a in geometries], 'source': 'user-specified candidate parameters; not instrument measurements'}
