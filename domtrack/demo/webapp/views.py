from __future__ import annotations

import json
import uuid
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST
from pydantic import ValidationError

from domtrack.demo.server import DemoRequest, QUEUE_KEY, decode, demo_redis, job_key


def api_login_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"detail": "Sign in required."}, status=401)
        return view(request, *args, **kwargs)

    return wrapped


@login_required
def home(request):
    return render(request, "demo/demo.html")


@require_POST
@api_login_required
def extract(request):
    try:
        demo_request = DemoRequest.model_validate_json(request.body)
    except (ValidationError, ValueError):
        return JsonResponse({"detail": "Invalid extraction request."}, status=422)
    if demo_request.output_schema is not None:
        if not demo_request.api_key:
            return JsonResponse({"detail": "Add a BYOK API key to run schema extraction."}, status=400)
        if len(json.dumps(demo_request.output_schema)) > 20_000:
            return JsonResponse({"detail": "Schema is too large."}, status=400)
        try:
            from jsonschema import Draft202012Validator

            Draft202012Validator.check_schema(demo_request.output_schema)
        except ImportError:
            return JsonResponse({"detail": "Install the demo extra to validate JSON Schema."}, status=503)
        except Exception as exc:
            return JsonResponse({"detail": f"Invalid JSON Schema: {exc}"}, status=400)
    try:
        connection = demo_redis()
        connection.ping()
        job_id = uuid.uuid4().hex
        payload = demo_request.model_dump(mode="json", by_alias=True)
        with connection.pipeline(transaction=True) as pipe:
            pipe.hset(job_key(job_id), mapping={"status": "queued"})
            pipe.lpush(QUEUE_KEY, json.dumps({"job_id": job_id, "payload": payload}))
            pipe.llen(QUEUE_KEY)
            _, _, position = pipe.execute()
    except Exception as exc:
        return JsonResponse({"detail": f"Demo queue unavailable: {exc}"}, status=503)
    return JsonResponse(
        {"job_id": job_id, "status": "queued", "position": position}, status=202
    )


@require_GET
@api_login_required
def job_status(request, job_id: str):
    try:
        connection = demo_redis()
        job = connection.hgetall(job_key(job_id))
        if not job:
            return JsonResponse({"detail": "Job not found or expired."}, status=404)
        status = decode(job.get(b"status", b"queued"))
    except Exception as exc:
        return JsonResponse({"detail": f"Demo queue unavailable: {exc}"}, status=503)

    if status == "finished":
        return JsonResponse(
            {"job_id": job_id, "status": status, "result": json.loads(decode(job[b"result"]))}
        )
    if status == "failed":
        return JsonResponse(
            {"job_id": job_id, "status": status, "detail": "The queued request failed. Check the worker log."}
        )
    if status == "started":
        return JsonResponse({"job_id": job_id, "status": status, "position": 0})
    try:
        queued = connection.lrange(QUEUE_KEY, 0, -1)
        position = next(
            index + 1
            for index, item in enumerate(reversed(queued))
            if json.loads(item).get("job_id") == job_id
        )
    except (StopIteration, ValueError, TypeError):
        position = None
    return JsonResponse({"job_id": job_id, "status": status, "position": position})
