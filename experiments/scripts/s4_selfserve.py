"""Generate S4 baseline plans and derive the next plan from validated exports."""
import argparse
import json
import math
from pathlib import Path
from statistics import median
from uuid import uuid4
from zipfile import ZipFile

from experiments.scripts.mobile_experiment import build_run, validate_export
from planner.static_cut import NODES, solve


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def observations(archive, config, mode):
    checked = validate_export(archive)
    with ZipFile(archive) as bundle:
        rows = [json.loads(line) for line in bundle.read("events.jsonl").decode("utf-8-sig").splitlines()]
    rows = [e for e in rows if e["run_id"] == config["run_id"]]
    def key(e):
        return e["task_id"], e["attempt"]
    finished = {key(e) for e in rows if e["event"] == "TASK_TERMINAL" and e["status"] == "SUCCEEDED"}
    result = {n: [] for n in NODES}
    for e in rows:
        node = e.get("module_id")
        if key(e) in finished and node in result and e["event"] == "MODULE_END" and e["status"] == "OK":
            if e["executor"] != mode or not e.get("module_time_known"):
                raise ValueError(f"{node}: wrong executor or unknown module time")
            result[node].append(e)
    if not finished or any(len(v) != len(finished) or {key(e) for e in v} != finished for v in result.values()):
        raise ValueError("Each successful task must have one measurement for each module")
    return result, checked, len(finished), len({e["task_id"] for e in rows if e["event"] == "TASK_SUBMITTED"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    baseline = commands.add_parser("baseline")
    for flag in ("device", "samples", "output"):
        baseline.add_argument("--" + flag, type=Path, required=True)
    baseline.add_argument("--models", default=Path("models"), type=Path)
    baseline.add_argument("--duration", type=float, default=18.2186875)
    cut = commands.add_parser("cut")
    cut.add_argument("--output", type=Path, required=True)
    for flag in ("local", "remote"):
        cut.add_argument("--" + flag, type=Path, required=True)
    for flag in ("upload-mbps", "download-mbps", "rtt-ms"):
        cut.add_argument("--" + flag, type=float, required=True)
    report = commands.add_parser("check")
    report.add_argument("archive", type=Path)
    report.add_argument("--output", type=Path, required=True)
    a = parser.parse_args()
    try:
        if a.command == "check":
            write(a.output, validate_export(a.archive))
            return
        if a.command == "baseline":
            a.output.mkdir(parents=True, exist_ok=True)
            device = json.loads(a.device.read_bytes())
            for file, mode in (("01-local.json", "LOCAL"), ("02-remote.json", "REMOTE")):
                write(a.output / file, build_run(device, (a.models / "manifest.json").read_bytes(),
                    a.samples.read_bytes(), run_id=f"s4-{mode.lower()}-{uuid4().hex[:12]}",
                    mode=mode, warmup="WARM", duration_s=a.duration, keypoint_count=4))
            return
        if not all(math.isfinite(x) for x in (a.upload_mbps,a.download_mbps,a.rtt_ms)) or min(a.upload_mbps,a.download_mbps)<=0 or a.rtt_ms<0:
            raise ValueError("Require positive bandwidth in Mbps and nonnegative RTT in ms")
        local = json.loads((a.output / "01-local.json").read_bytes())
        remote = json.loads((a.output / "02-remote.json").read_bytes())
        l, lv, ls, la = observations(a.local, local, "LOCAL")
        r, rv, rs, ra = observations(a.remote, remote, "REMOTE")
        profiles = {}
        for n in NODES:
            profiles[n] = dict(phone_ms=round(median(e["elapsed_ms"] for e in l[n])),
                desktop_ms=round(median(e["elapsed_ms"] for e in r[n])),
                upload_ms=round(median(e["bytes_up"] for e in r[n])*0.008/a.upload_mbps),
                download_ms=round(median(e["bytes_down"] for e in r[n])*0.008/a.download_mbps),
                rtt_ms=round(a.rtt_ms),
                codec_ms=round(median(e["serialize_ms"]+e["deserialize_ms"] for e in r[n])))
        profile = dict(schema_version=1, condition="ESTIMATED", modules=profiles,
            link=dict(upload_mbps=a.upload_mbps, download_mbps=a.download_mbps, rtt_ms=a.rtt_ms),
            source_runs=[local["run_id"], remote["run_id"]], successful=[ls,rs], attempted=[la,ra])
        result = solve(profile)
        config = {**remote, "run_id": "s4-cut-"+uuid4().hex[:12],
                  "runtime": {**remote["runtime"], **result["runtime"]}}
        for file, value in (("cost-profile.json",profile),("cut-result.json",result),("03-cut.json",config),
                            ("01-validation.json",lv),("02-validation.json",rv)):
            write(a.output / file, value)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
