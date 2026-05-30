#!/usr/bin/env python3
"""
notify_voyager.py — no_agent feishu notification for VOYAGER project.

Reads STATUS.yaml + agent_control.yaml, outputs one-line summary.
Cron system delivers stdout as feishu message.

Standalone test:
  python3 notify_voyager.py
"""

import os
import re

PROJECT_ROOT = "/data/zhangshichen/jiuxing/research/experiments/EXP003_VOYAGER"


def parse_yaml_nested(path):
    try:
        with open(path) as f:
            lines = f.readlines()
    except FileNotFoundError:
        return {}

    def _parse_block(start_idx, base_indent):
        result = {}
        i = start_idx
        while i < len(lines):
            line = lines[i]
            stripped = line.rstrip()
            if not stripped or stripped.lstrip().startswith("#"):
                i += 1
                continue
            indent = len(line) - len(line.lstrip())
            if indent <= base_indent:
                break
            m = re.match(r"^(\s*)([\w][\w.\-+]*):\s*(.*)", line)
            if not m:
                i += 1
                continue
            key = m.group(2)
            value_str = m.group(3).strip()
            if value_str == "":
                nested, i = _parse_block(i + 1, indent)
                result[key] = nested if nested else {}
            else:
                val = value_str.strip('"').strip("'")
                if val.lower() == "true":
                    val = True
                elif val.lower() == "false":
                    val = False
                else:
                    try:
                        val = float(val) if "." in val else int(val)
                    except (ValueError, TypeError):
                        pass
                result[key] = val
                i += 1
        return result, i

    result, _ = _parse_block(0, -1)
    return result


def main():
    status = parse_yaml_nested(os.path.join(PROJECT_ROOT, "STATUS.yaml"))
    agent = parse_yaml_nested(os.path.join(PROJECT_ROOT, "agent_control.yaml"))

    phase = status.get("phase", "")
    sub_phase = status.get("sub_phase", "")
    branch = f"{phase}/{sub_phase}" if sub_phase else (phase or "")

    active_task = agent.get("active_task", {}) if isinstance(agent.get("active_task"), dict) else {}
    task_id = active_task.get("id", "none") if isinstance(active_task, dict) else "none"
    task_status = active_task.get("status", "?") if isinstance(active_task, dict) else "?"

    # VOYAGER-specific metrics
    pipeline = status.get("pipeline", {}) if isinstance(status.get("pipeline"), dict) else {}
    stats = pipeline.get("stats", {}) if isinstance(pipeline, dict) else {}
    nodes = stats.get("nodes", "?") if isinstance(stats, dict) else "?"

    target = agent.get("target", {}) if isinstance(agent.get("target"), dict) else {}
    goal = target.get("goal", "?")
    reached = target.get("reached", False)

    if reached:
        emoticon = "🎉"
    elif task_status == "in_progress":
        emoticon = "🔄"
    elif task_status == "done":
        emoticon = "✅"
    elif task_status == "pending":
        emoticon = "⏳"
    else:
        emoticon = "🔍"

    branch_text = f" [{branch}]" if branch else ""
    nodes_text = f"nodes={nodes}" if nodes != "?" else ""
    task_text = f"task={task_id}({task_status})"

    print(f"{emoticon} 003 VOYAGER{branch_text}: {nodes_text} {task_text}")


if __name__ == "__main__":
    main()
