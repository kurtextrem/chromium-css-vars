"""Recompute the timing medians and inclusive sample counts using Python 3.10+."""
import csv
import json
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parents[1]
timings = json.loads((root / "results/timings.json").read_text())
for group, trials in timings.items():
    cases = {}
    for trial in trials:
        assert trial["count"] == 16
        assert trial["size"] * trial["percent"] == 100 * trial["readers"]
        value = "0px" if trial["name"] == "--local" else "1px"
        assert trial["end"] == [["1px", "0px"], [value, "0px"], [value, "0px"]]
        key = trial["name"], trial["rules"], trial["percent"]
        cases.setdefault(key, []).append(trial)
    for key, runs in sorted(cases.items()):
        rounds = 2 if group == "audit" else 5
        assert sorted(run["round"] for run in runs) == list(range(rounds))
        if group != "audit":
            print(group, *key, "median style ms", round(median(run["style"] for run in runs), 1))

folder = root / "profiles"
profiles = json.loads((folder / "blink.speedscope.json").read_text())
frames = [entry["name"] for entry in profiles["shared"]["frames"]]
metrics = json.loads((folder / "metrics.json").read_text())
with (folder / "summary.csv").open(newline="") as file:
    rows = list(csv.DictReader(file))
for profile, row, metric in zip(profiles["profiles"], rows, metrics, strict=True):
    assert profile["name"] == row["profile"] == metric["profile"]
    assert len(profile["samples"]) == int(row["main"])
    assert profile["weights"] == [1] * len(profile["samples"])
    style = [stack for stack in profile["samples"]
             if any("blink::StyleEngine::RecalcStyle(" in frames[i] for i in stack)]
    assert len(style) == int(row["recalc"])
    for term in list(row)[3:]:
        matches = {i for i, name in enumerate(frames) if term in name}
        assert sum(not matches.isdisjoint(stack) for stack in style) == int(row[term]), term
    print(profile["name"], "mean style ms", round(metric["styleMs"] / metric["styleCount"], 3))

print("Verified", sum(map(len, timings.values())), "pages and", len(rows), "profiles")
