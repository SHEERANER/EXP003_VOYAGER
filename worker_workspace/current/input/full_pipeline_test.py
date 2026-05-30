#!/usr/bin/env python3
"""Full Pipeline End-to-End Test.
Runs layers 1-5 sequentially and validates the full pipeline output.
Computes final full_pipeline_quality metric.
"""

import json, os, subprocess, sys, time
from collections import defaultdict

BASE = "/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER"
SCRIPTS = os.path.join(BASE, "scripts")
OUTPUT = os.path.join(BASE, "output")
GOLD_PATH = os.path.join(BASE, "data", "gold_standard.json")

LAYERS = {
    "layer1": os.path.join(SCRIPTS, "layer1_variant_gene.py"),
    "layer2": os.path.join(SCRIPTS, "layer2_celltype.py"),
    "layer3": os.path.join(SCRIPTS, "layer3_cellcomm.py"),
    "layer4": os.path.join(SCRIPTS, "layer4_druggability.py"),
    "layer5": os.path.join(SCRIPTS, "layer5_narrative.py"),
}

EXPECTED_OUTPUTS = {
    "layer1": "layer1_benchmark.json",
    "layer2": "layer2_celltype.json",
    "layer3": "layer3_cellcomm.json",
    "layer4": "layer4_druggability.json",
    "layer5": "layer5_narrative.json",
}


def run_layer(name, script):
    """Run a layer script and return success + output."""
    print(f"\n{'='*60}")
    print(f"  Running {name.upper()}...")
    print(f"{'='*60}")
    try:
        result = subprocess.run(
            [sys.executable, script],
            cwd=BASE,
            capture_output=True,
            text=True,
            timeout=600,
        )
        success = result.returncode == 0
        print(f"  Exit code: {result.returncode}")
        if result.stdout:
            print("  STDOUT:", result.stdout[:500])
        if result.stderr and not success:
            print("  STDERR:", result.stderr[:500])
        return success, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        print(f"  TIMEOUT: {name} exceeded 600s")
        return False, "", "TIMEOUT"
    except Exception as e:
        print(f"  ERROR: {e}")
        return False, "", str(e)


def validate_outputs():
    """Check all expected output files exist and are valid JSON."""
    results = {}
    for layer, fname in EXPECTED_OUTPUTS.items():
        path = os.path.join(OUTPUT, fname)
        exists = os.path.exists(path)
        valid = False
        size = 0
        if exists:
            size = os.path.getsize(path)
            try:
                with open(path) as f:
                    json.load(f)
                valid = True
            except (json.JSONDecodeError, Exception) as e:
                print(f"  INVALID JSON in {fname}: {e}")
        results[layer] = {
            "file": fname,
            "exists": exists,
            "valid_json": valid,
            "size_bytes": size,
        }
    return results


def compute_final_quality():
    """Read layer5 output to get full_pipeline_quality."""
    path = os.path.join(OUTPUT, "layer5_narrative.json")
    if not os.path.exists(path):
        return None, "layer5_narrative.json not found"
    try:
        with open(path) as f:
            data = json.load(f)
        quality = data.get("full_pipeline_quality")
        narratives = data.get("narratives", [])
        per_triple = data.get("per_triple_quality", {})
        return quality, {
            "per_triple": per_triple,
            "num_narratives": len(narratives),
        }
    except Exception as e:
        return None, str(e)


def main():
    os.makedirs(OUTPUT, exist_ok=True)

    start_time = time.time()
    layer_results = {}

    # Run each layer in order
    for name, script in LAYERS.items():
        success, stdout, stderr = run_layer(name, script)
        layer_results[name] = {
            "success": success,
            "stdout_summary": stdout[:200] if stdout else "",
            "error": stderr[:200] if not success else "",
        }

    elapsed = time.time() - start_time

    # Validate outputs
    output_validation = validate_outputs()
    all_valid = all(v["valid_json"] for v in output_validation.values())

    # Compute final quality
    quality, quality_details = compute_final_quality()

    # Final report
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

    out_path = os.path.join(OUTPUT, "full_pipeline_test.json")
    with open(out_path, "w") as f:
        json.dump(report, f, indent=2, default=str)

    # Print summary
    print(f"\n{'='*60}")
    print(f"  FULL PIPELINE TEST COMPLETE")
    print(f"{'='*60}")
    print(f"  Elapsed: {elapsed:.1f}s")
    print(f"  All outputs valid: {all_valid}")
    print(f"  Full pipeline quality: {quality} (target: 0.8)")
    print(f"  Verdict: {report['verdict']}")
    print(f"  Report: {out_path}")

    return report


if __name__ == "__main__":
    main()
