#!/usr/bin/env python3
"""Build go2name.pkl mapping from go-basic.obo ontology file."""
import pickle, os

BASE = "/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER"
OBO_PATH = os.path.join(BASE, "data", "go-basic.obo")
OUT = os.path.join(BASE, "data", "go2name.pkl")

go2name = {}
current_id = None
current_name = None

with open(OBO_PATH, "r") as f:
    for line in f:
        line = line.strip()
        if line == "[Term]":
            if current_id and current_name:
                go2name[current_id] = current_name
            current_id = None
            current_name = None
        elif line.startswith("id: "):
            current_id = line[4:]
        elif line.startswith("name: "):
            current_name = line[6:]

    # Flush last term
    if current_id and current_name:
        go2name[current_id] = current_name

print(f"Built go2name mapping: {len(go2name)} entries")

# Sample
for k, v in list(go2name.items())[:5]:
    print(f"  {k} -> {v}")

with open(OUT, "wb") as f:
    pickle.dump(go2name, f)
print(f"\nSaved to {OUT} ({os.path.getsize(OUT)} bytes)")
