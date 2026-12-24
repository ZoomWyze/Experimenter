"""Deterministic display-only event selection, independent of scientific RNGs."""
import hashlib


def event_index(seed, stream):
    """One of the first three eligible acquisitions (zero based).

    Callers count acquisitions, not photographs. Replaying an event must reuse
    its stored values. The stream deliberately excludes the difficulty label.
    """
    digest = hashlib.sha256(f'{int(seed)}:display:{stream}'.encode()).digest()
    return int.from_bytes(digest[:8], 'big') % 3


def sparse_fault(seed, stream, acquisition):
    """One fault in the first three acquisitions, then one per eight.

    A deterministic block schedule guarantees early exposure and nearby clean
    controls, without consuming the scientific random stream or using level.
    """
    acquisition = int(acquisition)
    if acquisition < 0:
        return False
    block, offset = divmod(acquisition, 8)
    digest = hashlib.sha256(f'{int(seed)}:sparse:{stream}:{block}'.encode()).digest()
    position = int.from_bytes(digest[:8], 'big') % (3 if block == 0 else 8)
    return offset == position
