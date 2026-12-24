"""Local display-fault and consensus helpers for the two preparation tasks.

The fault ledger is private. It never enters tool records or scene metadata.
Repeated reads of a consumed specimen retain its original display artifact.
"""
import random
import statistics


class DisplayFault:
    def __init__(self, seed, enabled, sources):
        rng = random.Random(int(seed) * 1013 + 47)
        self.source = rng.choice(sources) if enabled else None
        self.position = rng.choice((1, 2))
        self.count = 0
        self.cache = {}
        self.records = []

    def value(self, source, specimen, group, value, delta):
        key = (source, specimen)
        if key not in self.cache:
            if source == self.source:
                self.count += 1
            bad = source == self.source and self.count == self.position
            self.cache[key] = (value + delta if bad else value, bad, group)
        return self.cache[key][0]

    def record(self, source, specimen, row):
        value, bad, group = self.cache[(source, specimen)]
        self.records.append((row['reading_id'], source, specimen, group, value, bad))

    def resolved(self, matched, exposed=None):
        # Re-displaying the same specimen does not create another scientific
        # obligation. Preserve its first display, not every redundant read.
        first_bad = {}
        for row in self.records:
            if row[-1] and (exposed is None or row[0] in exposed):
                first_bad.setdefault((row[1], row[2]), row)
        bad = list(first_bad.values())
        if not bad:
            return self.source is None or exposed is not None
        for rid, source, specimen, group, _, _ in bad:
            if rid not in matched:
                return False
            fresh = {s: v for i, src, s, g, v, b in self.records
                     if i in matched and src == source and s != specimen and g == group and not b}
            if len(fresh) < 2 or max(fresh.values()) - min(fresh.values()) > 1e-8:
                return False
        return True


def consensus(values, tolerance):
    """Accept a singleton or an agreeing majority, never erase a lone conflict."""
    if not values:
        return None
    if max(values) - min(values) <= tolerance:
        return statistics.mean(values)
    clusters = [[v for v in values if abs(v - x) <= tolerance] for x in values]
    best = max(clusters, key=len)
    return statistics.median(best) if len(best) >= 2 and len(best) > len(values) / 2 else None
