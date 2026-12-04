FROM python:3.12-slim

# Ghostscript e o motor de compressao usado pela biblioteca pdf-compressor.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ghostscript \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Nenhuma dependencia Python: o backend usa apenas a biblioteca padrao.
COPY server.py ./
COPY web ./web

ENV PYTHONUNBUFFERED=1 \
    PDF_MAX_MB=1024 \
    PDF_GS_TIMEOUT=900 \
    PDF_MAX_PAGES=0

# Usuario sem privilegios; /tmp guarda os PDFs em processamento.
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin app \
    && chown -R app:app /app
USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python3 -c "import urllib.request as u, json, sys; \
h = json.load(u.urlopen('http://127.0.0.1:8000/api/health', timeout=4)); \
sys.exit(0 if h.get('ghostscript') else 1)"

CMD ["python3", "server.py", "--host", "0.0.0.0", "--port", "8000"]
