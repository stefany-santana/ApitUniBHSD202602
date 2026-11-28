# Projeto A4 - API com Arquitetura em Camadas, FastAPI e Nginx

## Integrante da Equipe

- Stéfany Soares Santana

## Arquitetura do Projeto

- `app/main.py`: ponto de entrada, middlewares e registro de rotas.
- `app/core/`: infraestrutura central, conexão SQLite (`database.py`) e observabilidade (`observability.py`).
- `app/schemas/`: contratos de dados e modelos Pydantic (`models.py`).
- `app/repositories/`: camada de acesso a dados (CRUD isolado).
- `app/api/routes/`: controladores modulares e endpoints (`@router`).
- `app/docker-compose.yml`: orquestração do Prometheus e do Grafana.
- `app/prometheus.yml`: configuração de coleta do Prometheus.

## Como Executar a Aplicação (FastAPI)

1. Instale as dependências do projeto:

```bash
pip install -r requirements.txt
```

2. Inicie o servidor Uvicorn a partir da raiz do projeto:

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

A documentação interativa fica em `http://localhost:8000/docs`.

## Observabilidade (Prometheus + Grafana + Loguru)

### Arquitetura

```
FastAPI (/metrics) ──scrape a cada 5s──> Prometheus (:9090) ──data source──> Grafana (:3000)
      │
      └── logs com Loguru (pasta logs/)
```

| Componente | Função | Porta |
|---|---|---|
| FastAPI | Expõe as métricas em `/metrics` e gera logs | 8000 |
| Prometheus | Coleta e armazena as métricas | 9090 |
| Grafana | Visualização em dashboard | 3000 |

O Prometheus e o Grafana rodam em containers Docker (`app/docker-compose.yml`). A API roda diretamente no Codespace, e o Prometheus a acessa via `host.docker.internal:8000`.

### Etapa 1: Instrumentação da API

O arquivo `app/core/observability.py` contém um middleware (`ObservabilityMiddleware`) que, a cada requisição:

- registra uma entrada de log com o **Loguru** (método, rota, status e tempo de resposta);
- atualiza as métricas do **prometheus_client**.

O endpoint `GET /metrics` é registrado em `app/main.py`.

**Métricas expostas:**

| Métrica | Tipo | Labels | Descrição |
|---|---|---|---|
| `http_requests_total` | Counter | `endpoint`, `method`, `status_code` | Total de requisições HTTP recebidas |
| `http_request_duration_seconds` | Histogram | `endpoint`, `method`, `status_code` | Duração das requisições em segundos |

Para gerar tráfego, erros 4xx e 5xx e latência variada, a API possui as rotas de exemplo em `app/api/routes/registros.py`:

| Rota | Comportamento |
|---|---|
| `GET /registros` | Retorna 200 com atraso simulado |
| `GET /registros/{id}` | Retorna 200 (ou 404 para `id=999`) |
| `GET /erro` | Retorna 500 (erro simulado) |

### Etapa 2: Orquestração do Prometheus e do Grafana

Subir os containers:

```bash
docker compose -f app/docker-compose.yml up -d
```

- **Prometheus:** `http://localhost:9090` (verificar em *Status → Targets*; o job `fastapi_observability` deve estar `UP`).
- **Grafana:** `http://localhost:3000`.
- **Data source do Grafana:** Prometheus, com a URL `http://prometheus:9090`.

Trecho do `prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: "fastapi_observability"
    metrics_path: /metrics
    static_configs:
      - targets: ["host.docker.internal:8000"]
```

### Etapa 3: Dashboard com três painéis

O dashboard **Observabilidade API FastAPI** possui três painéis, todos com visualização *Time series*:

| Painel | Query PromQL | Unidade |
|---|---|---|
| Vazão (Throughput) | `sum(rate(http_requests_total[1m]))` | req/s |
| Taxa de Erros 4xx | `sum(rate(http_requests_total{status_code=~"4.."}[1m]))` | req/s |
| Taxa de Erros 5xx | `sum(rate(http_requests_total{status_code=~"5.."}[1m]))` | req/s |
| Latência Média de Resposta | `sum(rate(http_request_duration_seconds_sum[1m])) / clamp_min(sum(rate(http_request_duration_seconds_count[1m])), 1e-9)` | segundos |

![Dashboard](docs/dashboard.png)

O JSON do dashboard está em `docs/dashboard.json` (Grafana: *Dashboards → Import*).

### Como gerar tráfego para validar

Com a API e os containers no ar, rode em outro terminal:

```bash
while true; do
  curl -s -o /dev/null localhost:8000/registros
  curl -s -o /dev/null localhost:8000/registros/1
  curl -s -o /dev/null localhost:8000/registros/999
  curl -s -o /dev/null localhost:8000/erro
  sleep 0.5
done
```

Isso gera requisições com sucesso (200), erros de cliente (404) e de servidor (500), populando os três painéis. Para parar, use `Ctrl + C`.

### Uso de Inteligência Artificial

Foi utilizada IA como guia para a instrumentação da API, a configuração do Prometheus e do Grafana, a depuração de erros e a construção das queries PromQL, conforme permitido no enunciado da atividade.

### Observações sobre o dashboard (títulos e descrições dos painéis)

Durante a construção do dashboard, foi identificado um problema na versão do Grafana utilizada no Codespace: ao **renomear um painel pelo editor de painéis (Edit panel)**, o Grafana recriava o painel e perdia a referência ao data source `prometheus`. O resultado era o gráfico desaparecer e o painel passar a exibir "No data", mesmo com a query correta e o Prometheus coletando normalmente.

Esse comportamento foi diagnosticado da seguinte forma:

1. Verificou-se que a API respondia (`/registros` com status 200) e que o endpoint `/metrics` expunha as métricas.
2. Verificou-se no Prometheus que o target `host.docker.internal:8000/metrics` estava com status `UP` e que as queries retornavam valores (por exemplo, cerca de 6 req/s com tráfego gerado).
3. Concluiu-se que a coleta funcionava e que o problema estava somente na referência do painel ao data source dentro do Grafana. Painéis criados pelo **Explore** (que usa a referência correta) funcionavam normalmente.

**Solução adotada:** como alterar o título fazia o gráfico sumir, os painéis foram mantidos com o título gerado pelo Grafana (por exemplo, "New Panel") e a identificação de cada painel foi feita pelo campo **Description**, que explica o que cada um mostra e qual query utiliza. Isso não altera os dados, as queries nem o funcionamento do dashboard.

| Painel | Descrição cadastrada no Grafana |
|---|---|
| Vazão (Throughput) | Número de requisições HTTP por segundo recebidas pela API (throughput). |
| Taxa de Erros (4xx e 5xx) | Requisições por segundo com erro: 4xx (erro do cliente) e 5xx (erro do servidor). |
| Latência Média de Resposta | Tempo médio de resposta da API em segundos (soma das durações / total de requisições). |

Portanto, mesmo que o título exibido em algum painel seja diferente do enunciado, o conteúdo de cada painel corresponde ao solicitado: **vazão**, **taxa de erros (4xx e 5xx)** e **latência média de resposta**, conforme as queries PromQL listadas na tabela da Etapa 3.