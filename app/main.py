import json
import logging
import os
import time
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST, Histogram
from starlette.responses import Response


# --- Structured JSON Logging (ELK-ready) ---
class JsonFormatter(logging.Formatter):
    def format(self, record):
        log_record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
        }
        if hasattr(record, "extra_data"):
            log_record.update(record.extra_data)
        return json.dumps(log_record)

handler = logging.StreamHandler()
handler.setFormatter(JsonFormatter())
logger = logging.getLogger("kubepulse")
logger.setLevel(logging.INFO)
logger.handlers = [handler]

# --- Prometheus Metrics ---
REQUEST_COUNT = Counter(
    "kubepulse_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "http_status"],
)
REQUEST_LATENCY = Histogram(
    "kubepulse_request_duration_seconds",
    "HTTP request latency in seconds",
    ["endpoint"],
)

# --- FastAPI App ---
app = FastAPI(title="KubePulse SRE API", version="1.0.0")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:latest")

class AnalyzeRequest(BaseModel):
    incident: str

@app.middleware("http")
async def metrics_and_logging_middleware(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    duration = time.time() - start_time

    endpoint = request.url.path
    REQUEST_COUNT.labels(method=request.method, endpoint=endpoint, http_status=response.status_code).inc()
    REQUEST_LATENCY.labels(endpoint=endpoint).observe(duration)

    if endpoint != "/metrics":
        logger.info(
            "http_request",
            extra={"extra_data": {
                "method": request.method,
                "endpoint": endpoint,
                "status_code": response.status_code,
                "latency_ms": round(duration * 1000, 2),
            }},
        )

    return response

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "kubepulse-api"}

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.post("/api/analyze")
async def analyze_incident(payload: AnalyzeRequest):
    prompt = ( "You are a senior SRE. In 3 concise bullet points, give the likely root cause "
        f"and first troubleshooting command for this incident:\n{payload.incident}")

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            res = await client.post(
                f"{OLLAMA_BASE_URL}/api/generate",
                json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
            )

            res.raise_for_status()
            data = res.json()
            return {"model": OLLAMA_MODEL, "analysis": data.get("response", "")}
    except Exception as exc:
        logger.error("Error occurred while analyzing incident", extra={"extra_data": {"error": str(exc), "url": OLLAMA_BASE_URL}},)
        raise HTTPException(status_code=502, detail=f"Ollama unreachable: {str(exc)}")