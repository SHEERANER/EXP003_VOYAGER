#!/usr/bin/env python3
"""
ADV-021 Pipeline Re-Run (Mentor takes over from stuck Worker)
Runs full pipeline test and reports results.
Saves output to full_pipeline_test.json
"""
import sys, os, time, json

BASE = "/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER"
os.chdir(BASE)
sys.path.insert(0, os.path.join(BASE, "scripts"))

import subprocess

SCRIPTS_DIR = os.path.join(BASE, "scripts")
OUTPUT_DIR = os.path.join(BASE, "output")

layers = [
    ("layer1", "layer1_variant_gene.py"),
    ("layer2", "layer2_celltype.py"),
    ("layer3", "layer3_cellcomm.py"),
    ("layer4", "layer4_druggability.py"),
    ("layer5", "layer5_narrative.py"),
]

expected_outputs = {
    "layer1": "layer1_benchmark.json",
    "layer2": "layer2_celltype.json",
    "layer3": "layer3_cellcomm.json",
    "layer4": "layer4_druggability.json",
    "layer5": "layer5_narrative.json",
}

layer_results = {}
start = time.time()

for name, script in layers:
    script_path = os.path.join(SCRIPTS_DIR, script)
    print(f"\n=== Running {name}: {script_path} ===")
    try:
        # Use Popen for live output, then read result
        proc = subprocess.Popen(
            [sys.executable, script_path],
            cwd=BASE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        stdout, stderr = proc.communicate(timeout=600)
        success = proc.returncode == 0
        layer_results[name] = {
            "success": success,
            "stdout_summary": stdout[:500] if stdout else "",
            "error": stderr[:500] if stderr else "",
        }
        print(f"  Exit: {proc.returncode}")
        if stdout:
            print(f"  STDOUT:\n{stdout[:800]}")
        if stderr and not success:
            print(f"  STDERR:\n{stderr[:500]}")
    except subprocess.TimeoutExpired:
        proc.kill()
        layer_results[name] = {"success": False, "stdout_summary": "", "error": "TIMEOUT"}
        print(f"  TIMEOUT")
    except Exception as e:
        layer_results[name] = {"success": False, "stdout_summary": "", "error": str(e)}
        print(f"  ERROR: {e}")

elapsed = time.time() - start

# Validate outputs
output_validation = {}
for layer, fname in expected_outputs.items():
    path = os.path.join(OUTPUT_DIR, fname)
    exists = os.path.exists(path)
    valid = False
    size = 0
    if exists:
        size = os.path.getsize(path)
        try:
            with open(path) as f:
                json.load(f)
            valid = True
        except:
            pass
    output_validation[layer] = {"file": fname, "exists": exists, "valid_json": valid, "size_bytes": size}

all_valid = all(v["valid_json"] for v in output_validation.values())

# Compute quality from layer5
quality = None
quality_details = {}
try:
    with open(os.path.join(OUTPUT_DIR, "layer5_narrative.json")) as f:
        l5 = json.load(f)
    quality = l5.get("full_pipeline_quality")
    quality_details = {
        "per_triple": l5.get("per_triple_quality", {}),
        "num_narratives": len(l5.get("narratives", [])),
    }
except Exception as e:
    quality_details = {"error": str(e)}

report = {
    "pipeline": "VOYAGER 5-Layer Full Pipeline",
    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    "elapsed_seconds": round(elapsed, 1),
    "layers_executed": layer_results,
    "output_validation": output_validation,
    "all_outputs_valid": all_valid,
    "full_pipeline_quality": quality,
    "quality_target": 0.8,
    "quality_met": quality is not None and quality >= 0.8,
    "quality_details": quality_details,
    "verdict": "PASS" if (all_valid and quality is not None and quality >= 0.8) else "NEEDS IMPROVEMENT",
}

out_path = os.path.join(OUTPUT_DIR, "full_pipeline_test.json")
with open(out_path, "w") as f:
    json.dump(report, f, indent=2, default=str)

print(f"\n{'='*60}")
print(f"  FULL PIPELINE TEST COMPLETE")
print(f"{'='*60}")
print(f"  Elapsed: {elapsed:.1f}s")
print(f"  All outputs valid: {all_valid}")
print(f"  Full pipeline quality: {quality} (target: 0.8)")
print(f"  Verdict: {report['verdict']}")
print(f"  Report: {out_path}")

# Print per-gene
if quality_details.get('per_triple'):
    print("\nPer-gene quality:")
    for g, s in sorted(quality_details['per_triple'].items()):
        print(f"  {g}: {s}")
