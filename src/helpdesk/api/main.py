from fastapi import FastAPI

app = FastAPI(title="AI Helpdesk")

@app.get("/health")
def health() -> dict[str, str]:
    """Is the process alive? This request does not touch the database.
    Because, otherwise it will wake up neon and we will end up with free quota exhaustion.
    """
    return {"status": "ok"}