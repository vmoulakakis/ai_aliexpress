"""Bounded VMDB stream and multilingual worker. Never print raw data, URLs or tokens."""
import json, os, re, sys, time
from urllib.parse import urlparse
import requests

GATEWAY = "https://gqpbskssrvpfjtujwezc.supabase.co/functions/v1/vmdb-feed-neural-gateway-v1"
AUDIENCE = "vmdb-feed-neural-v1"
MODEL = "intfloat/multilingual-e5-small"
REVISION = "d829207ab28e6a5fb3aafb5d4c44111b8146db32"
SESSION = requests.Session()
TOKEN = None
TOKEN_UNTIL = 0

class WorkerError(Exception):
    pass

def oidc():
    global TOKEN, TOKEN_UNTIL
    if TOKEN and time.monotonic() < TOKEN_UNTIL:
        return TOKEN
    response = SESSION.get(
        os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"],
        params={"audience": AUDIENCE},
        headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]},
        timeout=20,
    )
    if response.status_code != 200:
        raise WorkerError("oidc_failure")
    TOKEN = response.json()["value"]
    TOKEN_UNTIL = time.monotonic() + 120
    return TOKEN

def call(action, **payload):
    body = {"action": action, **payload}
    for attempt in range(3):
        try:
            response = SESSION.post(
                GATEWAY, json=body, headers={"Authorization": "Bearer " + oidc()},
                timeout=(15, 75), allow_redirects=False,
            )
            if response.status_code in (429, 502, 503, 504) and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            data = response.json()
            if response.status_code != 200 or data.get("error"):
                err = str(data.get("error", "gateway_http_" + str(response.status_code)))
                raise WorkerError(err if re.fullmatch(r"[a-z0-9_]{1,100}", err) else "gateway_error")
            return data
        except (requests.RequestException, ValueError):
            if attempt == 2:
                raise WorkerError("gateway_transport_failure") from None
            time.sleep(2 ** attempt)
    raise WorkerError("gateway_transport_failure")

def finish(action, run_id, state, reason):
    try:
        result = call(action, run_id=run_id, state=state, reason=reason)
        print(json.dumps({k: result[k] for k in ("status", "scanned", "accepted", "processed", "explicit_eur") if k in result}), flush=True)
    except Exception:
        print("finalization_failed", flush=True)
        return False
    return True

def download_snapshot(url, path, deadline):
    """Download one stable local snapshot before slow database writes."""
    import shutil
    max_bytes = min(4 * 1024**3, max(0, shutil.disk_usage(os.path.dirname(path)).free - 1024**3))
    for attempt in range(3):
        try:
            if time.monotonic() >= deadline:
                raise WorkerError("download_budget")
            with SESSION.get(url, stream=True, allow_redirects=False, timeout=(20, 90),
                             headers={"Accept": "application/json"}) as response:
                if response.status_code != 200:
                    raise WorkerError("feed_http_" + str(response.status_code))
                written = 0
                with open(path, "wb") as file:
                    for chunk in response.iter_content(chunk_size=256 * 1024):
                        written += len(chunk)
                        if written > max_bytes:
                            raise WorkerError("snapshot_disk_guard")
                        if time.monotonic() >= deadline:
                            raise WorkerError("download_budget")
                        file.write(chunk)
                if not written:
                    raise WorkerError("empty_feed")
                print(json.dumps({"snapshot_bytes": written, "attempt": attempt + 1}), flush=True)
                return
        except requests.RequestException as exc:
            print("download_transport_retry:", type(exc).__name__, flush=True)
            if attempt == 2 or time.monotonic() >= deadline:
                raise WorkerError("feed_transport_exhausted") from None
            time.sleep(2 ** attempt)
    raise WorkerError("feed_transport_exhausted")

def feed():
    import ijson, tempfile
    d = call("feed_start")
    run_id, url = d["run_id"], d["feed_url"]
    state, reason, scanned = "failed", "feed_error", 0
    batch, size = [], 0
    start = time.monotonic()
    def flush():
        nonlocal batch, size
        if batch:
            result = call("feed_batch", run_id=run_id, scanned=scanned, rows=batch)
            batch, size = [], 0
            if scanned % 5000 < 200:
                print(json.dumps({"scanned": scanned, "accepted": result.get("accepted")}), flush=True)
    try:
        p = urlparse(url)
        if p.scheme != "https" or p.hostname != "affiliate.linkwi.se" or p.username or p.password:
            raise WorkerError("invalid_feed_host")
        with tempfile.TemporaryDirectory(prefix="vmdb-feed-") as temp:
            path = os.path.join(temp, "snapshot.json")
            download_snapshot(url, path, start + 900)
            with open(path, "rb") as raw:
                head = raw.read(4096).lstrip()
                raw.seek(0)
                if head.startswith(b"["):
                    prefix = "item"
                else:
                    m = re.match(rb'\{\s*"(products|items|data)"\s*:\s*\[', head)
                    if not m:
                        raise WorkerError("unsupported_feed_shape")
                    prefix = m.group(1).decode() + ".item"
                for item in ijson.items(raw, prefix, use_float=True):
                    item_bytes = len(json.dumps(item, ensure_ascii=False, allow_nan=False).encode("utf-8"))
                    if item_bytes > 600000:
                        raise WorkerError("oversized_feed_record")
                    if batch and (len(batch) >= 150 or size + item_bytes > 1200000):
                        flush()
                    batch.append(item)
                    size += item_bytes
                    scanned += 1
                    if time.monotonic() - start > 2400:
                        flush()
                        state, reason = "partial", "runtime_budget"
                        break
                else:
                    flush()
                    if scanned == 0:
                        raise WorkerError("empty_feed")
                    state, reason = "completed", "stream_end"
    except WorkerError as e:
        reason = str(e)
        state = "partial" if reason == "storage_guard" else "failed"
    except Exception as e:
        reason = "feed_parse_or_transport_error"
        print(type(e).__name__, flush=True)
    finally:
        ok = finish("feed_finish", run_id, state, reason)
    if state == "failed" or not ok:
        raise SystemExit(1)


def embeddings():
    import torch
    from transformers import AutoModel, AutoTokenizer
    d = call("embed_start")
    run_id = d["run_id"]
    state, reason, processed = "failed", "embedding_error", 0
    try:
        torch.set_num_threads(4)
        tok = AutoTokenizer.from_pretrained(MODEL, revision=REVISION, trust_remote_code=False)
        model = AutoModel.from_pretrained(MODEL, revision=REVISION, trust_remote_code=False, use_safetensors=True).eval()
        deadline = time.monotonic() + 1800
        while processed < 2048 and time.monotonic() < deadline:
            rows = call("embed_batch", run_id=run_id)["rows"]
            if not rows:
                state, reason = "completed", "no_pending_current_documents"
                break
            out = []
            for i in range(0, len(rows), 16):
                chunk = rows[i:i+16]
                inp = tok(["passage: " + r["content"] for r in chunk], max_length=512, padding=True, truncation=True, return_tensors="pt")
                with torch.inference_mode():
                    last = model(**inp).last_hidden_state
                    mask = inp["attention_mask"].unsqueeze(-1).to(last.dtype)
                    vec = (last * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1)
                    vec = torch.nn.functional.normalize(vec, p=2, dim=1)
                for r, v in zip(chunk, vec.tolist()):
                    out.append({"workspace_id":r["workspace_id"], "document_key":r["document_key"], "content_sha":r["content_sha"], "embedding":v})
            stored = call("embed_commit", run_id=run_id, rows=out)["accepted"]
            processed += int(stored)
            if stored == 0:
                state, reason = "partial", "source_changed"
                break
            print(json.dumps({"vectors_stored": processed}), flush=True)
        else:
            state, reason = "partial", "bounded_embedding_budget"
    except WorkerError as e:
        reason = str(e)
        state = "partial" if reason == "storage_guard" else "failed"
    except Exception as e:
        print(type(e).__name__, flush=True)
        reason = "model_or_runtime_error"
    finally:
        ok = finish("embed_finish", run_id, state, reason)
    if state == "failed" or not ok:
        raise SystemExit(1)

if __name__ == "__main__":
    try:
        if len(sys.argv) != 2 or sys.argv[1] not in ("feed", "embeddings"):
            raise WorkerError("invalid_worker_mode")
        (feed if sys.argv[1] == "feed" else embeddings)()
    except Exception as e:
        print("worker_failed:", type(e).__name__, flush=True)
        raise SystemExit(1) from None
