"""Regression tests for the timing, demand and measurement fixes."""
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO
import json
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import nema
import build_network_gen
import derive
import formula
import plans
from build_demand import normalize_routes
from derive import directed_arrivals
from parse_county_timing import parse
from run_sumo import paired_comparison, window_counts
from to_optimizer import template
from verify_counts import check_counts, rows


class TimingTests(unittest.TestCase):
    def test_last_pattern_at_end_of_county_table(self):
        timing = parse(ROOT / "data/measured/county-timing/051-forest-park-pkwy.pdf")
        self.assertEqual(timing["patterns"]["55"]["offset"], 10)
        self.assertEqual(timing["adaptive_patterns"], ["37"])

    def test_phase_minimum_and_directional_through_starts(self):
        through_nb = {"movement": "Big Bend NB", "yellow": 4, "all_red": 1, "min_green": 10}
        through_sb = dict(through_nb, movement="Big Bend SB")
        left_sb = dict(through_nb, movement="Big Bend SB LT", min_green=6)
        left_nb = dict(left_sb, movement="Big Bend NB LT", min_green=8)
        phases = {1: left_sb, 2: through_nb, 5: left_nb, 6: through_sb}
        splits = {1: 7, 2: 23, 5: 7, 6: 23}
        inputs = phases, splits, set(splits), {"SB": 1, "NB": 1}, 1800, .9
        windows = nema.through_windows(inputs, 50, 30)
        self.assertEqual(windows, {"NB": (11, 14), "SB": (13, 12)})
        with self.assertRaises(ValueError):
            nema.through_windows(inputs, 50, 27)

    def test_near_coincident_ring_changes_preserve_cycle(self):
        phases = {n: dict(movement=label, yellow=4, all_red=1, min_green=5)
                  for n, label in [(1, "SB LT"), (2, "NB"), (5, "NB LT"), (6, "SB")]}
        splits = {1: 15, 2: 15, 5: 15.0008, 6: 14.9992}
        program = nema.build(phases, splits, set(splits), 60, 30)
        self.assertAlmostEqual(sum(duration for duration, _ in program), 60, places=9)


class DemandTests(unittest.TestCase):
    def test_printed_totals_must_be_complete_and_unique(self):
        base = ROOT / "data/measured/county-counts/051-forest-park-pkwy-2021-06-30.csv"
        counts, totals = rows(base), rows(base.with_suffix(".totals.csv"))
        self.assertEqual(check_counts(counts, totals), [])
        self.assertTrue(check_counts(counts, totals[:-1]))
        self.assertTrue(check_counts(counts, totals + [totals[0]]))
        self.assertTrue(check_counts(counts[:-1], totals))

    def test_midblock_arrivals_limit_upstream_platoon(self):
        def approach(q, right=0, left=0):
            return {"q_vph": q, "turn_share": {"T": 1 - right - left, "R": right, "L": left}}
        upstream = {"approaches": {"SB": approach(500), "EB": approach(200, right=.5), "WB": approach(100, left=1)}}
        downstream = {"approaches": {"SB": approach(1000)}}
        result = directed_arrivals(upstream, downstream, "SB")
        self.assertEqual(result["balance_vph"], 300)
        self.assertEqual(result["platoon_upper"], .5)

    def test_route_schedule_sorted_and_cut_at_end(self):
        with TemporaryDirectory() as folder:
            raw = Path(folder) / "raw.xml"
            out = Path(folder) / "routes.xml"
            raw.write_text('<routes><vType id="car"/><vehicle id="late" depart="9"/>'
                           '<vehicle id="b" depart="2"/><vehicle id="a" depart="1"/>'
                           '<vehicle id="c" depart="2"/><vehicle id="end" depart="8"/></routes>', encoding="utf-8")
            self.assertEqual(normalize_routes(raw, out, 8), (3, 2))
            root = ET.parse(out).getroot()
            self.assertEqual([node.get("id") for node in root.findall("vehicle")], ["a", "b", "c"])
            self.assertIsNotNone(root.find("vType"))


class MeasurementTests(unittest.TestCase):
    def test_window_clips_queue_and_counts_arrivals_and_teleports(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "summary.xml"
            states = [(0, 3, 10, 2, 0), (1, 4, 11, 3, 1), (2, 7, 13, 9, 2), (3, 9, 15, 14, 2)]
            xml = "".join(f'<step time="{i}" running="{running}" arrived="{arrived}" waiting="{waiting}" teleports="{teleports}"/>'
                          for i, running, arrived, waiting, teleports in states)
            path.write_text("<summary>" + xml + "</summary>", encoding="utf-8")
            self.assertEqual(window_counts(path, 1, 3), dict(arrivals=3, insertion_wait_seconds=12,
                                                           running_end=7, waiting_end=9, teleports=2))
            self.assertEqual(window_counts(path, 0, 1)["arrivals"], 10)

    def test_pairing_uses_both_seeds(self):
        def row(route, driving, delay):
            return dict(route_seed=route, sumo_seed=driving, delay_veh_h_per_h=delay)
        formula = [row(100, 200, 10), row(101, 201, 20)]
        search = [row(101, 201, 16), row(100, 200, 8)]
        result = paired_comparison(formula, search)
        self.assertEqual(result["mean_saving"], 3)
        self.assertEqual(result["pct_saving"], 20)
        with self.assertRaises(ValueError):
            paired_comparison(formula, [row(100, 201, 9), search[0]])


class CorridorTests(unittest.TestCase):
    """Build the study inputs from the same originals shipped in the source ZIP."""
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        measured = cls.root / "measured"
        shutil.copytree(ROOT / "data/measured/county-counts", measured / "county-counts")
        sheets = {pdf.name[:3]: dict(file=pdf.name, **parse(pdf))
                  for pdf in (ROOT / "data/measured/county-timing").glob("*.pdf")}
        (measured / "county_timing.json").write_text(json.dumps(sheets), encoding="utf-8")
        with patch.object(derive, "MEAS", measured), patch.object(derive, "BUILD", cls.root / "build"), redirect_stdout(StringIO()):
            derive.main()
        cls.cor = json.loads((cls.root / "build/corridor.json").read_text(encoding="utf-8"))

    def test_all_five_overlaps_and_coordinated_columns(self):
        expected = {("051", "3"): "WB", ("063", "5"): "EB", ("034", "1"): "WB",
                    ("034", "5"): "EB", ("034", "7"): "NB"}
        found = {}
        for light in self.cor["lights"]:
            timing, lid = light["timing"], light["id"]
            self.assertEqual(timing["coordinated_phases"], [4, 8] if lid == "051" else [2, 6])
            for n, phase in timing["phases"].items():
                for direction in phase["overlap_right_turns"]:
                    self.assertEqual(nema._moves(phase["movement"])[0][direction], {"R"})
                    found[lid, n] = direction
            if lid == "034":
                self.assertIn(7, timing["side_phases"])
        self.assertEqual(found, expected)

    def test_forsyth_split_phases_respect_dedicated_lanes(self):
        light = next(l for l in self.cor["lights"] if l["id"] == "040")
        saturation = self.cor["params"]["sat_flow_per_lane_vph"]
        ratio = 0
        for direction in ("EB", "WB"):
            a = light["approaches"][direction]
            left = a["turn_share"]["L"] * a["q_vph"]
            through_right = (a["turn_share"]["T"] + a["turn_share"]["R"]) * a["q_vph"]
            ratio += max(left, through_right / (a["lanes"] - 1)) / saturation
        a = light["approaches"]["WB"]
        self.assertAlmostEqual(a["q_vph"] / a["s_vph"], ratio)

    def test_compiled_access_geometry(self):
        cfg = self.root / "config"
        cfg.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / "config/corridor.toml", cfg / "corridor.toml")
        output = self.root / "build/sumo"
        with patch.object(build_network_gen, "ROOT", self.root), patch.object(build_network_gen, "OUT", output), redirect_stdout(StringIO()):
            build_network_gen.main()
        for c in ET.parse(output / "net.net.xml").getroot().iter("connection"):
            if c.get("from").startswith(("EIN_", "WIN_")):
                self.assertEqual(c.get("dir"), "r")
                self.assertEqual(c.get("toLane"), "0")

    def test_optimizer_export_reproduces_formula_and_feasibility(self):
        handoff = template(self.cor)
        restored = dict(params=handoff["params"], links=handoff["links"], lights=[])
        for item in handoff["lights"]:
            approaches = {d: dict(q_vph=q, s_vph=item["s"][d], turn_share=item["turn_share"][d])
                          for d, q in item["q"].items()}
            restored["lights"].append(dict(id=item["id"], timing=item["phase_timing"], approaches=approaches))
        plan = plans.webster_common(self.cor)
        plans.check(plan, restored, optimizer_candidate=True)
        C = plan["C"]
        greens = [plan["lights"][l["id"]]["g_main"] for l in restored["lights"]]
        offsets = [0, 30, 60, 90]
        self.assertAlmostEqual(formula.evaluate(restored, C, greens, offsets), formula.evaluate(self.cor, C, greens, offsets))
        self.assertIsNone(plans.check(plans.county_current(self.cor), restored))
        with self.assertRaisesRegex(ValueError, "saturation"):
            plans.check(plans.county_current(self.cor), restored, optimizer_candidate=True)


if __name__ == "__main__":
    unittest.main()
