"""Install the reviewed DCC connection into known, hash-checked live containers.

The caller runs this as root on the two inspected hosts. No animal-data writes,
model calls, reference DB changes, systemd edits, or container recreation.
Private source configuration goes on the existing API /data volume. Backups
and receipts stay on the host. The release's Git changes must also be retained
in each deployment repository before a later Coolify rebuild.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import tempfile
import time
from datetime import datetime, timezone
import urllib.error
import urllib.request

PAYLOAD_REVISION = "ed4ba4cf142a4ce0a1075471703acc0a404ef6e8"
RAW = "https://raw.githubusercontent.com/voidwalker-sagewire/sagewire-dave-service/" + PAYLOAD_REVISION + "/"
PAYLOAD = {
    "herdmate_vet_api.py": "ff480a72af97a0561d0c2bf36ea69357368d05410569031870a3b6be4fd6e0b9",
    "dave_dcc_records.py": "04d7015617db0a61dbbab5a232b2f1035034ccfb3e7fdb263a0ec1010254e794",
    "web/dcc-vet.html": "b951cce0032c801629bbd5b78c237012d50b05640271a92a27c30bc5484c35e6",
    "web/dcc-records.js": "7cbf304f0e9e6094a5d632f6fc54650c6c140d504c9481d78c904f080c448e48",
}
OLD_API = "0e43c23b1f29d5429deff293eee112639b951f44c76f175ff7630d5e5a8923df"
OLD_PAGE = "75bc21f9330934c8aa5177f21d77f4ef66f2939cdfb46af024629322a90835d4"
ROOT = Path("/var/lib/sagewire/dcc-records")
CONFIG_PATH = "/data/dcc_records_connection.json"


class Stop(Exception):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def run(args, *, optional=False, timeout=25):
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if p.returncode and not optional:
        raise Stop("Command failed: " + " ".join(args[:3]) + ": " + p.stderr.decode(errors="replace")[:300])
    return None if p.returncode else p.stdout


def read_file(cid, path):
    present = run(["docker", "exec", cid, "test", "-f", path], optional=True)
    if present is None:
        return None
    return run(["docker", "exec", cid, "cat", path])


def write_file(cid, path, data, mode="644"):
    if data is None:
        run(["docker", "exec", cid, "rm", "-f", path])
        return
    with tempfile.NamedTemporaryFile() as tmp:
        os.chmod(tmp.name, int(mode, 8))
        tmp.write(data); tmp.flush()
        stage = path + ".dcc-install-new"
        run(["docker", "cp", tmp.name, cid + ":" + stage])
        run(["docker", "exec", cid, "chmod", mode, stage])
        run(["docker", "exec", cid, "mv", "-f", stage, path])
    if digest(read_file(cid, path)) != digest(data):
        raise Stop("Installed file did not match: " + path)


def get_public(path, body=None):
    req = urllib.request.Request("https://dave.sagewire.dev" + path,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", "Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def containers():
    ids = run(["docker", "ps", "-q"]).decode().split()
    if not ids:
        raise Stop("No running Docker containers were found")
    info = json.loads(run(["docker", "inspect", *ids]))
    # Retain only matching labels; never persist or print environment values.
    return [c for c in info if not c.get("Name", "").lstrip("/").startswith("dave-case-replay-")]


def for_domain(items, domain):
    return [c for c in items if any(domain in str(v) for v in (c.get("Config", {}).get("Labels") or {}).values())]


def env_value(info, key):
    return next((v.split("=", 1)[1] for v in info.get("Config", {}).get("Env", []) if v.startswith(key + "=")), "")


def api_get(info, path):
    port = env_value(info, "PORT") or "5005"
    if not port.isdigit():
        raise Stop("The API port is not recognized")
    code = ("import json,urllib.request; "
            "u='http://127.0.0.1:" + port + path + "'; "
            "print(json.dumps(json.load(urllib.request.urlopen(u,timeout=8))))")
    return json.loads(run(["docker", "exec", info["Id"], "python", "-c", code], timeout=12))


def plan(items, payload, sheet_id, host):
    api = for_domain(items, "dave.sagewire.dev")
    web = for_domain(items, "scanner.herdmate.ag")
    if host == "dave-brain-server" and len(api) != 1:
        raise Stop("Expected exactly one labeled live Dave API")
    if host == "piper-tts" and api:
        raise Stop("The Piper host unexpectedly has a labeled Dave API")
    if len(web) != 1:
        raise Stop("Expected exactly one labeled Scanner on this host")
    targets = []
    def add(c, path, data, allowed, mode="644"):
        before = read_file(c["Id"], path)
        if digest(before) not in allowed | {digest(data)}:
            raise Stop("Unrecognized live file; no changes made: " + path)
        if before != data:
            targets.append({"container": c["Id"], "path": path, "before": before, "after": data, "mode": mode})
    if api:
        c = api[0]
        if c.get("Config", {}).get("WorkingDir") != "/app":
            raise Stop("The API working directory changed")
        if not any(m.get("Destination") == "/data" and m.get("RW") for m in c.get("Mounts", [])):
            raise Stop("The existing writable /data volume is missing")
        configured = env_value(c, "DCC_RECORDS_SHEET_ID")
        if configured and configured != sheet_id:
            raise Stop("An existing environment setting selects a different source")
        config_path = env_value(c, "DCC_RECORDS_CONFIG_FILE") or CONFIG_PATH
        if config_path != CONFIG_PATH:
            raise Stop("A different persistent config path needs review")
        old_config = read_file(c["Id"], CONFIG_PATH)
        if old_config:
            cfg = json.loads(old_config)
            if cfg.get("schema_version") != 1 or cfg.get("sheet_id") != sheet_id:
                raise Stop("An existing persistent configuration differs")
        config = json.dumps({"schema_version": 1, "enabled": True, "sheet_id": sheet_id}, indent=2).encode() + b"\n"
        add(c, CONFIG_PATH, config, {None, digest(old_config)}, "600")
        add(c, "/app/dave_dcc_records.py", payload["dave_dcc_records.py"], {None})
        add(c, "/app/herdmate_vet_api.py", payload["herdmate_vet_api.py"], {OLD_API})
    for c in web:
        add(c, "/usr/share/nginx/html/dcc-records.js", payload["web/dcc-records.js"], {None})
        add(c, "/usr/share/nginx/html/vet.html", payload["web/dcc-vet.html"], {OLD_PAGE})
    return targets, api[0] if api else None


def record_targets(targets, folder):
    rows = []
    for i, t in enumerate(targets):
        filename = str(i) + "-before.bin"
        if t["before"] is not None:
            p = folder / filename; p.write_bytes(t["before"]); p.chmod(0o600)
        rows.append({"container":t["container"], "path":t["path"], "mode":t["mode"],
                     "before_sha256":digest(t["before"]), "after_sha256":digest(t["after"]),
                     "backup_file":filename if t["before"] is not None else None})
    return rows


def restore(targets):
    # Refuse to overwrite work changed by another deployment during this run.
    for t in targets:
        current = digest(read_file(t["container"], t["path"]))
        if current not in {digest(t["before"]), digest(t["after"])}:
            raise Stop("Rollback needs review; file changed independently: " + t["path"])
    for t in reversed(targets):
        write_file(t["container"], t["path"], t["before"], t["mode"])


def wait_api(info, expected_docs, revised):
    last = "not ready"
    for attempt in range(60):
        try:
            status = api_get(info, "/vet/status")
            paths = api_get(info, "/openapi.json").get("paths", {})
            if status.get("vet_knowledge_docs") != expected_docs:
                raise Stop("Reference library count changed")
            if revised and "/vet/records/status" not in paths:
                raise Stop("Updated records route is not ready")
            return status
        except Exception as e:
            last = str(e)
            if attempt % 10 == 0:
                print("Waiting for Dave to restart...", flush=True)
            time.sleep(2)
    raise Stop("Dave did not recover: " + last[:150])


def apply(sheet_id):
    host = socket.gethostname()
    if host not in {"dave-brain-server", "piper-tts"}:
        raise Stop("This is not one of the two inspected hosts")
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", sheet_id):
        raise Stop("A verified current DCC 2.1 sheet ID is required")
    payload = {}
    for path, expected in PAYLOAD.items():
        with urllib.request.urlopen(RAW + path, timeout=30) as r:
            data = r.read()
        if digest(data) != expected:
            raise Stop("Release checksum mismatch; nothing installed")
        payload[path] = data
    # Validate syntax without importing the API, loading models or making calls.
    compile(payload["herdmate_vet_api.py"], "herdmate_vet_api.py", "exec")
    compile(payload["dave_dcc_records.py"], "dave_dcc_records.py", "exec")
    targets, api = plan(containers(), payload, sheet_id, host)
    code, public_before = get_public("/openapi.json")
    if code != 200:
        raise Stop("The public API is not healthy before installation")
    before_status = None
    if api:
        if api_get(api, "/openapi.json") != public_before:
            raise Stop("The labeled container does not match the public API")
        before_status = api_get(api, "/vet/status")
        if not before_status.get("ready") or not before_status.get("vet_knowledge_docs"):
            raise Stop("Dave's existing reference library is not ready")
    elif "/vet/records/status" not in public_before.get("paths", {}):
        raise Stop("Install the API on dave-brain-server before the Piper page")
    if not targets and "/vet/records/status" in public_before.get("paths", {}):
        print(json.dumps({"host":host,"status":"already_installed","payload":PAYLOAD_REVISION}))
        return
    folder = ROOT / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + PAYLOAD_REVISION[:8])
    folder.mkdir(mode=0o700)
    manifest = {"host":host, "payload":PAYLOAD_REVISION, "status":"backed_up", "api_container":api["Id"] if api else None,
                "reference_docs_before":before_status.get("vet_knowledge_docs") if before_status else None,
                "targets":record_targets(targets,folder)}
    receipt = folder / "receipt.json"
    receipt.write_text(json.dumps(manifest,indent=2)); receipt.chmod(0o600)
    print("Preflight passed on " + host + ". Backups: " + str(folder), flush=True)
    try:
        manifest["status"] = "applying"; receipt.write_text(json.dumps(manifest,indent=2))
        # Install API/config before replacing this host's page. All targets
        # were already checked and backed up before the first write.
        api_targets = [t for t in targets if api and t["container"] == api["Id"]]
        for t in api_targets:
            write_file(t["container"],t["path"],t["after"],t["mode"])
        if api:
            run(["docker","exec",api["Id"],"python","-m","py_compile","/app/herdmate_vet_api.py","/app/dave_dcc_records.py"])
            run(["docker","restart","-t","30",api["Id"]],timeout=60)
            after_status = wait_api(api,before_status["vet_knowledge_docs"],True)
            manifest["reference_docs_after"] = after_status["vet_knowledge_docs"]
        if get_public("/vet/records/status")[0] != 401:
            raise Stop("Anonymous records access was not rejected")
        if get_public("/vet/ask",{"question":"connection check","records_mode":"dcc21"})[0] != 401:
            raise Stop("Anonymous record question was not rejected")
        for t in targets:
            if t not in api_targets:
                write_file(t["container"],t["path"],t["after"],t["mode"])
        if host == "piper-tts":
            for path, expected in (("vet.html",PAYLOAD["web/dcc-vet.html"]),("dcc-records.js",PAYLOAD["web/dcc-records.js"])):
                url = "https://scanner.herdmate.ag/" + path + "?dcc_release=" + PAYLOAD_REVISION
                req = urllib.request.Request(url,headers={"Cache-Control":"no-cache"})
                with urllib.request.urlopen(req,timeout=20) as r:
                    if digest(r.read()) != expected:
                        raise Stop("The public Scanner asset did not match the installed release: " + path)
            manifest["public_scanner_assets"] = "verified"
        manifest["status"] = "installed"
        manifest["anonymous_records_status"] = 401
        manifest["model_calls"] = 0
        manifest["signed_in_record_check"] = "pending"
        receipt.write_text(json.dumps(manifest,indent=2))
        print("BEGIN DCC RECORDS INSTALL RESULT")
        print(json.dumps({k:v for k,v in manifest.items() if k!='targets'},indent=2))
        print("Receipt: " + str(receipt))
        print("END DCC RECORDS INSTALL RESULT", flush=True)
    except BaseException:
        print("Install failed; restoring saved files...",flush=True)
        restore(targets)
        if api:
            run(["docker","restart","-t","30",api["Id"]],timeout=60)
            wait_api(api,before_status["vet_knowledge_docs"],False)
        manifest["status"] = "rolled_back";receipt.write_text(json.dumps(manifest,indent=2))
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sheet-id",required=True)
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise Stop("Run through the existing root SSH connection")
    ROOT.mkdir(parents=True,exist_ok=True,mode=0o700)
    os.chmod(ROOT,0o700)
    with (ROOT / ".install.lock").open("w") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop("A DCC records install is already running") from None
        apply(args.sheet_id)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("DCC INSTALL STOPPED: " + str(e),flush=True)
        raise SystemExit(1)
