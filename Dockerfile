# ── Base image ────────────────────────────────────────────────────────────
FROM python:3.11-slim

WORKDIR /app

# System deps:
#   libjpeg-dev + zlib1g-dev + libpng-dev → Pillow (image resize)
#   gcc                                   → C extensions
RUN apt-get update && apt-get install -y --no-install-recommends \
        libjpeg-dev \
        zlib1g-dev \
        libpng-dev \
        gcc \
        procps \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first (leverages Docker layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project source
COPY . .

EXPOSE 8000

# Default command: run Django via Gunicorn (4 sync workers)
CMD ["gunicorn", "taskqueue.wsgi:application", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "4", \
     "--timeout", "120", \
     "--access-logfile", "-"]
