"""Host supervision protocol v1 over JSON lines, simulation only (PROTOCOL.md).

Request: at most 512 bytes excluding the newline, ASCII, one JSON object with
v=1, a non-negative integer id, op, and boot_id for session-bound ops. Rejects
malformed input, duplicate keys, wrong types, unknown fields, oversize input
and unsupported ops. The same id with the same payload returns the cached
response without repeating anything; the same id with a different payload, or
an id older than the newest seen and not cached, is REPLAY. The cache is
bounded.
"""

import json
from collections import OrderedDict

MAX_REQUEST = 512

_OP_FIELDS = {
    "hello": {},
    "status": {},
    "heartbeat": {"boot_id": str},
    "configure": {"boot_id": str, "center_hz": int, "span_hz": int,
                  "points_arg": int, "reference_ohm": (int, float)},
    "measure": {"boot_id": str},
    "cancel": {"boot_id": str},
    "acknowledge": {"boot_id": str},
    "export": {"boot_id": str},
}


class FrameError(Exception):
    def __init__(self, reason, detail, req_id=None):
        super().__init__(detail)
        self.reason = reason
        self.detail = detail
        self.req_id = req_id


def _no_dupes(pairs):
    seen = {}
    for k, v in pairs:
        if k in seen:
            raise FrameError("BAD_FRAME", f"duplicate key {k!r}")
        seen[k] = v
    return seen


def _reject_constant(name):
    raise FrameError("BAD_FRAME", f"non-finite number {name}")


def parse_request(raw):
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    if raw.endswith(b"\n"):
        raw = raw[:-1]
    if len(raw) > MAX_REQUEST:
        raise FrameError("BAD_FRAME", f"request of {len(raw)} bytes exceeds {MAX_REQUEST}")
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise FrameError("BAD_FRAME", "request is not ASCII")
    try:
        obj = json.loads(text, object_pairs_hook=_no_dupes, parse_constant=_reject_constant)
    except FrameError:
        raise
    except ValueError as e:
        raise FrameError("BAD_FRAME", f"malformed JSON: {e.msg}")
    if not isinstance(obj, dict):
        raise FrameError("BAD_FRAME", "request is not an object")
    req_id = obj.get("id")
    if isinstance(req_id, bool) or not isinstance(req_id, int) or req_id < 0:
        raise FrameError("BAD_FRAME", "id must be a non-negative integer")
    if obj.get("v") != 1 or isinstance(obj.get("v"), bool):
        raise FrameError("BAD_FRAME", "v must be 1", req_id)
    op = obj.get("op")
    if not isinstance(op, str) or op not in _OP_FIELDS:
        raise FrameError("BAD_FRAME", f"unsupported op {op!r}", req_id)
    spec = _OP_FIELDS[op]
    extra = set(obj) - {"v", "id", "op"} - set(spec)
    if extra:
        raise FrameError("BAD_FRAME", f"unknown fields {sorted(extra)}", req_id)
    for name, typ in spec.items():
        if name not in obj:
            raise FrameError("BAD_FRAME", f"missing field {name!r}", req_id)
        val = obj[name]
        if isinstance(val, bool) or not isinstance(val, typ):
            raise FrameError("BAD_FRAME", f"field {name!r} has the wrong type", req_id)
    return obj


class JsonLineServer:
    def __init__(self, supervisor, cache_size=64):
        self.sup = supervisor
        self.cache_size = cache_size
        self._cache = OrderedDict()   # id -> (canonical payload, response)
        self._max_id = -1

    def _respond(self, req_id, ok, reason, **data):
        r = {"v": 1, "id": req_id, "ok": ok, "state": self.sup.state, "reason": reason,
             "boot_id": self.sup.boot_id, "simulation": True}
        if data:
            r["data"] = data
        return r

    def handle(self, raw):
        try:
            req = parse_request(raw)
        except FrameError as e:
            return self._respond(e.req_id, False, e.reason, detail=e.detail)
        req_id = req["id"]
        canon = json.dumps(req, sort_keys=True)
        if req_id in self._cache:
            payload, resp = self._cache[req_id]
            if payload == canon:
                return resp
            return self._respond(req_id, False, "REPLAY", detail="id reused with a different payload")
        if req_id <= self._max_id:
            return self._respond(req_id, False, "REPLAY", detail="id older than the newest seen")
        resp = self._dispatch(req)
        self._max_id = req_id
        self._cache[req_id] = (canon, resp)
        while len(self._cache) > self.cache_size:
            self._cache.popitem(last=False)
        return resp

    def _dispatch(self, req):
        op = req["op"]
        sup = self.sup
        if "boot_id" in req and req["boot_id"] != sup.boot_id:
            return self._respond(req["id"], False, "SESSION_LOST", detail="boot_id does not match")
        if op == "hello":
            r = sup.hello()
        elif op == "status":
            r = sup.status()
        elif op == "heartbeat":
            r = sup.heartbeat()
        elif op == "configure":
            r = sup.configure(req["center_hz"], req["span_hz"], req["points_arg"],
                              req["reference_ohm"])
            if r["ok"]:
                sup.run_until_idle()
                r = sup.status()
                r["ok"] = sup.state == "READY"
                r["reason"] = "OK" if r["ok"] else (sup.fault_reason or sup.ready_denied
                                                    or "BAD_STATE")
        elif op == "measure":
            r = sup.measure()
            if r["ok"]:
                sup.run_until_idle()
                r = sup.status()
                r["ok"] = sup.state == "COMPLETE"
                r["reason"] = "OK" if r["ok"] else (sup.fault_reason or "BAD_STATE")
                r["data"]["notice"] = (
                    "RF state UNKNOWN after frx (simulated sweep).")
        elif op == "cancel":
            r = sup.cancel()
        elif op == "acknowledge":
            r = sup.acknowledge()
        else:
            r = sup.export()
        return self._respond(req["id"], r["ok"], r["reason"], **r["data"])
