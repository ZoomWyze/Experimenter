"""Isolated two-terminal auxiliary patch panels. No access to private readings."""
from __future__ import annotations

import math
from .shared_scene import get_shared_scene

TOOLS = ("lab_wire_connect", "lab_wire_disconnect", "lab_wire_drive", "lab_wire_status")
WIRE_STATIONS = {
    "lab1_electrical": frozenset({"dc_supply", "knife_switch", "rheostat_box", "std_resistors",
                                   "analog_voltmeter", "analog_ammeter", "millivoltmeter",
                                   "oscilloscope", "fra_eis", "electronic_load", "electromagnet"}),
    "lab2_optics": frozenset({"light_source", "photoelectric", "spectrophotometer"}),
    "lab3_thermal": frozenset({"water_bath", "calorimeter", "heater_ctrl", "thermometer"}),
    "lab4_chemistry": frozenset({"balance", "ph_station", "conductivity", "spec_plate",
                                  "hplc_gc_nmr", "furnace_xrd", "gel_bay"}),
    "lab5_fluid": frozenset({"gas_chamber", "flow_manifold"}),
    "lab6_mechanics": frozenset({"air_track", "shaker_coupled", "rheometer"}),
}
GUIDE = ("Only powered or electrically instrumented stations have sockets. Use the listed station IDs "
         "with .+ and .- in lab_wire_connect(a,b), up to three leads per socket. "
         "Call lab_wire_disconnect(a,b) to remove a lead. Isolated signal panels have a "
         "1000 ohm termination, except the DC bench switch, load, meters and standard. "
         "Call lab_wire_drive(station,volts) for a protected floating 0-5 V test source across "
         "that panel. Set 0 V to release before repatching. lab_wire_status() reads the network. "
         "This tests wiring independently of specimen measurements.")


def sockets(lab):
    allowed = WIRE_STATIONS[lab]
    return {s.instrument_id + "." + sign:
            (s.x_m + s.width_m * .29 + direction * .010,
             s.y_m - s.depth_m/2 - .018, .051)
            for s in get_shared_scene(lab).stations if s.instrument_id in allowed
            for sign, direction in (("+", -1), ("-", 1))}


def route(a, b):
    # Keep leads in a shallow, visible route just above the bench surface.
    x, y, z = a
    u, v, w = b
    channel_y = min(y, v) - .004
    channel_z = .047
    return [a, (x, y-.006, channel_z),
            (x+(u-x)*.33, channel_y, channel_z),
            (x+(u-x)*.67, channel_y, channel_z),
            (u, v-.006, channel_z), b]


def solve(lab, board, dc):
    import numpy as np

    pins = sockets(lab)
    names = sorted({p[:-2] for p in pins})
    edges = []
    for a, b in board["leads"]:
        points = route(pins[a], pins[b])
        length = sum(map(math.dist, points, points[1:]))
        edges.append((a, b, .02 + .035*length))
    loads = {}
    if dc is not None:
        loads = dict(knife_switch=.04 if dc.energized else None,
                     rheostat_box=dc.load_ohm, std_resistors=100.,
                     analog_voltmeter=1.e7, analog_ammeter=.1)
    for name in names:
        ohm = loads.get(name, 1000.)
        if ohm is not None:
            edges.append((name+".+", name+".-", ohm))
    volts = board["volts"]
    potential = dict.fromkeys(pins, 0.)
    current = 0.
    if volts:
        plus, minus = [board["station"]+suffix for suffix in (".+", ".-")]
        # Exclude floating components, then solve Kirchhoff equations with fixed rails.
        net = {plus, minus}
        while True:
            adjacent = {p for a, b, _ in edges if a in net or b in net for p in (a, b)}
            if adjacent <= net:
                break
            net |= adjacent
        unknown = sorted(net - {plus, minus})
        order = {p: i for i, p in enumerate(unknown)}
        matrix = np.zeros((len(order), len(order)))
        rhs = np.zeros(len(order))
        potential[plus] = volts
        for a, b, resistance in edges:
            for p, q in ((a, b), (b, a)):
                if p in order:
                    i = order[p]
                    matrix[i, i] += 1/resistance
                    if q in order:
                        matrix[i, order[q]] -= 1/resistance
                    else:
                        rhs[i] += potential[q]/resistance
        if unknown:
            potential.update(zip(unknown, map(float, np.linalg.solve(matrix, rhs))))
        current = sum((volts-potential[b if a == plus else a])/r
                      for a, b, r in edges if plus in (a, b))
        if not math.isfinite(current) or current > .5:
            raise ValueError("test source overload")
    return dict(success=True, **board, source_a=round(current, 7),
                panel_v={n: round(potential[n+".+"]-potential[n+".-"], 6) for n in names})


def operate(lab, state, dc, action, params):
    board = state.setdefault("patch_panel", dict(leads=[], station=None, volts=0.))
    pins = sockets(lab)
    if action == "lab_wire_status" and not params:
        return solve(lab, board, dc)
    if action == "lab_wire_drive" and set(params) == {"station", "volts"}:
        station, volts = params["station"], params["volts"]
        if (type(station) is not str or station+".+" not in pins or
                type(volts) not in (float, int) or not 0 <= volts <= 5 or
                (board["volts"] and station != board["station"])):
            raise ValueError("invalid test supply")
        board.update(station=station if volts else None, volts=float(volts))
    elif action in TOOLS[:2] and set(params) == {"a", "b"}:
        if board["volts"] or (dc and dc.energized):
            raise ValueError("disconnect power first")
        pair = sorted([params["a"], params["b"]])
        if any(p not in pins for p in pair) or pair[0] == pair[1]:
            raise ValueError("invalid sockets")
        if action == "lab_wire_disconnect":
            board["leads"].remove(pair)
        else:
            if pair in board["leads"] or any(sum(p in edge for edge in board["leads"]) >= 3 for p in pair):
                raise ValueError("socket busy")
            board["leads"].append(pair)
    else:
        raise ValueError("invalid wiring command")
    return solve(lab, board, dc)
