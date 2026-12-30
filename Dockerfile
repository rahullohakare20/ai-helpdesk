# Build the review screen; only the finished files go into the final image
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web ./
RUN npm run build

FROM python:3.13-slim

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

# Add app user
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "helpdesk.api.main:app", "--host", "0.0.0.0", "--port", "8000"]