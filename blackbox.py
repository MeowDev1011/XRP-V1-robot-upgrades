# =========================================================
# BLACKBOX - ON-BOARD FLIGHT RECORDER (passive, zero risk)
# Team Robots Legends - FUSAMO - XRP Iron Acres
# ---------------------------------------------------------
# A tiny RAM ring buffer that records WHAT HAPPENED during
# a match: crash spikes, grip events, live brain re-tunes,
# the return home and the final park lock.
#
# IRON RULES respected:
#   - It NEVER sleeps and NEVER creates a task: it is only
#     called from the existing 50 Hz loops (a few dict /
#     list writes, microseconds per call).
#   - It NEVER raises: every call is wrapped, so a logging
#     problem can NEVER disturb the control chain.
#   - Works on the real Pico W board (MicroPython) and in
#     the simulator (plain Python) with the same code.
#
# Read it AFTER the match (USB REPL / mremote / coach):
#   import blackbox
#   blackbox.print_summary()
#   for ev in blackbox.dump(): print(ev)
# ---------------------------------------------------------
# Usage inside weapons:
#   import blackbox as bb
#   bb.log(bb.CRASH, "spike=12.4deg")
# =========================================================
import time

# ---------------- event kinds ----------------
CRASH        = "CRASH"         # heading-error spike -> DAMP kick-in
GRIP         = "GRIP"          # wheel stalls -> BOOST raised
RETUNE       = "RETUNE"        # brain re-tuned KP/KD/BOOST live
RETURN_START = "RETURN_START"  # endgame return home began
PARK         = "PARK"          # robot locked inside the home zone
MATCH        = "MATCH"         # match lifecycle marker

# ---------------- tuning ----------------
CAP         = 64     # ring-buffer capacity (RAM budget ~4 KB)
THROTTLE_MS = 1500   # same-kind events closer than this are skipped
                      # (repeats only bump the `skipped` counter)

# ---------------- ring buffer ----------------
_buf = [None] * CAP   # preallocated: no per-event allocation growth
_head = 0             # next write slot
_count = 0            # valid events (<= CAP)
_seq = 0              # monotonic sequence number
_skipped = 0
_last = {}            # kind -> last logged ticks_ms (for throttling)


def _now():
    try:
        return time.ticks_ms()
    except AttributeError:  # plain-Python hosts (PC tests / REPL)
        return int(time.time() * 1000)
    except Exception:  # noqa: BLE001 - no timer in a bare host
        return 0


def log(kind, detail=""):
    """Record one event. Returns True if stored, False if skipped.
    NEVER raises, NEVER blocks, NEVER sleeps."""
    global _head, _count, _seq, _skipped
    try:
        now = _now()
        if kind in _last and _abs_diff(now, _last[kind]) < THROTTLE_MS:
            _skipped += 1
            return False
        _last[kind] = now
        _buf[_head] = (_seq, now, kind, detail)
        _seq += 1
        _head = (_head + 1) % CAP
        if _count < CAP:
            _count += 1
        return True
    except Exception:  # noqa: BLE001 - the recorder must be invisible
        return False


def _abs_diff(a, b):
    try:
        return abs(time.ticks_diff(a, b))
    except AttributeError:  # plain-Python hosts
        return abs(a - b)
    except Exception:  # noqa: BLE001
        return 1 << 30


def dump():
    """All stored events, oldest first: list of (seq, ms, kind, detail)."""
    try:
        if _count == 0:
            return []
        out = []
        start = (_head - _count) % CAP
        for i in range(_count):
            ev = _buf[(start + i) % CAP]
            if ev is not None:
                out.append(ev)
        return out
    except Exception:  # noqa: BLE001
        return []


def summary():
    """Dict: one count per kind + totals (for telemetry / snapshot)."""
    try:
        counts = {}
        for ev in dump():
            k = ev[2]
            counts[k] = counts.get(k, 0) + 1
        counts["total"] = _seq
        counts["skipped"] = _skipped
        return counts
    except Exception:  # noqa: BLE001
        return {"total": 0, "skipped": 0}


def clear():
    """Forget everything (call between matches if you want a fresh box)."""
    global _head, _count, _seq, _skipped
    try:
        for i in range(CAP):
            _buf[i] = None
        _head = 0
        _count = 0
        _seq = 0
        _skipped = 0
        _last.clear()
    except Exception:  # noqa: BLE001
        pass


def print_summary():
    """Human-readable post-match report (safe to call from the REPL)."""
    try:
        counts = summary()
        print("== BLACKBOX ==")
        print("events: %d stored / %d total (%d skipped by throttle)"
              % (_count, counts.get("total", 0), counts.get("skipped", 0)))
        order = (MATCH, CRASH, GRIP, RETUNE, RETURN_START, PARK)
        for k in order:
            if counts.get(k):
                print("  %-12s x%d" % (k, counts[k]))
        for ev in dump():
            print("  #%d t=%6.1fs %-12s %s"
                  % (ev[0], ev[1] / 1000.0, ev[2], ev[3]))
    except Exception:  # noqa: BLE001
        print("== BLACKBOX == (unavailable)")
