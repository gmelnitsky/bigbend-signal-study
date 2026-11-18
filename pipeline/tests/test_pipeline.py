"""Regression tests for the timing, demand and measurement fixes."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import nema
from build_demand import normalize_routes
from derive import directed_arrivals
from parse_county_timing import parse
from run_sumo import paired_comparison, window_counts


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


class DemandTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
