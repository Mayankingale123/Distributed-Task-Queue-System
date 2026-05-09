# 🚀 Distributed Task Queue System

> Async task processing backend built with **Django + Celery + RabbitMQ + Redis** — handling image resizing, email sending, and PDF generation with priority queues, exponential-backoff retry logic, real-time Flower monitoring, and full production deployment via Docker Compose, Nginx reverse proxy, and GitHub Actions CI/CD.

---

## 📌 Tech Stack

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-4.2-green?logo=django&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-5.3-brightgreen?logo=celery)
![RabbitMQ](https://img.shields.io/badge/RabbitMQ-3.12-orange?logo=rabbitmq&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7.0-red?logo=redis&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-blue?logo=docker&logoColor=white)
![Nginx](https://img.shields.io/badge/Nginx-Reverse%20Proxy-green?logo=nginx&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-CI%2FCD-black?logo=githubactions)

---

## ✨ Features

- ⚡ **Async Task Processing** — Image resize, Email sending, PDF generation offloaded to background workers
- 🔢 **Priority Queues** — Three named queues (`high`, `default`, `low`) with automatic task routing
- 🔄 **Exponential Backoff Retry** — Auto-retry with `retry_backoff=True`, `retry_jitter=True`, max 5 attempts
- 📊 **Real-time Monitoring** — Flower dashboard showing live worker status and task history
- 🌐 **REST API** — Django REST Framework with full Swagger UI documentation
- 🐋 **Docker Compose** — One command spins up all 6 services
- 🔀 **Nginx Reverse Proxy** — Single entry point on port 80, proxies to API and Flower
- 🤖 **GitHub Actions CI/CD** — Automated lint + test + SSH deploy to AWS EC2

---

## 🏗️ Architecture

```mermaid
flowchart LR
    Client["🌐 Client / Browser"]

    subgraph Nginx["🔀 Nginx :80"]
        NG["/ → api:8000\n/flower/ → flower:5555"]
    end

    subgraph API["⚙️ Django + DRF :8000"]
        EP1["POST /api/tasks/resize-image/"]
        EP2["POST /api/tasks/send-email/"]
        EP3["POST /api/tasks/generate-pdf/"]
        EP4["GET  /api/results/{task_id}/"]
    end

    subgraph Broker["🐇 RabbitMQ Broker"]
        QH["Queue: high"]
        QD["Queue: default"]
        QL["Queue: low"]
    end

    subgraph Workers["🔧 Celery Workers ×2"]
        W1["Worker 1"]
        W2["Worker 2"]
    end

    subgraph Backend["🔴 Redis Backend"]
        R["Results Store"]
    end

    Flower["🌸 Flower Monitor :5555"]

    Client --> Nginx
    Nginx --> API
    Nginx --> Flower
    EP1 --> QH
    EP2 --> QD
    EP3 --> QL
    QH & QD & QL --> W1
    QH & QD & QL --> W2
    W1 & W2 --> R
    API --> R
```

### How It Works (Request Lifecycle)

```
1. Client  →  POST /api/tasks/send-email/  (with JSON body)
2. Django validates input via DRF Serializer
3. Django calls send_email.apply_async() → publishes message to RabbitMQ
4. Django returns {"task_id": "abc-123", "status": "PENDING"}  ← instantly
5. Celery Worker picks up message from RabbitMQ queue
6. Worker executes task (resizes image / sends email / generates PDF)
7. Worker stores result in Redis
8. Client polls GET /api/results/abc-123/ → {"status": "SUCCESS", "result": {...}}
```

---

## 🚀 Quick Start

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed and running

### 1. Clone the repository
```bash
git clone https://github.com/YOUR-USERNAME/distributed-task-queue.git
cd distributed-task-queue
```

### 2. Configure environment
```bash
cp .env.example .env
# Edit .env if needed (defaults work for local development)
```

### 3. Start all services
```bash
docker compose up --build
```
> ⏳ First build takes ~3–5 minutes. Subsequent starts are instant.

### 4. Access the services

| Service | URL | Credentials |
|---|---|---|
| **Swagger API Docs** | http://localhost/api/docs/ | — |
| **Flower Monitor** | http://localhost:5555 | — |
| **RabbitMQ Dashboard** | http://localhost:15672 | guest / guest |
| **Django Admin** | http://localhost/admin/ | — |

---

## 📡 API Endpoints

### Submit Tasks

| Method | Endpoint | Queue | Description |
|---|---|---|---|
| `POST` | `/api/tasks/resize-image/` | `high` | Resize image using Pillow |
| `POST` | `/api/tasks/send-email/` | `default` | Send email (demo mode) |
| `POST` | `/api/tasks/generate-pdf/` | `low` | Generate PDF using ReportLab |
| `GET` | `/api/results/{task_id}/` | — | Fetch task result |
| `GET` | `/api/tasks/active/` | — | List active tasks |
| `GET` | `/api/tasks/pending/` | — | List queued tasks |
| `POST` | `/api/tasks/revoke/{task_id}/` | — | Soft-cancel a task |
| `POST` | `/api/tasks/abort/{task_id}/` | — | Hard-kill a running task |

### Example: Send Email Task

```bash
# 1. Submit the task
curl -X POST http://localhost/api/tasks/send-email/ \
  -H "Content-Type: application/json" \
  -d '{"to": "user@example.com", "subject": "Hello!", "body": "Sent via Celery.", "priority": 5}'

# Response:
# {"task_id": "ce1edf2f-ae6f-49ff-bfbf-7a492737d0ba", "status": "PENDING", "queue": "default"}

# 2. Check the result
curl http://localhost/api/results/ce1edf2f-ae6f-49ff-bfbf-7a492737d0ba/

# Response:
# {"task_id": "...", "status": "SUCCESS", "successful": true, "result": {...}, "date_done": "..."}
```

---

## 🔢 Priority Queues

| Queue | Task | Reason |
|---|---|---|
| `high` | `resize_image` | Latency-sensitive, CPU-bound |
| `default` | `send_email` | Normal throughput |
| `low` | `generate_pdf` | Background, can wait |

Workers consume from all queues: `-Q high,default,low`

---

## 🔄 Retry Logic

Each task is configured with exponential-backoff retry:

```python
@shared_task(
    autoretry_for=(Exception,),  # retry on any failure
    retry_backoff=True,          # 1s → 2s → 4s → 8s → 16s
    retry_jitter=True,           # random offset (avoids thundering herd)
    max_retries=5,               # give up after 5 attempts
)
```

---

## 🐋 Docker Services

| Service | Image | Port |
|---|---|---|
| `api` | Custom Dockerfile | 8000 |
| `worker` | Custom Dockerfile (×2 replicas) | — |
| `redis` | `redis:7-alpine` | 6379 |
| `rabbitmq` | `rabbitmq:3.12-management` | 5672, 15672 |
| `flower` | `mher/flower` | 5555 |
| `nginx` | `nginx:1.25-alpine` | **80** |

---

## 🤖 CI/CD Pipeline

```
Push to main branch
        │
        ▼
┌─────────────── CI Job ───────────────┐
│  1. Setup Python 3.11                │
│  2. Install dependencies             │
│  3. Django system check              │
│  4. Pylint (score ≥ 7)               │
│  5. Pytest                           │
└──────────────────────────────────────┘
        │ (if CI passes)
        ▼
┌─────────────── CD Job ───────────────┐
│  SSH into AWS EC2                    │
│  1. git pull origin main             │
│  2. docker compose up -d --build     │
│  3. python manage.py migrate         │
│  4. docker image prune -f            │
└──────────────────────────────────────┘
```

### Required GitHub Secrets

| Secret | Value |
|---|---|
| `EC2_HOST` | EC2 public IP or hostname |
| `EC2_USER` | `ubuntu` or `ec2-user` |
| `EC2_SSH_KEY` | Contents of `.pem` private key |
| `EC2_APP_DIR` | `/opt/distributed-task-queue` |

---

## 📁 Project Structure

```
distributed-task-queue/
├── taskqueue/                  # Django project config
│   ├── celery.py               # Celery app factory
│   ├── settings.py             # All settings incl. CELERY_* config
│   ├── urls.py                 # Root URL config + Swagger
│   └── wsgi.py                 # Gunicorn entry point
│
├── tasks/                      # Django app
│   ├── tasks.py                # resize_image, send_email, generate_pdf
│   ├── views.py                # DRF APIViews (8 endpoints)
│   ├── serializers.py          # Request/response validation
│   └── urls.py                 # Task URL patterns
│
├── nginx/
│   └── nginx.conf              # Reverse proxy config
│
├── .github/
│   └── workflows/
│       └── deploy.yml          # CI/CD pipeline
│
├── Dockerfile                  # Unified image for api + worker
├── docker-compose.yml          # All 6 services
├── requirements.txt
├── manage.py
└── .env.example
```

---

## 🛠️ Development Commands

```bash
# Start all services
docker compose up --build

# View logs
docker compose logs -f api
docker compose logs -f worker

# Stop all services
docker compose down

# Restart just the API
docker compose up -d --build api

# Run Django shell
docker compose exec api python manage.py shell
```

---

## 📝 Environment Variables

Copy `.env.example` to `.env` and configure:

```env
DJANGO_SECRET_KEY=your-secret-key
DJANGO_DEBUG=False
REDIS_HOST=redis
REDIS_PORT=6379
RABBITMQ_HOST=rabbitmq
RABBITMQ_PORT=5672
```

> **Email:** Currently in demo mode — emails are logged to worker stdout. To enable real sending, add SMTP credentials and update `tasks/tasks.py`.

---

## 📄 License

MIT License — feel free to use this project as a reference or starting point.
