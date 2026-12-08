"""Opt-in provider adapter, loaded only by the isolated replay worker.

Clinical source files and prompts are not edited. No production import exists.
"""
import copy
import json
import os
from pathlib import Path
import runpy
import threading
import time

MODEL = "claude-opus-5-5"
PROFILE = "opus-5.5-medium-8192-auto-strict-v1"
MAX_TOKENS = 8192
BUDGET_USD = 15.0
MAX_CALLS = 106  # preflight + 52 turns, at most two calls each


def request_options(original):
    if original.get("model") != MODEL:
        raise RuntimeError("Replay model mismatch; no fallback permitted")
    request = copy.deepcopy(original)
    request["max_tokens"] = MAX_TOKENS
    request["tool_choice"] = {"type": "auto", "disable_parallel_tool_use": True}
    # extra_body works with the previous container's SDK as well as new SDKs.
    request["extra_body"] = {"output_config": {"effort": "medium"}}
    def transport_schema(node):
        if isinstance(node, dict):
            constraints = {k: node.pop(k) for k in ("minItems", "maxItems") if k in node}
            if constraints:
                node["description"] = node.get("description", "") + " Constraints: " + json.dumps(constraints)
            for value in node.values():
                transport_schema(value)
        elif isinstance(node, list):
            for value in node:
                transport_schema(value)
    for tool in request.get("tools", []):
        tool["strict"] = True
        # Array bounds remain enforced by DAVE's original local validator.
        transport_schema(tool["input_schema"])
    return request


class ReplayMessages:
    def __init__(self, messages, output):
        self.messages = messages
        self.output = Path(output)
        self.spent = 0.0
        self.calls = 0
        self.stopped = False
        self.lock = threading.Lock()

    def record(self, row):
        with (self.output / "model-usage.jsonl").open("a") as stream:
            stream.write(json.dumps(row) + "\n")

    def create(self, **original):
        with self.lock:
            if self.stopped or self.calls >= MAX_CALLS:
                raise RuntimeError("Replay model run stopped; no further provider calls")
            request = request_options(original)
            # Count the actual request before reserving its maximum output cost.
            count_args = {k: request[k] for k in ("model", "system", "messages", "tools", "tool_choice") if k in request}
            try:
                counted = self.messages.count_tokens(**count_args).input_tokens
                if not isinstance(counted, int) or counted < 0 or counted > 100000:
                    raise RuntimeError("Unexpected replay input token count")
            except Exception as error:
                self.stopped = True
                self.record({"status": "token_count_failed", "requested_model": MODEL,
                             "error_type": type(error).__name__, "http_status": getattr(error, "status_code", None)})
                raise RuntimeError("Model access/token count check failed; replay stopped") from None
            reserve = counted * 0.000008 + MAX_TOKENS * 0.000020
            if self.spent + reserve > BUDGET_USD:
                self.stopped = True
                self.record({"status": "budget_stop", "estimated_usd": self.spent})
                raise RuntimeError("Replay reached its $15 estimated token budget")
            self.calls += 1
            started = time.monotonic()
            row = {"call": self.calls, "requested_model": MODEL, "profile": PROFILE,
                   "counted_input_tokens": counted, "reserved_usd": reserve}
            try:
                response = self.messages.create(**request)
                row["returned_model"] = getattr(response, "model", None)
                usage = response.usage
                values = {name: getattr(usage, name, 0) or 0 for name in
                          ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")}
                if any(not isinstance(v, int) or v < 0 for v in values.values()):
                    raise RuntimeError("Invalid provider usage")
                cost = (values["input_tokens"] * 4 + values["output_tokens"] * 20
                        + values["cache_creation_input_tokens"] * 8
                        + values["cache_read_input_tokens"] * 0.2) / 1000000
                self.spent += cost
                row.update(values, estimated_usd=cost, status="received",
                           stop_reason=getattr(response, "stop_reason", None))
                if row["returned_model"] != MODEL:
                    self.stopped = True
                    raise RuntimeError("Provider returned a different model; replay stopped")
                return response
            except Exception as error:
                self.stopped = True
                row.update(error_type=type(error).__name__, http_status=getattr(error, "status_code", None))
                # Unknown usage is charged against the conservative reservation.
                if "estimated_usd" not in row:
                    self.spent += reserve
                    row["estimated_usd"] = reserve
                row["status"] = "provider_failed_or_model_mismatch"
                raise RuntimeError("Requested model failed or mismatched; replay stopped") from None
            finally:
                row["seconds"] = round(time.monotonic() - started, 3)
                self.record(row)


def usage_summary(output):
    path = Path(output) / "model-usage.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    received = [r for r in rows if r.get("status") == "received"]
    return {"profile": PROFILE, "requested_model": MODEL,
            "provider_calls": len([r for r in rows if "call" in r]),
            "returned_models": sorted({r["returned_model"] for r in received}),
            "estimated_usd": round(sum(r.get("estimated_usd", 0) for r in rows if "call" in r), 6),
            "estimated_budget_usd": BUDGET_USD,
            "input_tokens": sum(r.get("input_tokens", 0) for r in rows),
            "output_tokens": sum(r.get("output_tokens", 0) for r in rows),
            "provider_seconds": round(sum(r.get("seconds", 0) for r in rows), 3),
            "stopped": any(r.get("status") != "received" for r in rows),
            "cost_note": "Token estimate, not an invoice; includes preflight, repairs and conservative unknown-usage reservations."}


def main():
    if os.environ.get("DAVE_REPLAY_MODEL_PROFILE") != PROFILE:
        raise SystemExit("Explicit isolated replay profile required")
    output = os.environ.get("DAVE_REPLAY_DIAGNOSTICS_DIR")
    if output != "/replay-output" or os.environ.get("CHROMA_DB_PATH") != "/replay-data":
        raise SystemExit("Isolated replay paths required")
    import anthropic
    original = anthropic.Anthropic
    def client(*args, **kwargs):
        kwargs.update(timeout=120.0, max_retries=0)
        instance = original(*args, **kwargs)
        instance.messages = ReplayMessages(instance.messages, output)
        return instance
    anthropic.Anthropic = client
    runpy.run_path("/replay-code/herdmate_vet_api.py", run_name="__main__")


if __name__ == "__main__":
    main()
