"""Selected-condition support; alternative solvent/temperature plans are legal."""
from phybench.tasks.preparation_evidence import consensus


def support(lab, batch, rows):
    if not batch:
        return False, {}
    cutoff = batch['load_sequence']
    early = [r for r in rows if r['event_sequence'] < cutoff]
    temperatures = set()
    for s in lab.residues:
        masses = [r['value'] for r in early if r['instrument'] == 'residue_mass_g' and r.get('residue_id') == s['id']]
        temp = [r['value'] for r in early if r['instrument'] == 'temperature_c'
                and r.get('probe_id') == s['probe_id'] and r['event_sequence'] < s['sample_sequence']]
        if (s['solvent'] == batch['solvent'] and masses and temp
                and abs(temp[-1]-s['temperature']) <= .051):
            temperatures.add(s['temperature'])
    hot = batch.get('hot_temperature', -1)
    cold = batch['temperature']
    scouting = bool(temperatures and max(temperatures)-min(temperatures) >= 15
                    and min(temperatures) <= cold <= hot <= max(temperatures))
    pilots = []
    for p in lab.batches:
        if p['id'] == batch['id'] or p['feed_mass'] > .2 or p['solvent'] != batch['solvent']:
            continue
        if abs(p.get('hot_temperature', -100)-hot) > .1 or abs(p['temperature']-cold) > .1:
            continue
        if abs(p['volume']/p['feed_mass']-batch['volume']/batch['feed_mass']) > .02:
            continue
        purity_rows = {r['sample_id']: r['value'] for r in early
                       if r['instrument'] == 'purity_fraction' and r.get('batch_id') == p['id']}
        purity = consensus(list(purity_rows.values()), .00011)
        masses = [r['value'] for r in early if r['instrument'] == 'product_mass_g' and r.get('batch_id') == p['id']]
        # Use the observed dry mass and purity, including assay removal on scale-up.
        # The public feed-composition interval gives a feasible recovery interval.
        feasible = bool(masses and purity is not None and
                        max(masses)*batch['feed_mass']/p['feed_mass']-.01 >= 1. and
                        max(masses)*purity*batch['feed_mass']/p['feed_mass']-.01 >= .6*2*.85)
        if purity is not None and feasible:
            pilots.append((p.get('wash_volume', 0)/p['feed_mass'], purity, p['id']))
    wash = batch.get('wash_volume', 0)/batch['feed_mass']
    direct = any(abs(w-wash) <= .02 and purity >= .985 for w, purity, _ in pilots)
    bracket = (len(pilots) >= 2 and min(w for w, _, _ in pilots) <= wash <= max(w for w, _, _ in pilots)
               and any(purity >= .985 for _, purity, _ in pilots))
    return scouting and (direct or bracket), {'solubility_temperatures_c': sorted(temperatures),
                                             'supporting_pilots': pilots, 'scaled_pilot': direct,
                                             'bracketed_pilots': bracket}
