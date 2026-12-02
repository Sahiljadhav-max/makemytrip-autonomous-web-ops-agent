"""In-process human assistance coordinator. Local demo only; restart loses pending sessions."""
from threading import Event, Lock

_lock = Lock()
_sessions = {}

def register(run_id):
    event = Event()
    with _lock:
        _sessions[run_id] = event
    return event

def resume(run_id):
    with _lock:
        event = _sessions.get(run_id)
    if event is None:
        return False
    event.set()
    return True

def unregister(run_id):
    with _lock:
        _sessions.pop(run_id, None)

def is_waiting(run_id):
    with _lock:
        event = _sessions.get(run_id)
    return event is not None and not event.is_set()
