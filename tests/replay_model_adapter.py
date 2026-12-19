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
from types import SimpleNamespace

from dave_conversation import REPLY_TOOL_NAME, extract_reply_input

MODEL = "claude-opus-5-5"
PROFILE = "opus-5.5-medium-8192-json-schema-v2"
MAX_TOKENS = 8192
BUDGET_USD = 15.0
MAX_CALLS = 112  # four preflight turns + 52 turns, at most two calls each


def request_options(original):
    if original.get("model") != MODEL:
        raise RuntimeError("Replay model mismatch; no fallback permitted")
    request = copy.deepcopy(original)
    request["max_tokens"] = MAX_TOKENS
    tools = request.pop("tools", [])
    if len(tools) != 1 or tools[0].get("name") != REPLY_TOOL_NAME:
        raise RuntimeError("Expected DAVE's single reply schema")
    request.pop("tool_choice", None)
    schema = tools[0]["input_schema"]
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
    # Array bounds remain enforced by DAVE's original local validator.
    transport_schema(schema)
    request["extra_body"] = {"output_config": {
        "effort": "medium", "format": {"type": "json_schema", "schema": schema}}}
    request["system"] += ("\n\nREPLAY TRANSPORT: Return the submit_field_reply input object "
                          "directly as JSON matching the required output schema. Do not call a tool. "
                          "All clinical, evidence and citation instructions above still apply.")
    return request


def normalize_response(response):
    """Decode only the requested JSON transport, then use the original validator.

    This is not a fallback parser for prose, fenced JSON, or old citation text.
    Never combine separate text blocks, guess source IDs, or repair model output.
    """
    if response.stop_reason != "end_turn":
        raise ValueError("Structured JSON reply did not finish normally")
    blocks = [b for b in response.content if getattr(b, "type", None) not in ("thinking", "redacted_thinking")]
    if len(blocks) != 1 or getattr(blocks[0], "type", None) != "text":
        raise ValueError("Expected exactly one structured JSON text block")
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate structured output key")
            result[key] = value
        return result
    payload = json.loads(blocks[0].text, object_pairs_hook=unique_keys)
    if not isinstance(payload, dict) or set(payload) != {"parts"}:
        raise ValueError("Expected the paragraph schema, not a legacy reply")
    normalized = SimpleNamespace(model=response.model, usage=response.usage,
                                 stop_reason=response.stop_reason,
                                 content=[SimpleNamespace(type="tool_use", name=REPLY_TOOL_NAME, input=payload)])
    extract_reply_input(normalized)
    return normalized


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
            count_args = {k: request[k] for k in ("model", "system", "messages") if k in request}
            # Include the schema in the cost count even on older SDKs whose
            # count_tokens signature does not yet accept output_config.
            count_args["system"] += "\n" + json.dumps(request["extra_body"]["output_config"]["format"]["schema"])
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
                row["content_block_types"] = [getattr(b, "type", None) for b in response.content]
                row["tool_names"] = [getattr(b, "name", None) for b in response.content if getattr(b, "type", None) == "tool_use"]
                try:
                    return normalize_response(response)
                except (ValueError, TypeError, AttributeError) as error:
                    row["transport_error"] = str(error)[:240]
                    # Feed an explicitly invalid candidate to the unchanged
                    # server validator so its existing one-repair budget applies.
                    return SimpleNamespace(model=response.model, usage=response.usage,
                                           stop_reason=response.stop_reason, content=[])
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
            "transport_rejections": sum("transport_error" in r for r in rows),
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
