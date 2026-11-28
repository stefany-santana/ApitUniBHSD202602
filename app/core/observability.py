import sys
import time
from loguru import logger
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

# 1. Configuração do Loguru
logger.remove()  # Remove o handler padrão para evitar duplicação
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    level="INFO",
)
logger.add(
    "logs/api.log",
    rotation="10 MB",
    retention="7 days",
    compression="zip",
    level="INFO",
    serialize=False,
)

# 2. Métricas do Prometheus
# Vazão e contagem de requisições (inclui status_code para separar 2xx, 4xx, 5xx)
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total de requisições HTTP recebidas pela API",
    ["method", "endpoint", "status_code"],
)

# Latência de resposta em segundos (permite calcular latência média ou percentis no Grafana)
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "Duração das requisições HTTP em segundos",
    ["method", "endpoint", "status_code"],
)

# Requisições simultâneas em andamento
HTTP_REQUESTS_IN_PROGRESS = Gauge(
    "http_requests_in_progress",
    "Número de requisições HTTP em processamento no momento",
    ["method", "endpoint"],
)


def _get_route_label(request: Request) -> str:
    """Usa o template da rota (ex: /registros) para evitar alta cardinalidade nas métricas."""
    route = request.scope.get("route")
    if route is not None and hasattr(route, "path"):
        return route.path
    return request.url.path


class ObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        # Evita poluir métricas e logs normais com o próprio scrape do Prometheus em /metrics
        if request.url.path == "/metrics":
            return await call_next(request)

        method = request.method
        endpoint_label = _get_route_label(request)
        start_time = time.perf_counter()

        HTTP_REQUESTS_IN_PROGRESS.labels(method=method, endpoint=endpoint_label).inc()
        logger.info(f"Requisição iniciada: {method} {request.url.path}")

        try:
            response = await call_next(request)
            status_code = str(response.status_code)
        except Exception as exc:
            status_code = "500"
            elapsed = time.perf_counter() - start_time
            HTTP_REQUESTS_IN_PROGRESS.labels(method=method, endpoint=endpoint_label).dec()
            HTTP_REQUESTS_TOTAL.labels(
                method=method, endpoint=endpoint_label, status_code=status_code
            ).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=method, endpoint=endpoint_label, status_code=status_code
            ).observe(elapsed)
            logger.exception(f"Erro não tratado em {method} {request.url.path}: {exc}")
            raise

        elapsed = time.perf_counter() - start_time
        endpoint_label = _get_route_label(request)  # Atualiza caso a rota tenha sido resolvida agora

        HTTP_REQUESTS_IN_PROGRESS.labels(method=method, endpoint=endpoint_label).dec()
        HTTP_REQUESTS_TOTAL.labels(
            method=method, endpoint=endpoint_label, status_code=status_code
        ).inc()
        HTTP_REQUEST_DURATION_SECONDS.labels(
            method=method, endpoint=endpoint_label, status_code=status_code
        ).observe(elapsed)

        log_msg = f"{method} {request.url.path} -> {status_code} ({elapsed*1000:.2f} ms)"
        if response.status_code >= 500:
            logger.error(log_msg)
        elif response.status_code >= 400:
            logger.warning(log_msg)
        else:
            logger.info(log_msg)

        return response


def metrics_endpoint(request: Request) -> Response:
    """Retorna as métricas formatadas no padrão texto do Prometheus."""
    data = generate_latest()
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)