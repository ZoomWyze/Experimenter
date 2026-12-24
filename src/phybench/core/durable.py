"""Crash-safe artifact replacement; serialize first, publish only complete bytes."""
import os
from pathlib import Path
import tempfile
import time

def _publish(source, target):
    # Windows readers/virus scanners can briefly deny an otherwise valid
    # replacement. Retry the same complete temporary file, never the experiment.
    for attempt in range(6):
        try:
            os.replace(source,target)
            return
        except PermissionError as exc:
            if os.name!='nt' or getattr(exc,'winerror',None) not in (5,32,33) or attempt==5:
                raise
            time.sleep(.01*2**attempt)

def atomic_bytes(path, payload):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.'+path.name+'-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(payload);stream.flush();os.fsync(stream.fileno())
        _publish(name,path)
        if os.name=='posix':
            directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(directory)
            finally:os.close(directory)
    finally:
        if os.path.exists(name):os.unlink(name)
