import json
from pathlib import Path
from static_cut import solve

root = Path(__file__).resolve().parents[1]
out = root / "mobile/app/src/test/resources/s4"
out.mkdir(parents=True, exist_ok=True)
base = json.loads((root / "experiments/configs/ljx-fixture-runs.json").read_text(encoding="utf-8-sig"))[0]
base["input"]["sample_manifest_sha256"] = "0" * 64
base["runtime"]["model_manifest_sha256"] = "0" * 64
mixed = json.loads((root / "planner/fixtures/mixed.json").read_text(encoding="utf-8-sig"))
for name, phone, desktop in (("mixed", 0, 0), ("local", 0, 1), ("remote", 1, 0), ("tie", 1, 1)):
    profile = mixed if name == "mixed" else {
        "schema_version": 1, "condition": "FIXTURE",
        "modules": {node: dict(phone_ms=phone, desktop_ms=desktop, upload_ms=0,
                              download_ms=0, rtt_ms=0, codec_ms=0)
                    for node in mixed["modules"]},
    }
    result = solve(profile)
    run = {**base, "run_id": "s4-fixture-" + name,
           "runtime": {**base["runtime"], **result["runtime"]}}
    payload = {"profile": profile, "cost_ms": result["minimum_cut"]["cost_ms"], "run": run}
    (out / f"{name}.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
