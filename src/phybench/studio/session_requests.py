"""Durable create-request identities; an uncertain POST cannot create two labs."""
import hashlib
import json
import re
from pathlib import Path
from phybench.core.execution import atomic_json

class CreationGone(RuntimeError):
    """A reserved creation was lost; never recreate under the same attempt key."""

def create_once(root, request_id, arguments, sessions, create):
    # Caller holds the manager lock, including while reserving and creating.
    if not isinstance(request_id,str) or not re.fullmatch(r'[a-f0-9]{32}',request_id):
        raise ValueError('request_id must be 32 lowercase hexadecimal characters')
    digest=hashlib.sha256(json.dumps(arguments,sort_keys=True,allow_nan=False).encode()).hexdigest()
    path=Path(root)/'.session-requests'/(request_id+'.json')
    if path.exists():
        record=json.loads(path.read_text(encoding='utf8'))
        if record['arguments_sha256']!=digest:
            raise ValueError('request_id was already bound to different session arguments')
        session=sessions.get(record.get('session_id'))
        if session is None:
            raise CreationGone('Reserved session is unavailable; preserve this failed attempt')
        return session
    record=dict(arguments_sha256=digest,state='reserved')
    atomic_json(path,record)
    session=create()
    atomic_json(path,dict(record,state='created',session_id=session.session_id))
    return session
