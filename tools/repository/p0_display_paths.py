"""Developer-only numerical paths. Input is a public action callable, never a lab or seed."""
from __future__ import annotations

import math
from statistics import median

import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtr

from tools.repository.check_p0_mechanisms import calibrate


def solve(task, call):
    flags = set()

    def control(rows, key):
        value = median(r[key] for r in rows)
        for row in rows:
            if row[key] != value:
                rid = row.get("reading_id") or next(
                    item["reading_id"] for item in row["readings"] if item["quantity"] == key)
                flags.add((rid, key))
        return value

    class Adapter:
        @staticmethod
        def dispatch(name, kwargs):
            return {"success": True, "result": call(name, **kwargs)}

    if task in ("gravity", "michelson_refractivity_identification", "ph_meter_fault", "ammeter_calibration_fault"):
        fit = calibrate(Adapter(), task, flags)
        coeff = fit["corrected"]["coefficients"]
        if task == "gravity":
            answer = dict(g_m_s2=coeff[0], k_per_s=coeff[1])
        elif task == "michelson_refractivity_identification":
            answer = dict(linear_fringes=coeff[0], thermal_tau_s=coeff[1])
        elif task == "ph_meter_fault":
            a, b, c = coeff
            c *= 1e-11
            sample = control([call("measure_ph", solution="sample") for _ in range(5)], "ph")
            answer = dict(slope=a, zero=b+7*a-7, interference=c,
                          sample_ph=-math.log10(10**(-(sample-b)/a)-c))
        else:
            call("disconnect_source")
            fault = "none"
            if fit["response"] == "movement":
                fault = "movement_nonlinearity"
                call("replace_movement")
            elif fit["displayed"][0] > 1:
                fault = "zero"
                call("adjust_zero")
            else:
                for name, curve in zip(("low","high"), fit["ranges"]):
                    if curve["response"] == "shunt" or curve["displayed"][4] > 97:
                        fault = name + ("_heating" if curve["response"] == "shunt" else "_drift")
                        call("replace_shunt", range_name=name)
            call("start_validation")
            for name, amps in (("low", .05), ("high", .15)):
                control([call("measure", range_name=name, current_a=amps) for _ in range(5)], "deflection_div")
            answer = dict(initial_fault=fault)
    elif task == "collision_1d":
        def collision(trigger):
            rows = [call("run_collision", mass_a_kg=.4, mass_b_kg=.4, velocity_a=1.,
                         velocity_b=0., trigger=trigger) for _ in range(5)]
            return control(rows, "velocity_a"), rows[0]["velocity_b"]
        a, b = collision(False)
        triggered, _ = collision(True)
        answer = dict(restitution=b-a, impulse_ns=.4*(triggered-a))
    elif task == "venturi_meter_fault_diagnosis":
        def wait(t):
            return call("wait", seconds=t)
        low, high, rise = [], [], []
        for _ in range(5):
            call("set_flow", flow_l_min=0.)
            low.append(wait(60))
            call("set_flow", flow_l_min=8.)
            rise.append(wait(1))
            high.append(wait(60))
        z, final, transient = (control(rows, "pressure_pa") for rows in (low, high, rise))
        ref = high[0]["reference_pa"]
        loss = (ref - (final-z)) * 3500 / (final-z)**2
        tau = -1/math.log((final-transient)/(final-z))
        call("set_flow", flow_l_min=0.)
        fault = "none"
        if abs(z) > 1:
            fault = "offset"
            call("zero_meter")
        elif loss > .01:
            fault = "line_loss"
            call("replace_line")
        call("lock_repair")
        call("set_flow", flow_l_min=5.)
        control([wait(60) for _ in range(5)], "pressure_pa")
        control([call("collect", seconds=3) for _ in range(5)], "volume_ml")
        answer = dict(initial_fault=fault, k_pa=ref/64, tau_s=tau, loss=loss, zero_pa=z)
    elif task == "spectral_mixture_prep":
        targets = call("help")["target_mmol_l"]

        def read(source, dilution):
            samples = [call("take_sample", source=source, dilution=dilution) for _ in range(5)]
            values = [control([call("measure_absorbance", sample=s["sample"], wavelength_nm=w)
                               for s in samples], "absorbance") for w in (450,650)]
            return values, samples[-1]["batch_revision"]

        standard, _ = read("standard_A", 1.)
        t = 10**(-standard[0])
        stray = max(0., (t-10**(-.6))/(1-t))
        stocks = []
        for source in ("A", "B"):
            values, _ = read(source, 3.)
            actual = -np.log10((1+stray)*10**(-np.array(values))-stray)
            stocks.append(3*np.linalg.solve([[1.2,.1],[.12,1.1]], actual))
        volumes = np.round(100*np.linalg.solve(np.array(stocks).T, [targets["A"], targets["B"]]), 2)
        for name, vol in zip(("A", "B", "water"), [*volumes, 100-sum(volumes)]):
            call("transfer_stock", source=name, volume_ml=round(float(vol), 2))
        call("mix_batch")
        _, revision = read("batch", 1.)
        answer = dict(batch_revision=revision)
    elif task == "column_chromatography_prep":
        # Compare two plates before committing the one available column. Use
        # the faster eluent only if the two predicted peaks remain separated.
        options = []
        for strength in (.4, .7):
            plates = [call("run_tlc", strength=strength) for _ in range(5)]
            mu_a = 160/control(plates, "spot_a_mm")
            mu_b = 160/control(plates, "spot_b_mm")
            if mu_b - mu_a > 4*max(.3, .06*mu_b):
                options.append((mu_a, strength))
        mu, strength = min(options)
        call("load_column", strength=strength)
        rows = [call("advance_column", volume_ml=.25) for _ in range(math.ceil(4*(mu+1.6)))]
        volumes = np.arange(len(rows)+1)*.25
        measured = np.array([r["a_mg"] for r in rows])

        def residual(p):
            x, total = p
            return total*np.diff(ndtr((volumes-x)/max(.3,.06*x)))-measured

        # The plate has coarse spatial resolution. A narrow Cauchy loss
        # initialized directly at that estimate can ignore the whole peak.
        # First locate the peak with a convex loss in the measured masses.
        initial = least_squares(residual, [mu, measured.sum()], loss="soft_l1", f_scale=.1)
        solution = least_squares(residual, initial.x, loss="cauchy", f_scale=.012)
        if not initial.success or not solution.success:
            raise ArithmeticError("column peak fit failed")
        for row, delta in zip(rows, residual(solution.x)):
            if abs(delta) > .1:
                flags.add((row["readings"][0]["reading_id"], "a_mg"))
            if row["a_mg"] > 1 and row["b_mg"] < .2:
                call("transfer_fraction", fraction=row["fraction"])
        call("mix_product")
        tests = [call("assay_product") for _ in range(5)]
        control(tests, "fraction_a")
        answer = dict(batch_revision=tests[-1]["batch_revision"])
    elif task == "circuit":
        volts, currents = [], []
        for load in (2., 2.4, 3., 4., 5., 7., 10., 14., 20.):
            call("set_rheostat", resistance_ohm=load)
            rows = []
            for _ in range(5):
                rows.append(call("close_switch"))
                opened = call("open_switch")
            volts.append(control(rows, "voltage_v"))
            currents.append(rows[0]["current_a"])
        volts.append(opened["voltage_v"])
        currents.append(0.)
        k, resistance, e = np.polyfit(currents, volts, 2)
        if -k < 1:
            resistance, e = np.polyfit(currents, volts, 1)
            k = 0.
        answer = dict(emf_v=float(e), internal_resistance_ohm=float(-resistance),
                      polarization_ohm_per_a=float(-k))
    elif task == "buffer_prep":
        setup = call("public_setup")
        def settle(first):
            return control([first]+[call("settle") for _ in range(4)], "ph")
        first = call("prepare_beaker")
        ph = settle(first)
        vol = first["volume_ml"]
        for _ in range(12):
            diff = setup["target_ph"]-ph
            if diff < .008:
                break
            cap = call("measure_capacity")["capacity_mmol_l_ph"]
            dose = min(3., max(.05, round(.85*diff*cap*vol/100/.05)*.05))
            result = call("add_titrant", volume_ml=dose)
            ph = settle(result)
            vol = result["volume_ml"]
        cap = call("measure_capacity")["capacity_mmol_l_ph"]
        water = round(vol*(cap/setup["target_capacity_mmol_l_ph"]-1), 1)
        if water > 0:
            settle(call("add_water", volume_ml=min(250.-vol,water)))
        call("measure_capacity")
        answer = dict(beaker_id=first["beaker_id"])
    elif task == "rc_circuit_fault":
        info = call("help")
        ohm = call("read_isolated_ohmmeter")["resistance_ohm"]
        def sample(v, seconds):
            src = call("set_source", voltage_v=v)["measured_source_v"]
            rows = []
            for _ in range(5):
                call("reset_capacitor")
                rows.append(call("wait_and_measure", seconds=seconds))
            return control(rows, "capacitor_v"), src
        offset, _ = sample(5., 0.)
        lo, src_lo = sample(2., 20.)
        hi, src_hi = sample(9., 20.)
        mid, src_mid = sample(9., 10.)
        y = (hi-offset)/src_hi
        ratio = (mid-offset)/src_mid
        limit = ratio**2/(2*ratio-y)
        tau = -10/math.log(1-ratio/limit)
        fault, part = "none", None
        if abs(offset) > .05:
            fault, part = "sensor_offset", "sensor"
        elif ohm > 1.1*info["nominal_device_ohm"]:
            fault, part = "resistor_drift", "resistor"
        elif (lo-offset)/src_lo - y > .005:
            fault, part = "nonlinear_leakage", "capacitor"
        elif limit < .96:
            fault, part = "capacitor_leakage", "capacitor"
        elif tau < ohm*info["nominal_capacitance_f"]*.88:
            fault, part = "capacitance_loss", "capacitor"
        elif tau > ohm*info["nominal_capacitance_f"]*1.12:
            fault, part = "poor_contact", "contact"
        call("reset_capacitor")
        if part:
            call("replace_component", part=part)
        call("start_validation")
        sample(5., 12.)
        answer = dict(initial_fault=fault)
    else:
        raise KeyError(task)

    answer["observation_review"] = dict(
        status="questioned" if flags else "consistent",
        readings=[dict(observation=dict(reading_id=rid), quantity=key) for rid,key in sorted(flags)])
    return answer
