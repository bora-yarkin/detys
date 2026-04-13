# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

import json
import queue
import threading
from typing import Dict, List, Iterable

HEARTBEAT_SECONDS = 20

# Simple in-memory broker keyed by user_id.
_listeners: Dict[int, List[queue.Queue]] = {}
_lock = threading.Lock()


def _as_list(user_ids: Iterable[int]) -> List[int]:
    if isinstance(user_ids, (list, tuple, set)):
        return [int(u) for u in user_ids]
    return [int(user_ids)]


def push_event(user_ids: Iterable[int], payload: dict) -> None:
    """Fan out a JSON-serializable payload to the given users."""
    targets = _as_list(user_ids)
    if not targets:
        return
    with _lock:
        for uid in targets:
            listeners = _listeners.get(uid, [])
            for q in list(listeners):
                try:
                    q.put_nowait(payload)
                except Exception:
                    # Drop listeners that cannot be written to.
                    try:
                        listeners.remove(q)
                    except ValueError:
                        pass
            if not listeners and uid in _listeners:
                _listeners.pop(uid, None)


def stream_events(user_id: int):
    """Yield Server-Sent Events for a single user."""
    q: queue.Queue = queue.Queue()
    with _lock:
        _listeners.setdefault(int(user_id), []).append(q)

    try:
        while True:
            try:
                event = q.get(timeout=HEARTBEAT_SECONDS)
                yield f"data: {json.dumps(event)}\n\n"
            except queue.Empty:
                # Keep the connection alive in reverse proxies.
                yield ": keep-alive\n\n"
    finally:
        with _lock:
            listeners = _listeners.get(int(user_id), [])
            if q in listeners:
                listeners.remove(q)
            if not listeners and int(user_id) in _listeners:
                _listeners.pop(int(user_id), None)
