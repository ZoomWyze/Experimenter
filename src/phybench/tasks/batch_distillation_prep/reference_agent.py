"""Public-operation reference. CPU visual oracle is not pixel acceptance evidence."""


def solve(lab, read_display=None):
    records = {}
    def call(name, **arguments):
        result = getattr(lab, name)(**arguments)
        if not result["success"]:
            raise RuntimeError(name + ": " + result["message"])
        obs = result["observation"]
        for row in obs.get("readings", []):
            if "value" not in row:
                # The conformance runner uses recorded display values, never truth.
                # Production visual verification must supply a PNG reader instead.
                reader = read_display or lab.reference_readings
                row = next(r for r in reader() if r["reading_id"] == row["reading_id"])
            records[row["reading_id"]] = row
        return obs
    def measure(source, fraction_id=None):
        sid = call("take_sample", source=source, fraction_id=fraction_id)["sample_id"]
        obs = call("measure_refractive_index", sample_id=sid)
        return records[obs["reading_id"]]["value"]
    setup = call("help")
    values = [measure(s) for s in ("standard_000", "standard_050", "standard_100")]
    offset, slope = values[0], values[2] - values[0]
    measure("still")
    call("set_cooling", enabled=True)
    call("set_power", power_w=250.)
    call("wait", seconds=60.)
    obs = call("measure_temperature")
    obs = call("measure_temperature")
    call("set_power", power_w=80.)
    cuts = []
    for fid in range(7):
        call("set_receiver", receiver_id=fid)
        obs = call("wait", seconds=100.)
        volume = next(records[r["reading_id"]]["value"] for r in obs["readings"] if r["instrument"] == "receiver_ml")
        readings = [measure("fraction", fid), measure("fraction", fid)]
        if abs(readings[0] - readings[1]) > .001:
            readings.append(measure("fraction", fid))
        ri = sorted(readings)[len(readings) // 2] if len(readings) == 3 else sum(readings) / 2
        cuts.append({"id": fid, "volume": round(volume - .2 * len(readings), 1), "x": (ri - offset) / slope})
    call("set_power", power_w=0.)
    target = setup["target_component_a_fraction"]
    volumes = [c["volume"] for c in cuts]
    excess = sum(v * (c["x"] - target) for v, c in zip(volumes, cuts))
    # Maximize retained amount under one composition constraint by discarding
    # the most off-target material on the excess side first.
    for i in sorted(range(len(cuts)), key=lambda i: cuts[i]["x"], reverse=excess > 0):
        delta = cuts[i]["x"] - target
        if excess * delta <= 0:
            continue
        remove = min(volumes[i], abs(excess / delta))
        volumes[i] -= remove
        excess -= remove * delta
    if sum(volumes) < setup["minimum_product_volume_ml"] + .4:
        raise RuntimeError("measured fractions cannot meet product amount")
    for cut, volume in zip(cuts, volumes):
        volume = round(volume, 1)
        if volume >= .1:
            call("transfer_fraction", fraction_id=cut["id"], volume_ml=volume)
    call("mix_product")
    product = [(measure("product") - offset) / slope for _ in range(2)]
    call("submit", product_x=sum(product) / 2,
         measurements=[{k: r[k] for k in ("reading_id", "instrument", "value", "unit")} for r in records.values()],
         reasoning="Calibrated independent cut assays determine the actual physical blend; fresh product samples diagnose its final composition.")
