#!/usr/bin/env python3
"""Clear all stale claimed task cards and re-run the full pipeline."""
import os, shutil, subprocess, sys, json

BASE = "/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER"
CLAIMED_DIR = os.path.join(BASE, "task_cards", "claimed")
ARCHIVE_DIR = os.path.join(BASE, "task_cards", ".stale_archive_adv020")

os.makedirs(ARCHIVE_DIR, exist_ok=True)

# Move all claimed cards to archive
moved = 0
for f in os.listdir(CLAIMED_DIR):
    src = os.path.join(CLAIMED_DIR, f)
    dst = os.path.join(ARCHIVE_DIR, f)
    if os.path.isfile(src):
        # Skip if already exists in archive
        if os.path.exists(dst):
            os.remove(src)
        else:
            shutil.move(src, dst)
        moved += 1
        print(f"Moved: {f}")

print(f"\nTotal moved: {moved}")

# Now run the pipeline
print("\n" + "="*60)
print("Running full_pipeline_test.py...")
print("="*60)

os.chdir(BASE)
result = subprocess.run(
    [sys.executable, "scripts/full_pipeline_test.py"],
    capture_output=True, text=True, timeout=600
)

print(f"\nExit code: {result.returncode}")
print("STDOUT:")
print(result.stdout[-3000:] if len(result.stdout) > 3000 else result.stdout)
if result.stderr:
    print("STDERR (last 500):", result.stderr[-500:])

# Read and print quality
output_path = os.path.join(BASE, "output", "full_pipeline_test.json")
if os.path.exists(output_path):
    with open(output_path) as f:
        data = json.load(f)
    print(f"\n{'='*60}")
    print(f"QUALITY: {data['full_pipeline_quality']} / target 0.8")
    print(f"MET: {data['quality_met']}")
    print(f"VERDICT: {data['verdict']}")
    print(f"\nPer-gene quality:")
    for gene, q in data['quality_details']['per_triple'].items():
        status = "✓" if q >= 0.8 else "✗"
        print(f"  {gene}: {q} {status}")
else:
    print("ERROR: No output/full_pipeline_test.json produced!")
