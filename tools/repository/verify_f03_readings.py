"""Offline, private F03 review of the two archived seed-7 measurement batches."""
import argparse
from collections import Counter
from decimal import Decimal
import json
import math
from pathlib import Path

from tools.repository import f03_capture as capture
from tools.repository.f03_capture import require

# Operation, camera and transcription key -> instrument in the archived display.
FIELDS = {
    "ammeter_calibration_fault": [
        ("set_source", "deflection_meter", {"deflection_div": "deflection_div"}),
        ("set_source", "reference_meter", {"reference_v": "reference_v"})],
    "battery_polarization_diagnosis": [("measure_ocv", "meter", {"ocv_v": "ocv_v"})],
    "circuit": [("close_switch", "voltmeter", {"voltage_v": "voltage_v"}),
                ("close_switch", "ammeter", {"current_a": "current_a"})],
    "electrochemical_impedance_identification": [
        ("acquire", "impedance_meter", {"f": "frequency_hz", "r": "z_real", "i": "z_imag"})],
    "hall_transport_identification": [
        ("acquire", "instruments", {"B": "field_t", "I": "current_ma", "Vx": "longitudinal_mv",
                                    "Vy": "transverse_mv"})],
    "resistivity_interface_identification": [
        ("acquire", "instruments", {"c": "center_m", "a": "spacing_m", "i": "current_ma", "v": "voltage_mv"})],
    "opamp_distortion_diagnosis": [
        ("acquire_scope", "scope", {"frequency": "frequency_hz", "in": "input_peak_v",
                                    "fund": "output_fundamental_v", "max": "output_max_v",
                                    "min": "output_min_v", "slope": "slope_v_per_us", "phase": "phase_deg"})],
    "rc_circuit_fault": [("select_resistor", "resistance_meter", {"R": "resistance_ohm"}),
                         ("start_cycle", "voltmeter", {"C0": "capacitor_v"}),
                         ("wait", "voltmeter", {"C2": "capacitor_v", "supply": "supply_v", "time": "elapsed_s"})],
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def single(items):
    item, = items
    return item


def verify_row(row, case, step, view, field, pixel, host):
    frame = single(f for f in step["frames"] if f["view"] == view)
    expected = dict(task=case["task"], level=case["level"], session=case["session"],
                    display=step["after"], image=frame["sha256"], view=view, field=field,
                    pixel=pixel, host=host)
    for key, value in expected.items():
        require(row[key] == value, f"{case['task']}/{case['level']}/{field}: {key} mismatch")
    for x in (pixel, host, row["pixel"], row["host"]):
        require(type(x) in (float, int) and math.isfinite(x), "invalid reading")
    if case["task"] == "circuit":
        from phybench.tasks.circuit.textures import METERS
        require(abs(Decimal(str(pixel)) - Decimal(str(host))) * 2 <= Decimal(str(METERS[view]["minor"])),
                "outside dial reading interval")
    else:
        require(pixel == host, "digital transcription differs from display")
    require(row["passed"] is True, "archived verdict disagrees")


def readings(case, values, supplement):
    level = capture.LEVELS.index(case["level"])
    if case["task"] == capture.TRACE_TASK:
        count = 37 if supplement else 18
        for symbol, instrument in (("H", "field"), ("B", "flux_density")):
            entries = values[symbol][level]
            require(len(entries) == count, "wrong point count")
            for point, pixel in enumerate(entries):
                operation = "set_display_page" if supplement else "ramp_field"
                step = single(s for s in case["steps"] if s["name"] == operation
                              and s["display"]["display_page"] == point // 18)
                display = step["display"]
                record = single(r for r in display["displayed"] if r["instrument"] == instrument
                                and r["point"] == point)
                event = display["events"][-1]
                require(record["event_id"] == event["event_id"], "wrong sweep")
                yield step, "flux_meter", symbol + str(point), pixel, record["value"]
        return
    for operation, view, fields in FIELDS[case["task"]]:
        step = single(s for s in case["steps"] if s["name"] == operation)
        display = step["display"]
        for key, instrument in fields.items():
            if case["task"] == "circuit" or key == "frequency":
                host = display[instrument]
            else:
                records = display.get("instrument_records", display.get("displayed"))
                host = single(r for r in records if r["instrument"] == instrument)["value"]
            yield step, view, key, values[key][level], host


def audit(main, pages):
    report = {"formal_evaluation": False, "G12_pass": False, "release": capture.RELEASE}
    comparison = read(main / "display_comparison.json")
    require(comparison["formal_evaluation"] is False, "wrong scope")
    records = comparison["records"]
    remaining = {(r["session"], r["field"]): r for r in records}
    require(len(remaining) == len(records), "duplicate comparison")
    blind = read(main / "blind_readings.json")
    trace = read(pages / "image_readings.json")
    sessions = set()
    images = set()
    for label, root, jobs in (("main", main, capture.JOBS), ("pages", pages, capture.trace_plan())):
        result = capture.verify_batch(root, jobs=jobs)
        counts = Counter()
        exact = 0
        for path in sorted(root.rglob("capture.json")):
            case = read(path)
            sid = case["session"]
            require(sid not in sessions, "session reused between batches")
            sessions.add(sid)
            values = trace if label == "pages" else blind[case["task"]]
            for step, view, key, pixel, host in readings(case, values, label == "pages"):
                row = remaining.pop((sid, key))
                verify_row(row, case, step, view, key, pixel, host)
                images.add((sid, row["image"]))
                counts[case["task"]] += 1
                exact += int(pixel == host)
        report[label] = dict(episodes=result["episodes"], frames=result["frames"],
                             readings=sum(counts.values()), exact=exact, by_task=dict(counts))
    require(not remaining, "foreign comparison record")
    report.update(readings=len(records), referenced_frames=len(images), sessions=len(sessions))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("main", type=Path)
    parser.add_argument("pages", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.main, args.pages), indent=2))
