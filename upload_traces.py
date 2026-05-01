"""
Upload acme_traces.jsonl to LangSmith.

Usage:
    uv run python upload_traces.py
    uv run python upload_traces.py --project my-project
    uv run python upload_traces.py --input acme_traces.jsonl --project acme-insights

Uses the two-step batch_ingest_runs() create+update pattern so costs/token
counts land on the monitoring dashboard. Timestamps are shifted so the latest
run is ~1 hour ago.
"""

import argparse
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from langsmith import Client, uuid7

BATCH_SIZE = 250


def parse_dt(s: str | None) -> datetime | None:
    if s is None:
        return None
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return dt.astimezone(timezone.utc)


def load_runs(input_path: Path) -> list[dict]:
    runs: list[dict] = []
    if input_path.is_dir():
        for f in sorted(input_path.glob("*.jsonl")):
            for line in f.read_text().splitlines():
                if line.strip():
                    runs.append(json.loads(line))
    elif input_path.suffix == ".json":
        runs = json.loads(input_path.read_text())
    else:  # .jsonl
        for line in input_path.read_text().splitlines():
            if line.strip():
                runs.append(json.loads(line))
    return runs


def shift_timestamps(runs: list[dict]) -> list[dict]:
    """Map traces into the last ~23h (LangSmith's ±24h ingestion window).

    Each trace gets its own delta so intra-trace timing is preserved, but the
    set of traces is compressed from the source 7-day spread into a recent
    23-hour window ending 30 minutes ago.
    """
    roots: dict[str, datetime] = {}
    for r in runs:
        if r.get("parent_run_id") is None and r.get("start_time"):
            roots[r["trace_id"]] = parse_dt(r["start_time"])
    if not roots:
        return runs

    earliest = min(roots.values())
    latest = max(roots.values())
    src_span = (latest - earliest).total_seconds() or 1.0

    now = datetime.now(timezone.utc)
    window_end = now - timedelta(minutes=30)
    window_start = now - timedelta(hours=23)
    dst_span = (window_end - window_start).total_seconds()

    deltas: dict[str, timedelta] = {}
    for trace_id, root_start in roots.items():
        frac = (root_start - earliest).total_seconds() / src_span
        target = window_start + timedelta(seconds=frac * dst_span)
        deltas[trace_id] = target - root_start

    print(f"Compressing {len(roots)} traces from {src_span/86400:.1f}d span into 23h window")
    for r in runs:
        delta = deltas.get(r["trace_id"])
        if delta is None:
            continue
        if r.get("start_time"):
            r["start_time"] = (parse_dt(r["start_time"]) + delta).isoformat()
        if r.get("end_time"):
            r["end_time"] = (parse_dt(r["end_time"]) + delta).isoformat()
    return runs


def remap_ids(runs: list[dict]) -> tuple[list[dict], dict]:
    """Regenerate all run IDs, preserving relationships."""
    id_map: dict[str, str] = {}
    for r in runs:
        if r.get("parent_run_id") is None:
            new_id = str(uuid7())
            id_map[r["id"]] = new_id
            id_map[r["trace_id"]] = new_id
    for r in runs:
        if r["id"] not in id_map:
            id_map[r["id"]] = str(uuid7())
    return runs, id_map


def rebuild_dotted_order(runs: list[dict], id_map: dict) -> list[dict]:
    by_trace: dict[str, list[dict]] = defaultdict(list)
    for r in runs:
        by_trace[id_map[r["trace_id"]]].append(r)

    dotted_orders: dict[str, str] = {}
    for trace_runs in by_trace.values():
        trace_runs.sort(key=lambda r: (r.get("parent_run_id") is not None, r.get("start_time") or ""))
        for r in trace_runs:
            new_id = id_map[r["id"]]
            ts = parse_dt(r["start_time"]).strftime("%Y%m%dT%H%M%S%f") + "Z"
            parent_new_id = id_map.get(r.get("parent_run_id"))
            if parent_new_id is None:
                dotted_orders[new_id] = f"{ts}{new_id}"
            else:
                parent_order = dotted_orders.get(parent_new_id, "")
                dotted_orders[new_id] = f"{parent_order}.{ts}{new_id}"
            r["_new_dotted_order"] = dotted_orders[new_id]
    return runs


def upload(runs: list[dict], id_map: dict, project: str, tag: str | None) -> None:
    client = Client()

    creates: list[dict] = []
    updates: list[dict] = []

    for r in runs:
        new_id = id_map[r["id"]]
        new_trace_id = id_map[r["trace_id"]]
        new_parent_id = id_map.get(r.get("parent_run_id"))
        dotted_order = r["_new_dotted_order"]

        tags = list(r.get("tags") or [])
        if tag and tag not in tags:
            tags.append(tag)

        extra = r.get("extra") or {}

        creates.append({
            "id": new_id,
            "trace_id": new_trace_id,
            "dotted_order": dotted_order,
            "parent_run_id": new_parent_id,
            "name": r.get("name"),
            "run_type": r.get("run_type"),
            "inputs": r.get("inputs") or {},
            "extra": extra,
            "tags": tags,
            "start_time": r.get("start_time"),
            "session_name": project,
        })

        updates.append({
            "id": new_id,
            "trace_id": new_trace_id,
            "dotted_order": dotted_order,
            "parent_run_id": new_parent_id,
            "extra": extra,
            "outputs": r.get("outputs"),
            "error": r.get("error"),
            "end_time": r.get("end_time"),
        })

    print(f"Uploading {len(creates)} runs in batches of {BATCH_SIZE}...")
    for i in range(0, len(creates), BATCH_SIZE):
        batch = creates[i:i + BATCH_SIZE]
        client.batch_ingest_runs(create=batch)
        print(f"  Created {min(i + BATCH_SIZE, len(creates))}/{len(creates)}")
    client.flush()
    print("Flushed creates.")

    for i in range(0, len(updates), BATCH_SIZE):
        batch = updates[i:i + BATCH_SIZE]
        client.batch_ingest_runs(update=batch)
        print(f"  Updated {min(i + BATCH_SIZE, len(updates))}/{len(updates)}")
    client.flush()
    print("Flushed updates.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(Path(__file__).parent / "acme_traces.jsonl"),
                        help="Path to .jsonl traces file (default: acme_traces.jsonl)")
    parser.add_argument("--project", "-p", default="interrupt-insights-workshop", help="Target LangSmith project name")
    parser.add_argument("--tag", default=None, help="Optional extra tag added to every run")
    args = parser.parse_args()

    input_path = Path(args.input)
    runs = load_runs(input_path)
    print(f"Loaded {len(runs)} runs from {input_path}")

    runs = shift_timestamps(runs)
    runs, id_map = remap_ids(runs)
    runs = rebuild_dotted_order(runs, id_map)

    upload(runs, id_map, args.project, args.tag)
    print(f"\nDone. Uploaded to project '{args.project}'.")


if __name__ == "__main__":
    main()
