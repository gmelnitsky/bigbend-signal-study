"""Parse the County signal timing sheets -> data/measured/county_timing.json.

From each sheet (text layer of data/measured/county-timing/<id>-*.pdf):
  - per phase 1..8: movement description, yellow, all-red (page 1-2)
  - schedule lines ("Pattern N on ...") and every coordination pattern: cycle, 16 split times, offset (pages 3-4)
The design pattern is chosen in config/corridor.toml [timing] (PM weekday = Pattern 37 at all four lights).
"""
import re, json, pathlib
import pymupdf

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT/"data/measured/county-timing"


def parse(pdf):
    with pymupdf.open(pdf) as doc:
        text = "\n".join(p.get_text() for p in doc)
    flat = " ".join(text.split())
    date = re.search(r"#\d{3}\s+([A-Z][a-z]+ \d+, \d{4})", flat).group(1)
    phases = {}
    for m in re.finditer(r"PHASE (\d) \(([^)]*)\)(.*?)(?=PHASE \d \(|----|Emergency|First Phases|$)", flat):
        n, rec, body = int(m.group(1)), m.group(2), m.group(3)
        y = re.search(r"Yellow ([\d.]+)", body); ar = re.search(r"All Red ([\d.]+)", body)
        mn = re.search(r"Minimum ([\d.]+)", body); mx = re.search(r"Max I ([\d.]+)", body)
        desc = body.split("Minimum", 1)[0].strip().removeprefix("SECONDS").strip()
        # The narrow movement column wraps alongside Passage and Max I on the
        # PDF. Five right-turn overlaps occur below the primary description.
        overlaps = re.findall(r"\b(NB|SB|EB|WB) RT\b", body)
        for direction in overlaps:
            if direction + " RT" not in desc:
                desc += f" & {direction} RT"
        if n not in phases and y:
            phases[n] = dict(movement=desc, overlap_right_turns=overlaps, recall=rec, yellow=float(y.group(1)), all_red=float(ar.group(1)) if ar else None,
                             min_green=float(mn.group(1)) if mn else None, max_green=float(mx.group(1)) if mx else None)
    schedule = re.findall(r"(Pattern \d+ on [^P]*?\((?:M-F|Everyday|Sat & Sun)\))", flat)
    startup = re.search(r"First Phases? Green: Phases (\d) & (\d)", flat)
    patterns = {}
    tables = re.split(r"Cycle Length\.+:\s*(\d+)\s*\[PATTERN (\d+)\]", text)
    for cycle, pattern, raw in zip(tables[1::3], tables[2::3], tables[3::3]):
        table = " ".join(raw.split())
        times = re.search(r"Time \.: (\d+(?: \d+){15})(?!\d)", table)
        tail = re.search(r"R4L (\d+(?: \d+){10})(?!\d)", table)
        if times is None or tail is None:
            raise ValueError(f"{pdf.name}: incomplete timing table for pattern {pattern}")
        splits = {i: int(t) for i, t in enumerate(times[1].split(), 1) if int(t)}
        header = next(line for line in raw.splitlines() if line.lstrip().startswith("Phase..."))
        markers = next(line for line in raw.splitlines() if line.lstrip().startswith("COORD.:"))
        columns = {m.end() - 1: int(m[0]) for m in re.finditer(r"\d+", header)}
        coord = [columns[m.start()] for m in re.finditer("X", markers)]
        patterns[pattern] = dict(cycle=int(cycle), splits=splits, offset=int(tail[1].split()[6]), coordinated_phases=coord)
    adaptive = re.findall(r"runs Adaptive Splits during Pattern (\d+)", flat, re.IGNORECASE)
    return dict(date=date, phases=phases, schedule=schedule, patterns=patterns, adaptive_patterns=adaptive,
                startup_phases=list(map(int, startup.groups())) if startup else None)


def main():
    out = {}
    for f in sorted(SRC.glob("*.pdf")):
        lid = f.name[:3]
        out[lid] = dict(file=f.name, **parse(f))
        p = out[lid]
        print(f"{lid} ({p['date']}): phases {sorted(p['phases'])}, patterns "
              + ", ".join(f"{k}: C={v['cycle']} off={v['offset']}" for k, v in p["patterns"].items()))
    json.dump(out, open(ROOT/"data/measured/county_timing.json", "w"), indent=1)


if __name__ == "__main__":
    main()
