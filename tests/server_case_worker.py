"""Run inside a disposable container with revised code and a separate Chroma DB."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, "/replay-code")
import field_case_replay


def attach_reference_evidence(report, output):
    """Pool passages once and map each reply's V IDs to its supplied text."""
    traces = {}
    for path in sorted(Path(output).glob("evidence-*.json")):
        trace = json.loads(path.read_text())
        traces[(trace.get("session_id"), trace["question"])] = trace
    catalog = {}
    for turn in report["turns"]:
        trace = traces.get((turn.get("session_id"), turn.get("question")))
        if not trace:
            continue
        supplied = {}
        for reference in trace["references"]:
            key = hashlib.sha256(json.dumps([reference.get("source"), reference["passage"], reference.get("evidence_metadata", {})],
                                            ensure_ascii=False).encode()).hexdigest()
            catalog[key] = {"source": reference.get("source"), "passage": reference["passage"],
                            "evidence_metadata": reference.get("evidence_metadata", {})}
            supplied[reference["id"]] = key
        turn["supplied_reference_map"] = supplied
    report["reference_catalog"] = catalog


def attach_validation_diagnostics(report, output):
    """Keep rejected output private and tied to the exact failed request.

    Never attach it as a revised_response or include credentials/system prompts.
    """
    traces = {}
    for path in sorted(Path(output).glob("validation-*.json")):
        trace = json.loads(path.read_text())
        key = (trace.get("session_id"), trace.get("question"))
        if all(isinstance(value, str) and value for value in key):
            traces[key] = trace
    for turn in report["turns"]:
        if turn.get("status") != "request_error":
            continue
        trace = traces.get((turn.get("session_id"), turn.get("question")))
        if trace:
            turn["validation_diagnostic"] = {key: trace[key] for key in
                ("reason", "stop_reason", "raw_answer", "reference_ids", "model_attempts") if key in trace}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=1)
    args = parser.parse_args()
    output = Path("/replay-output")
    suite = json.loads(Path("/replay-code/suite.json").read_text())
    field_case_replay.validate_suite(suite)
    total = sum(len(case["turns"]) for case in suite["cases"]) * args.repeats
    server_log = (output / "server.log").open("w")
    profile = os.environ.get("DAVE_REPLAY_MODEL_PROFILE")
    service = "/replay-code/replay_model_adapter.py" if profile else "/replay-code/herdmate_vet_api.py"
    process = subprocess.Popen([sys.executable, service],
                               cwd="/replay-code", stdout=server_log, stderr=subprocess.STDOUT)
    completed = 0
    try:
        print("Starting the isolated revised DAVE service...", flush=True)
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError("The revised service stopped during startup; server.log contains diagnostics")
            try:
                status = field_case_replay.request_json("http://127.0.0.1:5005/vet/status")
                if status.get("conversation_policy_revision") == field_case_replay.POLICY_REVISION:
                    break
            except (OSError, ValueError):
                pass
            time.sleep(2)
        else:
            raise RuntimeError("The isolated service did not become ready within four minutes")
        # Exercise the real provider/SDK/format boundary before a full replay.
        # Passing this is a format check, not a clinical approval.
        questions = suite["cases"][0]["turns"][:4 if profile else 1]
        print(f"Checking {len(questions)} live reply formats before starting the full replay...", flush=True)
        checks, preflight_history = [], field_case_replay.initial_history(suite["cases"][0])
        for turn in questions:
            checked = field_case_replay.request_json("http://127.0.0.1:5005/vet/ask", {
                "question": turn["question"], "operation": "RegressionReplay", "user_id": "default",
                "session_id": "format-preflight", "conversation_history": preflight_history,
            })
            if not isinstance(checked.get("answer"), str) or not checked["answer"].strip():
                raise RuntimeError("The reply format check returned no answer")
            if checked.get("conversation_policy_revision") != field_case_replay.POLICY_REVISION:
                raise RuntimeError("The format check returned the wrong policy revision")
            checks.append(checked)
            preflight_history.extend([{"role": "user", "content": turn["question"]},
                                      {"role": "assistant", "content": checked["answer"]}])
        if profile:
            from replay_model_adapter import usage_summary, MODEL, PROFILE
            usage = usage_summary(output)
            if profile != PROFILE or usage["returned_models"] != [MODEL] or usage["stopped"]:
                raise RuntimeError("Preflight did not verify the selected stronger model")
            print("Verified provider model: " + MODEL + "; estimated token budget $15", flush=True)
        (output / "format-check.json").write_text(json.dumps({"checks": checks}, indent=2, ensure_ascii=False))
        print("Reply-format check passed; beginning the full case replay. Clinical review pending.", flush=True)
        original_request = field_case_replay.request_json
        def progress_request(url, payload=None):
            nonlocal completed
            response = original_request(url, payload)
            if payload is not None:
                # Persist returned payloads before progress/report assembly can fail.
                with (output / "received-replies.jsonl").open("a") as journal:
                    journal.write(json.dumps({"request": payload, "response": response}, ensure_ascii=False) + "\n")
                    journal.flush()
                    os.fsync(journal.fileno())
                completed += 1
                print(f"Received reply {completed}/{total}; clinical review pending", flush=True)
            return response
        field_case_replay.request_json = progress_request
        report = field_case_replay.replay(suite, "http://127.0.0.1:5005", args.repeats)
        attach_reference_evidence(report, output)
        attach_validation_diagnostics(report, output)
        report["run_info"] = json.loads((output / "run-info.json").read_text())
        if profile:
            report["run_info"]["model_usage"] = usage_summary(output)
            report["limitations"].append("Historical Haiku comparison: Opus uses adaptive thinking, schema-constrained JSON transport and an 8192 output-token cap. This run records its own clinical policy and source hashes; compare only runs with matching configurations. Generated conversation histories can diverge.")
        (output / "revised-results.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
        label = "REPLAY FINISHED" if report["summary"]["replay_complete"] else "REPLAY INCOMPLETE"
        print(label + ": " + json.dumps(report["summary"]), flush=True)
        print("Answers and references saved in revised-results.json; clinical review pending.", flush=True)
    except Exception as error:
        (output / "setup-error.json").write_text(json.dumps({"error": str(error), "new_model_tested": None, "received_replies": completed, "clinical_review": "not_performed"}))
        print("TEST STOPPED: " + str(error), flush=True)
        return 1
    finally:
        process.terminate()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        server_log.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
