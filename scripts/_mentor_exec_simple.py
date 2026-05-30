#!/usr/bin/env python3
"""ADV-023 Mentor executor — runs pipeline and captures quality."""
import json, subprocess, sys, os

BASE = "/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER"
SCRIPTS = os.path.join(BASE, "scripts")
os.chdir(BASE)

result = subprocess.run(
    [sys.executable, "scripts/full_pipeline_test.py"],
    cwd=BASE,
    capture_output=True, text=True, timeout=600
)

print("=== EXIT CODE ===")
print(result.returncode)
print("=== STDOUT (last 2K) ===")
out = result.stdout
print(out[-2000:] if len(out) > 2000 else out)
print("=== STDERR ===")
err = result.stderr or "(none)"
print(err[-1000:] if len(err) > 1000 else err)

outpath = os.path.join(BASE, "output", "full_pipeline_test.json")
if os.path.exists(outpath):
    with open(outpath) as f:
        data = json.load(f)
    q = data.get("full_pipeline_quality")
    met = data.get("quality_met")
    details = data.get("quality_details", {})
    per = details.get("per_triple", {})
    print("=== QUALITY ===")
    print(f"full_pipeline_quality={q}, met={met}")
    if per:
        for gene, score in sorted(per.items()):
            print(f"  {gene}: {score}")
