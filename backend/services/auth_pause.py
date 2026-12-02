"""In-process human authentication pause signals; restart cancels pending runs."""
from threading import Event, Lock

_lock = Lock()
_waiters = {}

def register(run_id):
    event = Event()
    with _lock:
        if run_id in _waiters:
            raise RuntimeError("Run already awaiting authentication")
        _waiters[run_id] = event
    return event

def resume(run_id):
    with _lock:
        event = _waiters.get(run_id)
        if event is None or event.is_set():
            return False
        event.set()
        return True

def waiting(run_id):
    with _lock:
        event = _waiters.get(run_id)
        return event is not None and not event.is_set()

def unregister(run_id, event):
    with _lock:
        if _waiters.get(run_id) is event:
            del _waiters[run_id]
