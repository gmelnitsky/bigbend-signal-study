"""Build a SUMO signal program that follows the County's real dual-ring phase sequence (NEMA), scaled to a plan.

A plan fixes, per light: cycle C, the Big Bend block length (g_main + its clearance), the cross-street block (the rest),
and the offset (start of the Big Bend block). Inside each block every phase keeps its real yellow + all-red, and the
remaining green time is shared in the County's proportions (timing sheet, design pattern).
Phase meanings come from the sheet's movement text:
  "Big Bend Blvd. SB LT"                        -> SB left, protected
  "Big Bend Blvd. NB"                           -> NB through + right; NB left permissive (sheets mark LT phases Protected/Permissive)
  "Forsyth Blvd. WB & LT"                       -> WB through + right + left, protected (split phase)
  "Big Bend Blvd. SB LT ... Clayton Rd. WB RT"  -> SB left protected + WB right overlap
Ring 1 = phases 1-4, ring 2 = phases 5-8; a ring with no phases in a block follows the other ring there.
"""
import re

ORDER = {None: 0, "r": 0, "y": 1, "g": 2, "G": 3}


def _moves(desc):
    prot, perm = {}, set()
    for m in re.finditer(r"(NB|SB|EB|WB)\s*(& LT|LT|RT)?", desc):
        a, k = m.group(1), (m.group(2) or "").strip()
        if k == "LT":
            prot.setdefault(a, set()).add("L")
        elif k == "RT":
            prot.setdefault(a, set()).add("R")
        elif k == "& LT":
            prot.setdefault(a, set()).update({"L", "T", "R"})
        else:
            prot.setdefault(a, set()).update({"T", "R"})
            perm.add(a)          # left turns on gaps during the through phase (protected/permissive or no LT phase)
    return prot, perm


def _max(a, b):
    return a if ORDER[a] >= ORDER[b] else b


def left_only(desc):
    """Approach served by a protected-left-only phase (e.g. 'Big Bend Blvd. SB LT'), else None."""
    m = re.search(r"(NB|SB|EB|WB)\s*LT", desc)
    return m.group(1) if m and "& LT" not in desc else None


def clearance(phase):
    return phase["yellow"] + (phase["all_red"] or 0.0)


def minimum(phase):
    return phase.get("min_green") or 0.0


def _assign_greens(available, weights, minimums):
    """Allocate proportionally, holding any phase with a binding minimum at that minimum."""
    if available < sum(minimums.values()) - 1e-7:
        raise ValueError(f"{available:.2f}s of green cannot fit phase minima {minimums}")
    remaining = dict(weights)
    green = {}
    while remaining:
        scale = available / sum(remaining.values())
        proposed = {n: scale * weight for n, weight in remaining.items()}
        binding = [n for n in remaining if proposed[n] < minimums[n] - 1e-7]
        if not binding:
            return {**green, **proposed}
        for n in binding:
            green[n] = minimums[n]
            available -= green[n]
            del remaining[n]
    return green


def _schedule(phases, splits, main_phases, C_plan, main_block_plan, left_demand, sat_left, x_target):
    rings = {}
    for r, ids in ((1, [1, 2, 3, 4]), (2, [5, 6, 7, 8])):
        seq = [n for n in ids if n in splits]
        t = 0.0; tl = []
        for group, block in (([n for n in seq if n in main_phases], main_block_plan),
                             ([n for n in seq if n not in main_phases], C_plan-main_block_plan)):
            if not group:
                tl.append((t, t+block, None)); t += block; continue
            avail = block - sum(clearance(phases[n]) for n in group)
            share = {n: max(splits[n] - clearance(phases[n]), 0.1) for n in group}
            minimums = {n: minimum(phases[n]) for n in group}
            green = _assign_greens(avail, share, minimums)
            if left_demand:
                fixed = {}
                for n in group:
                    a = left_only(phases[n]["movement"])
                    if a is not None and len(group) > 1:
                        need = left_demand.get(a, 0.0)*C_plan/(sat_left*x_target)
                        fixed[n] = max(minimums[n], min(need, green[n]))
                rest = [n for n in group if n not in fixed]
                if fixed and rest:
                    left = avail - sum(fixed.values())
                    green = {**fixed, **_assign_greens(left, {n: share[n] for n in rest}, {n: minimums[n] for n in rest})}
            for n in group:
                d = clearance(phases[n]) + green[n]
                tl.append((t, t+d, n)); t += d
        rings[r] = tl
    return rings


def phase_inputs(light, params, nominal=False):
    """Arguments shared by the simulated signal program and the progression model."""
    timing = light["timing"]
    phases = {int(n): phase for n, phase in timing["phases"].items()}
    splits = {int(n): length for n, length in timing["splits"].items()}
    left = None if nominal else {d: a["q_vph"] * a["turn_share"]["L"] for d, a in light["approaches"].items()}
    return phases, splits, set(timing["main_phases"]), left, params["sat_flow_per_lane_vph"], params["x_max"]


def through_windows(inputs, cycle, main_block):
    """Return each through green as (start from the Big Bend block, duration)."""
    phases, splits, main_phases, left, sat, x = inputs
    rings = _schedule(phases, splits, main_phases, cycle, main_block, left, sat, x)
    windows = {"NB": [], "SB": []}
    for ring in rings.values():
        for start, end, n in ring:
            if n not in main_phases:
                continue
            prot, _ = _moves(phases[n]["movement"])
            for direction in windows:
                if "T" in prot.get(direction, ()):
                    windows[direction].append((start, end - start - clearance(phases[n])))
    if any(len(items) != 1 for items in windows.values()):
        raise ValueError("The progression surrogate expects one through phase per Big Bend direction.")
    return {d: items[0] for d, items in windows.items()}


def build(phases, splits, main_phases, C_plan, main_block_plan, left_demand=None, sat_left=1800.0, x_target=0.9):
    """Convert a fixed-time ring schedule to movement states, starting at the Big Bend block."""
    rings = _schedule(phases, splits, main_phases, C_plan, main_block_plan, left_demand, sat_left, x_target)

    def state_at(r, t):
        for s, e, n in rings[r]:
            if s <= t < e:
                if n is None:
                    return None
                y, ar = phases[n]["yellow"], phases[n]["all_red"] or 0.0
                return n, ("G" if t < e-y-ar else ("y" if t < e-ar else "r"))
        return None

    pts = {0.0, C_plan}
    for tl in rings.values():
        for s, e, n in tl:
            pts |= {s, e}
            if n is not None:
                pts |= {e-phases[n]["yellow"]-(phases[n]["all_red"] or 0.0), e-(phases[n]["all_red"] or 0.0)}
    pts = sorted(p for p in pts if 0 <= p <= C_plan)
    out = []
    for a, b in zip(pts, pts[1:]):
        # Retain even sub-millisecond intervals until cumulative endpoints
        # are rounded in plan_to_sumo. Dropping them shortens the cycle.
        mid = (a+b)/2; col = {}
        for r in (1, 2):
            st = state_at(r, mid) or state_at(3-r, mid)
            if not st or st[1] == "r":
                continue
            n, c = st
            prot, perm = _moves(phases[n]["movement"])
            for appr, mv in prot.items():
                for m in mv:
                    col[(appr, m)] = _max(col.get((appr, m)), c)
            for appr in perm:
                col[(appr, "L")] = _max(col.get((appr, "L")), "g" if c == "G" else "y")
        out.append((b-a, col))
    return out
