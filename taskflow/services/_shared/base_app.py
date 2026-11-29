import os
import json
import base64
import logging
import asyncio
from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","service":"' + os.getenv("SERVICE_NAME", "unknown") + '","msg":"%(message)s"}'
)
logger = logging.getLogger("taskflow")


async def register_in_etcd(service_name: str):
    etcd_url = os.getenv("ETCD_URL", "http://etcd:2379")
    pod_ip = os.getenv("POD_IP", service_name)
    key = base64.b64encode(f"/services/{service_name}/{pod_ip}".encode()).decode()
    val_obj = json.dumps({"service": service_name, "url": f"http://{service_name}:8000", "health": "/healthz"})
    val = base64.b64encode(val_obj.encode()).decode()
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            await client.post(f"{etcd_url}/v3/kv/put", json={"key": key, "value": val})
        logger.info(f"Registered {service_name} in etcd")
    except Exception as exc:
        logger.warning(f"etcd registration skipped: {exc}")


def setup_tracing(app: FastAPI, service_name: str):
    otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector.observability:4317")
    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=otlp_endpoint, insecure=True)))
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app)


def create_service_app(service_name: str, extra_lifespan=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await register_in_etcd(service_name)
        if extra_lifespan:
            async with extra_lifespan(app):
                yield
        else:
            yield

    app = FastAPI(title=f"TaskFlow - {service_name}", lifespan=lifespan)

    @app.get("/health")
    @app.get("/healthz")
    def health():
        return {"status": "ok", "service": service_name}

    Instrumentator().instrument(app).expose(app, endpoint="/metrics")
    setup_tracing(app, service_name)
    return app
