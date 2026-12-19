#!/usr/bin/env python3
"""Copy a stopped private replay, overlay pinned revised code, and rerun it."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import gzip
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import textwrap
from urllib.request import urlopen

OVERLAYS = {
    "herdmate_vet_api.py": "herdmate_vet_api.py",
    "dave_conversation.py": "dave_conversation.py",
    "dave_fact_provenance.py": "dave_fact_provenance.py",
    "dave_medications.py": "dave_medications.py",
    "dave_case_context.py": "dave_case_context.py",
    "dave_field_guidance.py": "dave_field_guidance.py",
    "dave_evidence.py": "dave_evidence.py",
    "dave_injection_boundary.py": "dave_injection_boundary.py",
    "tests/field_case_replay.py": "field_case_replay.py",
    "tests/server_case_worker.py": "server_case_worker.py",
    "tests/replay_model_adapter.py": "replay_model_adapter.py",
    "tests/fact_retention_cases.json": "fact-retention-cases.json",
}


def print_review_report(output, *, full=False, report_format="gzip"):
    """Print an answer review packet; retain the full evidence report on server."""
    report = json.loads((Path(output) / "revised-results.json").read_text())
    for turn in report["turns"]:
        turn.pop("recorded_answer", None)
    if not full:
        # Avoid repeating long retrieved passages and bookkeeping in mobile
        # copy/paste. This is explicitly a projection, never the full evidence.
        report = {
            "kind": "answer_review_packet", "policy_revision": report.get("policy_revision"),
            "summary": report.get("summary"), "run_info": report.get("run_info"),
            "limitations": report.get("limitations", []) + [
                "Compact transfer: supplied passage catalog remains in the original revised-results.json on the server."],
            "turns": [{k: t[k] for k in ("case", "turn", "question", "status", "screening_flags", "error", "model_attempts", "validation_diagnostic", "initial_history", "review_criteria") if k in t}
                      | {"revised_response": {k: t.get("revised_response", {})[k] for k in
                         ("answer", "sources", "reply_origin", "model_attempts", "known_failure_flags")
                         if k in t.get("revised_response", {})}} for t in report["turns"]],
        }
    serialized = json.dumps(report, ensure_ascii=False, separators=(",", ":"))
    if report_format == "json":
        print("BEGIN DAVE JSON REPORT", flush=True)
        print(serialized, flush=True)
        print("END DAVE JSON REPORT", flush=True)
        return
    if report_format != "gzip":
        raise ValueError("Unknown report format")
    encoded = base64.b64encode(gzip.compress(serialized.encode())).decode()
    print("BEGIN DAVE REPORT", flush=True)
    print("\n".join(textwrap.wrap(encoded, 100)), flush=True)
    print("END DAVE REPORT", flush=True)


def replay_configuration(previous):
    if not previous.get("Name", "").lstrip("/").startswith("dave-case-replay-"):
        raise ValueError("Select a replay container, not production")
    if previous["State"].get("Running"):
        raise ValueError("Wait for the previous replay to stop")
    mounts = {mount["Destination"]: mount["Source"] for mount in previous["Mounts"]}
    if set(mounts) != {"/replay-code", "/replay-data", "/replay-output"}:
        raise ValueError("Unexpected previous replay mounts")
    if any(not source.startswith("/var/tmp/dave-") for source in mounts.values()):
        raise ValueError("Unexpected replay data locations")
    environment = dict(item.split("=", 1) for item in previous["Config"]["Env"] if "=" in item)
    if environment.get("CHROMA_HOST") != "127.0.0.1" or environment.get("CHROMA_DB_PATH") != "/replay-data":
        raise ValueError("The prior instance is not using an isolated reference DB")
    environment["DAVE_REPLAY_DIAGNOSTICS_DIR"] = "/replay-output"
    if any("\n" in value or "\r" in value for value in environment.values()):
        raise ValueError("Unsupported multiline environment value")
    return mounts, environment


def select_replay_suite(code, selection):
    """Select only a pinned synthetic fixture or the unchanged copied cases."""
    code = Path(code)
    if selection == "fact-retention":
        content = (code / "fact-retention-cases.json").read_bytes()
        suite = json.loads(content)
        if suite.get("kind") != "synthetic_fact_retention_v1":
            raise ValueError("Not the expected synthetic fact-retention fixture")
        cases = suite.get("cases", [])
        if not cases or len(cases) > 20 or not 1 <= sum(len(c.get("turns", [])) for c in cases) <= 48:
            raise ValueError("Synthetic test size outside the bounded replay allowance")
        (code / "suite.json").write_bytes(content)
    elif selection == "fixed-replies":
        # Keep private original turns unchanged; select complete conversations.
        original = json.loads((code / "suite.json").read_bytes())
        fresh = json.loads((code / "fact-retention-cases.json").read_bytes())
        original_ids = {"thin_bull", "two_animals", "hoof_medication", "ankle_wound"}
        fresh_ids = {"proposed_route_not_completed", "uncertain_soundalike",
                     "urgency_missing_assessment", "clarified_product_not_administered"}
        selected = [c for c in original["cases"] if c["id"] in original_ids]
        selected += [c for c in fresh["cases"] if c["id"] in fresh_ids]
        if {c["id"] for c in selected} != original_ids | fresh_ids:
            raise ValueError("Missing targeted original or synthetic case; nothing started")
        suite = {"kind": "fixed_reply_regression_v1", "cases": selected,
                 "limitations": list(dict.fromkeys(original.get("limitations", []) + fresh.get("limitations", []) + [
                     "Targeted original and synthetic conversations; text-only engineering review, not clinical approval."]))}
        content = json.dumps(suite, ensure_ascii=False).encode()
        (code / "suite.json").write_bytes(content)
    elif selection == "previous":
        content = (code / "suite.json").read_bytes()
        suite = json.loads(content)
    else:
        raise ValueError("Unknown replay suite")
    return {"selection": selection, "sha256": hashlib.sha256(content).hexdigest(),
            "cases": len(suite["cases"]), "turns": sum(len(c["turns"]) for c in suite["cases"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous-container", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--follow", action="store_true", help="Follow progress and print the compressed review report when finished")
    parser.add_argument("--full-report", action="store_true", help="Include the full supplied-passage catalog in the chat transfer")
    parser.add_argument("--report-format", choices=("gzip", "json"), default="gzip", help="Use json for readable copy/paste; gzip retains the compressed transfer")
    parser.add_argument("--model", choices=("claude-opus-5-5",), help="Opt-in stronger-model replay; production is untouched")
    parser.add_argument("--suite", choices=("previous", "fact-retention", "fixed-replies"), default="previous",
                        help="Replay the copied private cases or pinned new synthetic wording")
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.revision):
        raise SystemExit("A pinned 40-character source revision is required")
    old = json.loads(subprocess.check_output(["docker", "inspect", args.previous_container], text=True))[0]
    mounts, environment = replay_configuration(old)
    # Never inherit a previous experiment's model adapter implicitly.
    environment["CLAUDE_MODEL"] = "claude-haiku-4-5-20251001"
    environment.pop("DAVE_REPLAY_MODEL_PROFILE", None)
    environment.pop("DAVE_REPLAY_TIMEOUT_SECONDS", None)
    if args.model:
        environment["CLAUDE_MODEL"] = args.model
        environment["DAVE_REPLAY_MODEL_PROFILE"] = "opus-5.5-medium-8192-json-schema-v2"
        environment["DAVE_REPLAY_TIMEOUT_SECONDS"] = "300"
    work = Path(tempfile.mkdtemp(prefix="dave-case-replay-", dir="/var/tmp"))
    if shutil.disk_usage(work).free < 300 * 1024 * 1024:
        raise SystemExit("Less than 300 MB disk space is available; stopped")
    code, data, output = work / "code", work / "data", work / "output"
    print("Copying the existing private test cases and separate reference DB...", flush=True)
    shutil.copytree(mounts["/replay-code"], code)
    shutil.copytree(mounts["/replay-data"], data)
    output.mkdir(mode=0o700)
    base = "https://raw.githubusercontent.com/voidwalker-sagewire/sagewire-dave-service/" + args.revision + "/"
    hashes = {}
    for source, destination in OVERLAYS.items():
        with urlopen(base + source, timeout=60) as response:
            content = response.read()
        (code / destination).write_bytes(content)
        hashes[destination] = hashlib.sha256(content).hexdigest()
    selected_suite = select_replay_suite(code, args.suite)
    print("Selected suite: " + json.dumps(selected_suite), flush=True)
    (output / "run-info.json").write_text(json.dumps({
        "source_revision": args.revision, "previous_container": args.previous_container,
        "suite": selected_suite,
        "frozen_answer_baseline_revision": "1809839d5a72261e5a46aec4eb2d61620fd34e4f",
        "source_sha256": hashes, "model": environment.get("CLAUDE_MODEL", "claude-haiku-4-5-20251001"),
        "model_profile": environment.get("DAVE_REPLAY_MODEL_PROFILE", "original-service-settings"),
        "comparison_baseline_revision": "54f5287ed920e36738b40cdb72565e5075d79c40",
        "format_preflight": True, "clinical_review": "pending",
    }, indent=2))
    name = "dave-case-replay-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)
    envfile = work / "model.env"
    descriptor = os.open(envfile, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        stream.write("".join(f"{key}={value}\n" for key, value in environment.items()))
    command = ["docker", "run", "--detach", "--pull=never", "--name", name,
               "--user", "0:0", "--network", "bridge", "--memory", "2g", "--cpus", "1",
               "--env-file", str(envfile)]
    for source, destination, readonly in ((code, "/replay-code", True), (data, "/replay-data", False), (output, "/replay-output", False)):
        command.extend(["--mount", f"type=bind,source={source},target={destination}" + (",readonly" if readonly else "")])
    command.extend(["--entrypoint", "python3", old["Image"], "/replay-code/server_case_worker.py"])
    try:
        subprocess.run(command, check=True, capture_output=True, text=True, timeout=120)
    finally:
        envfile.unlink(missing_ok=True)
    print("Updated test started: " + name, flush=True)
    print("Progress command: docker logs --tail 25 " + name, flush=True)
    print("Results folder: " + str(output), flush=True)
    print("It checks live reply formats first (four turns for Opus) and starts the full replay only if they succeed.", flush=True)
    if args.follow:
        subprocess.run(["docker", "logs", "--follow", name], check=True)
        if not (output / "revised-results.json").exists():
            raise SystemExit("Replay stopped before a results report was created; share the preceding test error.")
        print_review_report(output, full=args.full_report, report_format=args.report_format)


if __name__ == "__main__":
    main()
