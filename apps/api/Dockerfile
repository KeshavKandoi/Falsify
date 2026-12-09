FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY falsify ./falsify
COPY apps/__init__.py ./apps/__init__.py
COPY apps/api ./apps/api
COPY docs/demo ./docs/demo
COPY benchmarks ./benchmarks
RUN uv sync --locked --no-dev --extra web && mkdir /data && chown 65534 /data
ENV FALSIFY_WEB_MODE=recorded FALSIFY_WEB_FIXTURES=0 FALSIFY_WEB_DATA=/data
USER 65534
EXPOSE 8000
HEALTHCHECK CMD /app/.venv/bin/python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=3)"
CMD ["/app/.venv/bin/uvicorn", "apps.api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
