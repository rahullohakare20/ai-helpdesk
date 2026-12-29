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

# Add app user
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "helpdesk.api.main:app", "--host", "0.0.0.0", "--port", "8000"]