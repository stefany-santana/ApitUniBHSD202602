from fastapi import FastAPI
from app.core.observability import ObservabilityMiddleware, metrics_endpoint
from app.api.routes.registros import router as registros_router

app = FastAPI(
    title="Projeto A4 - Arquitetura em Camadas",
    version="0.1.0"
)

# Middleware de logs + métricas
app.add_middleware(ObservabilityMiddleware)

# Endpoint de métricas do Prometheus
app.add_api_route(
    "/metrics",
    metrics_endpoint,
    methods=["GET"],
    tags=["Observabilidade"]
)

# Rotas da aplicação
app.include_router(registros_router, tags=["Registros"])
