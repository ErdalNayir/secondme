# SecondMe server image.
# corewishlib is a sibling project, passed in as a named build context:
#   docker build --build-context corewishlib=../corewishlib_python -t secondme .
# (docker compose does this for you — see docker-compose.yml)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY --from=corewishlib pyproject.toml README.md /opt/corewishlib/
COPY --from=corewishlib corewishlib /opt/corewishlib/corewishlib
RUN pip install "/opt/corewishlib[fastapi,database,migrations,ai,ai-openai,auth,crypto]"

COPY pyproject.toml README.md main.py ./
COPY src ./src
RUN pip install ".[postgres]"

RUN useradd --create-home --uid 10001 secondme && mkdir -p /data && chown secondme /data
USER secondme

ENV SECONDME_HOME=/data \
    DEPLOYMENT=server \
    HOST=0.0.0.0 \
    PORT=8765
EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8765/health').status==200 else 1)"

# --proxy-headers: correct client IP / https scheme behind an ingress or reverse proxy.
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
