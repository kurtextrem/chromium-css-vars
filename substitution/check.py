"""Recompute the medians in README.md from timings.json."""
import json
import pathlib
import statistics

data = json.loads((pathlib.Path(__file__).parent / "timings.json").read_text())
rows = data["aliases"]["rows"]
print("aliases", data["aliases"]["browser"])
for count in (0, 5, 10, 20):
    cells = []
    for terms in (20, 200):
        times = [r["ms"] for r in rows if (r["aliases"], r["terms"]) == (count, terms)]
        assert len(times) == 5
        cells.append(f"{terms} terms {statistics.median(times):.1f} ({min(times)}-{max(times)})")
    print(count, *cells, sep="  ")
for name, engine in data["ring"]["engines"].items():
    medians = [statistics.median(run) for run in engine["runs"]]
    fastest = min(min(run) for run in engine["runs"])
    print(f"{name} {engine['version']}: median {statistics.median(medians):.0f},",
          f"runs {min(medians):.0f}-{max(medians):.0f}, fastest update {fastest:.0f}")
