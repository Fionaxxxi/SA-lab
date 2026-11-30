"""Static placement for the phone-relay execution model (integer milliseconds)."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path

NODES = ("M1", "M2", "M3", "M4")
FIELDS = ("phone_ms", "desktop_ms", "upload_ms", "download_ms", "rtt_ms", "codec_ms")


def costs(profile):
    if profile.get("schema_version") != 1 or set(profile["modules"]) != set(NODES):
        raise ValueError("schema_version=1 and exactly M1–M4 required")
    result = []
    for node in NODES:
        row = profile["modules"][node]
        if any(type(row[k]) is not int or not 0 <= row[k] <= 1_000_000_000 for k in FIELDS):
            raise ValueError(f"{node}: each cost must be an integer from 0 to 1e9 ms")
        result.append((row["phone_ms"], sum(row[k] for k in FIELDS[1:])))
    return result


def solve(profile):
    pairs = costs(profile)
    # The graph has four independent source → node → sink paths.
    # Source side means phone. Cutting node → sink pays phone cost.
    # Each path must lose an edge; selecting its cheaper edge is a minimum cut.
    cut = tuple(int(remote < phone) for phone, remote in pairs)
    rows = []
    for bits in itertools.product((0, 1), repeat=4):
        rows.append({
            "placement": "".join(map(str, bits)),
            "remote_modules": [node for node, bit in zip(NODES, bits) if bit],
            "cost_ms": sum(pair[bit] for pair, bit in zip(pairs, bits)),
        })
    ranked = sorted(rows, key=lambda row: (row["cost_ms"], len(row["remote_modules"]), row["placement"]))
    best = ranked[0]
    if best["placement"] != "".join(map(str, cut)):
        raise RuntimeError("minimum cut and independent enumeration disagree")
    remote = best["remote_modules"]
    fingerprint = hashlib.sha256(json.dumps(profile, sort_keys=True).encode()).hexdigest()[:16]
    return {
        "minimum_cut": best,
        "runtime": {
            "plan_version": f"s4-{fingerprint}",
            "mode": "LOCAL" if not remote else "REMOTE" if len(remote) == 4 else "MANUAL_MIXED",
            "remote_modules": remote,
        },
        "enumeration": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--base-run", type=Path, help="Android run config to copy and update")
    parser.add_argument("--run-id", help="Unique ID for the generated Android run config")
    args = parser.parse_args()
    if bool(args.base_run) != bool(args.run_id) or (args.base_run and not args.output):
        parser.error("--base-run requires --run-id and --output")
    try:
        profile = json.loads(args.profile.read_text(encoding="utf-8-sig"))
        result = solve(profile)
        if args.base_run:
            if args.output.resolve() == args.base_run.resolve():
                raise ValueError("use a distinct output path to preserve the baseline")
            base = json.loads(args.base_run.read_text(encoding="utf-8-sig"))
            if base["run_id"] == args.run_id:
                raise ValueError("new run ID must differ from baseline")
            if profile.get("condition") != "MEASURED" and base["condition"] == "FORMAL":
                raise ValueError("synthetic or estimated costs cannot generate a FORMAL run")
            base["run_id"] = args.run_id
            base["runtime"].update(result["runtime"])
            result = base
        output = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
        if args.output:
            args.output.write_text(output, encoding="utf-8")
        else:
            print(output, end="")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

