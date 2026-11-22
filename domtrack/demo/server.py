"""Django entrypoint and Redis worker for the browser demo."""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import BaseModel, Field, HttpUrl

from .. import trace
from ..capture import Recorder
from ..config import TracerConfig
from ..tables import DiscoveryConfig, discover_tables


class DemoRequest(BaseModel):
    url: HttpUrl
    duration_s: float = Field(default=15, gt=0, le=120)
    min_rows: int = Field(default=3, ge=1, le=100)
    min_cols: int = Field(default=2, ge=1, le=50)
    price_only: bool = False
    output_schema: dict[str, Any] | None = Field(default=None, alias="schema")
    api_key: str | None = Field(default=None, max_length=500)
    base_url: str = Field(default="https://api.openai.com/v1", max_length=500)
    model: str = Field(default="gpt-4o-mini", max_length=200)


QUEUE_KEY = "domtrack-demo:queue"
JOB_PREFIX = "domtrack-demo:job:"
JOB_TTL_SECONDS = 3600


def demo_redis():
    try:
        from redis import Redis
    except ImportError as exc:
        raise RuntimeError("Install the demo extra: pip install 'domtrack[demo]'") from exc
    redis_url = os.environ.get("DOMTRACK_REDIS_URL", "redis://127.0.0.1:6379/0")
    return Redis.from_url(redis_url)


def job_key(job_id: str) -> str:
    return f"{JOB_PREFIX}{job_id}"


def decode(value: bytes | str) -> str:
    return value.decode("utf-8") if isinstance(value, bytes) else value


def queued_extract(payload: dict) -> dict:
    try:
        return extract(DemoRequest.model_validate(payload))
    except ValueError as exc:
        raise RuntimeError(str(exc)) from exc


def extract(req: DemoRequest) -> dict:
    with tempfile.TemporaryDirectory(prefix="domtrack-demo-") as trace_dir:
        cfg = TracerConfig(
            url=str(req.url),
            headless=True,
            browser_cdp_url=os.environ.get("DOMTRACK_BROWSER_CDP_URL") or None,
            duration_ms=int(req.duration_s * 1000),
            snapshot_max_nodes=40_000,
            output_dir=trace_dir,
        )
        capture_result = Recorder(cfg).run()
        raw = trace.load_raw(capture_result.json_path)
        return discover_result(req, capture_result, raw)


def discover_result(req: DemoRequest, capture_result, raw: dict) -> dict:
    data = discover_tables(
        raw,
        DiscoveryConfig(min_rows=req.min_rows, min_cols=req.min_cols),
    )
    tables = data.get("tables", [])
    if req.price_only:
        tables = [table for table in tables if _has_price_column(table)]
    cleaned = None
    if req.output_schema is not None:
        if not req.api_key:
            raise ValueError("Add a BYOK API key to run schema extraction.")
        if len(json.dumps(req.output_schema)) > 20_000:
            raise ValueError("Schema is too large.")
        cleaned = _clean_with_llm(tables, req)

    return {
        "url": str(req.url),
        "capture": {
            "mutation_count": capture_result.mutation_count,
            "event_count": capture_result.event_count,
            "duration_s": req.duration_s,
        },
        "total_candidates": data.get("total_candidates", 0),
        "tables_returned": len(tables),
        "tables": tables,
        "cleaned": cleaned,
    }


_PRICE_WORDS = ("price", "cost", "amount", "قیمت", "تومان", "ریال")


def _has_price_column(table: dict) -> bool:
    for column in table.get("columns", []):
        features = column.get("features") or {}
        label = f"{column.get('semantic_label') or ''} {column.get('label') or ''} {column.get('id') or ''}"
        if features.get("is_currency") or any(word in label.lower() for word in _PRICE_WORDS):
            return True
    return False


def _clean_with_llm(tables: list[dict], req: DemoRequest) -> dict:
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:
        raise ValueError("Install the demo extra to validate a JSON Schema.") from exc
    try:
        validator = Draft202012Validator(req.output_schema)
        validator.check_schema(req.output_schema)
    except Exception as exc:
        raise ValueError(f"Invalid JSON Schema: {exc}") from exc
    base = req.base_url.rstrip("/")
    if not base.startswith(("https://", "http://")):
        raise ValueError("LLM base URL must use HTTP or HTTPS.")
    payload = {
        "schema": req.output_schema,
        "tables": [
            {
                "table_index": index,
                "columns": [
                    {"id": column.get("id"), "label": column.get("semantic_label") or column.get("label"), "type": column.get("atype")}
                    for column in table.get("columns", [])
                ],
                "rows": table.get("rows", [])[:500],
            }
            for index, table in enumerate(tables)
        ],
    }
    if len(json.dumps(payload, ensure_ascii=False)) > 1_000_000:
        raise ValueError("Selected rows exceed the 1 MB LLM request limit. Filter tables or rows first.")
    body = {
        "model": req.model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "Clean the extracted table rows into the requested JSON Schema. Return only a JSON object with a rows array. Do not invent values; use null when data is missing."},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
    }
    request = Request(
        f"{base}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {req.api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=120) as response:
            response_data = json.loads(response.read())
    except (HTTPError, URLError, TimeoutError) as exc:
        raise ValueError(f"LLM request failed: {exc}") from exc
    try:
        result = json.loads(response_data["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("LLM returned invalid JSON.") from exc
    if not isinstance(result, dict) or not isinstance(result.get("rows"), list):
        raise ValueError("LLM response must be a JSON object with a rows array.")
    for index, row in enumerate(result["rows"]):
        errors = list(validator.iter_errors(row))
        if errors:
            raise ValueError(f"LLM row {index + 1} does not match the schema: {errors[0].message}")
    return result


def main(argv: list[str] | None = None) -> int:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "domtrack.demo.config.settings")
    from django.core.management import execute_from_command_line

    parser = argparse.ArgumentParser(description="Run the domtrack demo Django server.")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8501)
    args = parser.parse_args(argv)
    execute_from_command_line(["domtrack-demo", "runserver", f"{args.host}:{args.port}", "--insecure"])
    return 0


def worker_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the single domtrack demo queue worker.")
    parser.add_argument("--redis-url", default=os.environ.get("DOMTRACK_REDIS_URL", "redis://127.0.0.1:6379/0"))
    args = parser.parse_args(argv)
    try:
        from redis import Redis
        from redis.exceptions import RedisError
    except ImportError:
        print("Install the demo dependencies with: pip install 'domtrack[demo]'", file=sys.stderr)
        return 1
    connection = Redis.from_url(args.redis_url)
    try:
        connection.ping()
    except RedisError as exc:
        print(f"Cannot connect to Redis: {exc}", file=sys.stderr)
        return 1
    lock_ttl = 120
    heartbeat_interval = 30
    worker_lock = connection.lock("domtrack-demo:single-worker", timeout=lock_ttl, thread_local=False)
    stop_worker = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop_worker.set())
    signal.signal(signal.SIGINT, lambda *_: stop_worker.set())
    waiting_message_printed = False
    while not worker_lock.acquire(blocking=False):
        if not waiting_message_printed:
            print("Another demo worker owns the Redis lock; waiting for it to exit.", flush=True)
            waiting_message_printed = True
        if stop_worker.wait(2):
            return 0
    print("Connected to Redis; single demo worker lock acquired.", flush=True)
    stop_heartbeat = threading.Event()

    def renew_worker_lock() -> None:
        while not stop_heartbeat.wait(heartbeat_interval):
            try:
                worker_lock.extend(lock_ttl, replace_ttl=True)
            except RedisError as exc:
                print(f"Could not renew the demo worker lock: {exc}", file=sys.stderr)
                return

    heartbeat = threading.Thread(target=renew_worker_lock, daemon=True)
    heartbeat.start()
    try:
        processing_key = f"{QUEUE_KEY}:processing"
        for pending in connection.lrange(processing_key, 0, -1):
            connection.lrem(processing_key, 1, pending)
            connection.lpush(QUEUE_KEY, pending)
        print("Demo worker is waiting for queued jobs.", flush=True)
        while not stop_worker.is_set():
            item = connection.brpoplpush(QUEUE_KEY, processing_key, timeout=2)
            if item is None:
                continue
            try:
                task = json.loads(item)
                job_id = task["job_id"]
                connection.hset(job_key(job_id), mapping={"status": "started"})
                print(f"Started demo job {job_id}.", flush=True)
                try:
                    result = queued_extract(task["payload"])
                except Exception as exc:
                    connection.hset(job_key(job_id), mapping={"status": "failed"})
                    print(f"Demo job {job_id} failed ({type(exc).__name__}).", file=sys.stderr, flush=True)
                else:
                    connection.hset(job_key(job_id), mapping={"status": "finished", "result": json.dumps(result)})
                    print(f"Finished demo job {job_id}.", flush=True)
                connection.expire(job_key(job_id), JOB_TTL_SECONDS)
            except Exception as exc:
                print(f"Could not process queued demo job: {exc}", file=sys.stderr)
            finally:
                connection.lrem(processing_key, 1, item)
    finally:
        stop_heartbeat.set()
        heartbeat.join(timeout=1)
        try:
            worker_lock.release()
        except RedisError:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(worker_main())
