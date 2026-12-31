# Build the review screen; only the finished files go into the final image
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web ./
RUN npm run build

FROM python:3.13-slim

# Links the published package to this repository, which lets CI push it
LABEL org.opencontainers.image.source="https://github.com/rahullohakare20/ai-helpdesk"

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Dependencies
COPY pyproject.toml .
RUN python -c "import tomllib; print('\n'.join(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']))" > requirements.txt \
    && pip install --no-cache-dir -r requirements.txt

# Code
COPY src ./src
COPY prompts ./prompts
RUN pip install --no-cache-dir --no-deps .
COPY --from=web /web/dist ./web/dist

# Never run as root. The app user owns only the model folder.
RUN useradd --create-home appuser && mkdir models && chown appuser models
USER appuser

# Download the search models while building, so a new container starts quickly
# and does not depend on another website being up
ENV FASTEMBED_CACHE_PATH=/app/models
RUN python -c "from fastembed import TextEmbedding; from helpdesk.retrieval.semantic import MODEL_NAME; from helpdesk.retrieval.rerank import load_reranker; TextEmbedding(MODEL_NAME); load_reranker()"
ENV HF_HUB_OFFLINE=1

# Files the app reads while running (help articles change more often than code)
COPY migrations ./migrations
COPY knowledge ./knowledge
COPY data ./data

EXPOSE 8000
CMD ["uvicorn", "helpdesk.api.main:app", "--host", "0.0.0.0", "--port", "8000"]