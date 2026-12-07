"""T19 - fixed-seed event sequences; all invariants after each event (AA-01-14, AA-19)."""
import random
import unittest

from support import BENCH_FW150, SIM_N, SIM_N_PLUS_1, rig
from greybeard_aa30zero.safety import evaluate
from greybeard_aa30zero.supervisor import STATES

SEEDS = (1, 2, 3, 5, 8, 13, 21, 34, 55, 89)
# Weighted so that sequences reach READY, MEASURING, COMPLETE and STOPPING, not
# only early faults.
EVENT_WEIGHTS = {"configure": 4, "configure_bad": 1, "measure": 5, "cancel": 1,
                 "acknowledge": 3, "heartbeat": 3, "unsafe": 1, "safe": 3, "stale": 1,
                 "reset": 1, "late_bytes": 1, "poll": 3, "poll_many": 8, "status": 1}
EVENTS = tuple(EVENT_WEIGHTS)


def run_sequence(seed, profile, steps=200):
    rnd = random.Random(seed)
    sup, dev, tr, clock = rig(profile)
    log = []
    accepted_measures = 0
    prev_state = sup.state
    for _ in range(steps):
        ev = rnd.choices(EVENTS, weights=[EVENT_WEIGHTS[e] for e in EVENTS])[0]
        if ev == "configure":
            pts = rnd.choice([2, 3, 5])
            r = sup.configure(1_000_000, 200_000, pts, rnd.choice([50, 75]))
        elif ev == "configure_bad":
            r = sup.configure(rnd.choice([10, 40_000_000]), 1001, 0, -1)
        elif ev == "measure":
            r = sup.measure()
            accepted_measures += bool(r["ok"])
        elif ev == "cancel":
            r = sup.cancel()
        elif ev == "acknowledge":
            r = sup.acknowledge()
        elif ev == "heartbeat":
            r = sup.heartbeat()
        elif ev == "unsafe":
            sup.safety.set(**rnd.choice([{"inhibit": "RELEASED"}, {"route": "STATION"},
                                         {"external_rf": "PRESENT"}, {"valid": False}]))
            r = None
        elif ev == "safe":
            sup.safety.set(live=True, route="ISOLATED", inhibit="ASSERTED",
                           external_rf="ABSENT", valid=True)
            r = None
        elif ev == "stale":
            sup.safety.set(live=False, observed_at=clock.now())
            r = None
        elif ev == "reset":
            sup.link_reset()
            r = None
        elif ev == "late_bytes":
            tr.inject_at(clock.now() + rnd.random(), b"1.000000,50.000000,0.000000\r\n")
            r = None
        elif ev == "poll":
            sup.poll()
            r = None
        elif ev == "poll_many":
            for _ in range(rnd.randint(1, 400)):
                sup.poll()
            r = None
        else:
            r = sup.status()
        log.append((ev, None if r is None else (r["ok"], r["reason"]), sup.state))
        yield sup, tr, ev, prev_state, accepted_measures
        prev_state = sup.state


class T19(unittest.TestCase):
    def check_invariants(self, sup, tr, ev, prev_state, accepted):
        ctx = (ev, prev_state, sup.state)
        self.assertIn(sup.state, STATES, ctx)
        st = sup.status()["data"]
        self.assertFalse(st["transmitter_permission"], ctx)
        self.assertEqual(st["rf_state"], "UNKNOWN", ctx)
        if st["measurement_permission"]:
            self.assertEqual(sup.state, "READY", ctx)
            now = sup.clock.now()
            self.assertTrue(evaluate(sup.safety.observe(now), now, sup.observation_max_age_s)[0])
        # FAULT is left only by acknowledge, and only to DISARMED
        if prev_state == "FAULT":
            self.assertIn(sup.state, ("FAULT", "DISARMED"), ctx)
            if sup.state == "DISARMED":
                self.assertEqual(ev, "acknowledge", ctx)
        if sup.state == "READY":
            self.assertIn(prev_state, ("READY", "IDENTIFY", "CONFIGURE"), ctx)
        # frx only after fq and sw acknowledged in the same transaction, never more
        # frx than accepted measure requests, nothing written after frx except
        # the start of a later transaction
        w = tr.writes
        frx_idx = [i for i, x in enumerate(w) if x.startswith(b"frx")]
        self.assertLessEqual(len(frx_idx), accepted, ctx)
        for i in frx_idx:
            self.assertTrue(w[i - 1].startswith(b"sw") and w[i - 2].startswith(b"fq"), ctx)
            if i + 1 < len(w):
                self.assertTrue(w[i + 1] == b"ver\r\n" or w[i + 1].startswith(b"fq"), ctx)
        if sup.tx is not None and sup.tx.frx_sent:
            self.assertEqual(sup.tx.writes, 3, ctx)
        res = sup.last_result
        if sup.state == "COMPLETE":
            self.assertEqual(res.status, "COMPLETE", ctx)
        if res is not None:
            self.assertLessEqual(len(res.records), res.expected_count or 0, ctx)
            if res.status == "COMPLETE":
                self.assertEqual(len(res.records), res.expected_count, ctx)
            freqs = [r.frequency_hz for r in res.records]
            self.assertEqual(freqs, sorted(set(freqs)), ctx)

    def test_sequences(self):
        for profile in (SIM_N_PLUS_1, SIM_N, BENCH_FW150):
            for seed in SEEDS:
                with self.subTest(profile=profile.profile_id, seed=seed):
                    for sup, tr, ev, prev, acc in run_sequence(seed, profile):
                        self.check_invariants(sup, tr, ev, prev, acc)

    def test_reproducible(self):
        for seed in SEEDS:
            a = [(e, s.state) for s, _, e, _, _ in run_sequence(seed, SIM_N_PLUS_1)]
            sa = list(run_sequence(seed, SIM_N_PLUS_1))[-1]
            sb = list(run_sequence(seed, SIM_N_PLUS_1))[-1]
            self.assertEqual(sa[0].history, sb[0].history)
            self.assertEqual(sa[1].trace, sb[1].trace)
            b = [(e, s.state) for s, _, e, _, _ in run_sequence(seed, SIM_N_PLUS_1)]
            self.assertEqual(a, b)

    def test_sequences_reach_interesting_states(self):
        for profile in (SIM_N_PLUS_1, SIM_N, BENCH_FW150):
            seen, frx, completes = set(), 0, 0
            for seed in SEEDS:
                tr = None
                for sup, tr, ev, *_ in run_sequence(seed, profile):
                    seen.add(sup.state)
                    if sup.state == "COMPLETE":
                        completes += 1
                frx += sum(1 for w in tr.writes if w.startswith(b"frx"))
            self.assertTrue({"READY", "MEASURING", "COMPLETE", "STOPPING", "FAULT",
                             "DISARMED", "IDENTIFY"} <= seen, (profile.profile_id, seen))
            self.assertGreater(frx, 5, profile.profile_id)
            self.assertGreater(completes, 0, profile.profile_id)


if __name__ == "__main__":
    unittest.main()
