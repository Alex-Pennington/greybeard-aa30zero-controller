"""Supervisor state machine (SPECIFICATION.md Model; AA-03, AA-04, AA-07-AA-09,
AA-13, AA-14, AA-19).

DISARMED (default) -> configure -> IDENTIFY (silent window + ver, no RF)
-> CONFIGURE -> READY only if the independent safety observation is valid
at that moment (READY is "profile and safe fixture valid"); otherwise it stays
in CONFIGURE, measure refuses with the safety reason, and only an explicit
configure can reach READY later. A safety loss while READY latches FAULT
(AA-08), checked first on every operation and poll. READY -> measure
(explicit, gated) -> MEASURING (fq, sw, frx) -> COMPLETE. cancel during MEASURING -> STOPPING. Any failure
-> FAULT (latched). acknowledge from FAULT/STOPPING/COMPLETE -> DISARMED,
never READY. Nothing starts on its own: no op is issued by the supervisor.

Priority inside poll(): fault/inhibit > stop > session/context > operator
request > measurements. RF state is always reported UNKNOWN: completion is not
proof of RF absence, and the analyzer never grants transmitter permission.
"""

from .export import UNCALIBRATED, metadata, to_csv, record_rows
from .request import RequestError, validate_request
from .safety import evaluate
from .transaction import (IDENTIFY_STEPS, MEASURE_STEPS, COMPLETE as TX_COMPLETE,
                          RF_NOTICE, Transaction)
from .transport import TransportError

DISARMED, IDENTIFY, CONFIGURE, READY, MEASURING, COMPLETE, STOPPING, FAULT = (
    "DISARMED", "IDENTIFY", "CONFIGURE", "READY", "MEASURING", "COMPLETE",
    "STOPPING", "FAULT")
STATES = (DISARMED, IDENTIFY, CONFIGURE, READY, MEASURING, COMPLETE, STOPPING, FAULT)


class Supervisor:
    def __init__(self, *, clock, transport, safety, profile, boot_id, simulated=True,
                 heartbeat_timeout_s=10.0, observation_max_age_s=2.0,
                 calibration=UNCALIBRATED):
        self.clock = clock
        self.transport = transport
        self.safety = safety
        self.profile = profile
        self.boot_id = boot_id
        self.simulated = simulated
        self.heartbeat_timeout_s = heartbeat_timeout_s
        self.observation_max_age_s = observation_max_age_s
        self.calibration = calibration
        self.state = DISARMED
        self.fault_reason = None
        self.fault_detail = None
        self.ready_denied = None   # safety reason that held the last identify in CONFIGURE
        self.settings = None
        self.identified = False
        self.context_generation = 0
        self.sweep_seq = 0
        self.tx = None
        self.last_result = None
        self.last_liveness = clock.now()
        self.frx_sent_total = 0
        self.unsolicited_bytes = 0
        self.history = []   # (t, event, state) for determinism checks

    # -- helpers -----------------------------------------------------------
    def _log(self, event):
        self.history.append((round(self.clock.now(), 6), event, self.state))

    def _reply(self, ok, reason="OK", **data):
        return {"ok": ok, "reason": reason, "state": self.state, "data": data}

    def _fault(self, reason, detail=""):
        self.state = FAULT
        self.fault_reason = reason
        self.fault_detail = detail
        self.identified = False
        self._log(f"fault:{reason}")

    def _safety(self, now):
        return evaluate(self.safety.observe(now), now, self.observation_max_age_s)

    def _alive(self, now):
        return now - self.last_liveness <= self.heartbeat_timeout_s

    def _reconcile(self, now=None):
        """Fault/inhibit first: READY holds only while the fixture is safe."""
        if self.state != READY:
            return
        ok, why = self._safety(self.clock.now() if now is None else now)
        if not ok:
            self._fault(why, "safety observation lost while READY")

    def measurement_permission(self):
        now = self.clock.now()
        return (self.state == READY and self.identified and self.profile.known()
                and self._safety(now)[0] and self._alive(now))

    def _ensure_open(self):
        if not self.transport.is_open:
            self.transport.open()

    def _end_tx(self, result):
        self.tx = None
        if result.frx_sent:
            self.frx_sent_total += 1
        return result

    # -- operations ----------------------------------------------------------
    def hello(self):
        self._reconcile()
        return self._reply(True, profile_id=self.profile.profile_id,
                           profile_known=self.profile.known(),
                           capabilities=["status", "heartbeat", "configure", "measure",
                                         "cancel", "acknowledge", "export"],
                           simulation=self.simulated)

    def status(self):
        self._reconcile()
        now = self.clock.now()
        obs = self.safety.observe(now)
        ok, why = evaluate(obs, now, self.observation_max_age_s)
        tx = self.tx
        res = self.last_result
        return self._reply(
            True,
            boot_id=self.boot_id,
            profile_id=self.profile.profile_id,
            profile_known=self.profile.known(),
            settings=self.settings.as_dict() if self.settings else None,
            acks=(tx.acks if tx else (res.acks if res else None)),
            observation=obs.as_dict(now), observation_ok=ok, observation_reason=why,
            context_generation=self.context_generation,
            sweep_id=(tx.sweep_id if tx else (res.sweep_id if res else None)),
            counts={"expected": (len(tx.assembler.expected) if tx and tx.assembler
                                 else (res.expected_count if res else None)),
                    "received": (len(tx.assembler.records) if tx and tx.assembler
                                 else (len(res.records) if res else 0))},
            completion=(res.status if res and not tx else None),
            fault=self.fault_reason,
            measurement_permission=self.measurement_permission(),
            transmitter_permission=False,
            rf_state="UNKNOWN",
            frx_sent_total=self.frx_sent_total,
            unsolicited_bytes=self.unsolicited_bytes,
        )

    def heartbeat(self):
        self._reconcile()
        self.last_liveness = self.clock.now()
        return self._reply(True)

    def configure(self, center_hz, span_hz, points_arg, reference_ohm):
        self._reconcile()
        if self.state == FAULT:
            return self._reply(False, "FAULT_LATCHED")
        if self.state not in (DISARMED, CONFIGURE, READY, COMPLETE):
            return self._reply(False, "BAD_STATE")
        if not self.profile.known():
            return self._reply(False, "UNKNOWN_PROFILE")
        try:
            req = validate_request(center_hz, span_hz, points_arg, reference_ohm, self.profile)
        except RequestError as e:
            return self._reply(False, e.reason, detail=e.detail)
        self.last_liveness = self.clock.now()
        self.settings = req
        self.identified = False
        self.ready_denied = None
        try:
            self._ensure_open()
        except TransportError as e:
            self._fault("SESSION_LOST", str(e))
            return self._reply(False, "SESSION_LOST", detail=str(e))
        self.tx = Transaction(transport=self.transport, clock=self.clock, profile=self.profile,
                              steps=IDENTIFY_STEPS, simulated=self.simulated)
        self.state = IDENTIFY
        self._log("configure")
        return self._reply(True)

    def measure(self):
        now = self.clock.now()
        self._reconcile(now)
        if self.state == FAULT:
            return self._reply(False, "FAULT_LATCHED")
        if self.state == CONFIGURE:
            ok, why = self._safety(now)
            return self._reply(False, why if not ok else "BAD_STATE")
        if self.state != READY or not self.identified:
            return self._reply(False, "BAD_STATE")
        ok, why = self._safety(now)
        if not ok:
            return self._reply(False, why)
        if not self._alive(now):
            return self._reply(False, "SESSION_LOST", detail="heartbeat stale")
        self.last_liveness = now
        self.sweep_seq += 1
        sweep_id = f"{self.boot_id}-g{self.context_generation}-s{self.sweep_seq}"
        self.last_result = None   # never concatenate old and new sweep results
        self.tx = Transaction(transport=self.transport, clock=self.clock, profile=self.profile,
                              steps=MEASURE_STEPS, request=self.settings, sweep_id=sweep_id,
                              simulated=self.simulated)
        self.state = MEASURING
        self._log("measure")
        return self._reply(True, sweep_id=sweep_id)

    def cancel(self):
        self._reconcile()
        if self.state == MEASURING:
            self.tx.cancel("CANCELLED", "cancelled by operator; RF state unknown")
            self.last_result = self._end_tx(self.tx.result)
            self.state = STOPPING
            self._log("cancel")
            return self._reply(True, notice=RF_NOTICE)
        if self.state == IDENTIFY:
            self.tx.cancel("CANCELLED", "identification cancelled")
            self._end_tx(self.tx.result)
            self.state = DISARMED
            self._log("cancel")
            return self._reply(True)
        if self.state == FAULT:
            return self._reply(False, "FAULT_LATCHED")
        return self._reply(False, "BAD_STATE")

    def acknowledge(self):
        self._reconcile()
        if self.state in (FAULT, STOPPING, COMPLETE):
            self.state = DISARMED
            self.fault_reason = None
            self.fault_detail = None
            self.identified = False
            self._log("acknowledge")
            return self._reply(True)
        return self._reply(False, "BAD_STATE")

    def export(self):
        self._reconcile()
        res = self.last_result
        if res is None or self.tx is not None:
            return self._reply(False, "BAD_STATE", detail="no finished sweep to export")
        z0 = res.request.reference_ohm
        meta = metadata(res, z0, self.profile, session_id=self.boot_id,
                        context={"context_generation": self.context_generation},
                        calibration=self.calibration)
        return self._reply(True, metadata=meta, csv=to_csv(res, z0, self.calibration),
                           records=record_rows(res, z0))

    # -- in-process event API (tests and simulation only) ----------------------
    def link_reset(self, detail="analyzer link reset"):
        """Uno/analyzer reset or reboot: identity and permission are lost."""
        if self.tx is not None:
            was_measuring = self.state == MEASURING
            self.tx.cancel("SESSION_LOST", detail)
            res = self._end_tx(self.tx.result)
            if was_measuring:
                self.last_result = res
                self._fault("SESSION_LOST", detail)
                return
        if self.state != FAULT:
            self.state = DISARMED
        self.identified = False
        self._log("link_reset")

    def poll(self):
        """One scheduling step. Returns True while a transaction is active."""
        now = self.clock.now()
        self._reconcile(now)                       # fault/inhibit first
        if self.state == MEASURING:
            ok, why = self._safety(now)
            if not ok:
                self.tx.cancel(why, "safety observation lost during sweep")
                self.last_result = self._end_tx(self.tx.result)
                self._fault(why, "safety observation lost during sweep")
                return False
            if not self._alive(now):               # session/context
                self.tx.cancel("SESSION_LOST", "heartbeat stale during sweep")
                self.last_result = self._end_tx(self.tx.result)
                self._fault("SESSION_LOST", "heartbeat stale during sweep")
                return False
        if self.tx is None:
            self._idle_drain()
            self.clock.wait(self.profile.poll_s)
            return False
        if not self.tx.step():                     # measurements
            return True
        res = self._end_tx(self.tx.result)
        if self.state == IDENTIFY:
            if res.status == "OK":
                self.state = CONFIGURE
                self.context_generation += 1
                self.identified = True
                ok, why = self._safety(self.clock.now())
                if ok:
                    self.state = READY
                    self._log("ready")
                else:
                    self.ready_denied = why     # READY needs the safe fixture
                    self._log(f"not_ready:{why}")
            else:
                self._fault(res.reason, res.detail)
        elif self.state == MEASURING:
            self.last_result = res
            if res.status == TX_COMPLETE:
                self.state = COMPLETE
                self._log("complete")
            else:
                self._fault(res.reason, res.detail)
        return False

    def _idle_drain(self):
        if not self.transport.is_open:
            return
        try:
            data = self.transport.read(4096)
        except TransportError as e:
            if self.state != FAULT:
                self.state = DISARMED
            self.identified = False
            self._log("link_lost")
            return
        if data:
            # Unsolicited bytes are never attributed to any sweep.
            self.unsolicited_bytes += len(data)
            if self.state in (CONFIGURE, READY, COMPLETE):
                self._fault("REPLAY", f"{len(data)} unsolicited bytes while idle")

    def run_until_idle(self, max_steps=1_000_000):
        for _ in range(max_steps):
            if self.state not in (IDENTIFY, MEASURING):
                return
            self.poll()
        raise RuntimeError("run_until_idle step bound reached")
