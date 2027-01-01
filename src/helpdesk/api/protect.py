"""Protections that apply to every request."""

from fastapi import Request
from fastapi.responses import JSONResponse

from helpdesk.config import get_settings

MAX_BYTES = 40_000  # the largest real message is far smaller
DOCS = ("/docs", "/redoc", "/openapi.json")
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",  # nobody may show our screens inside their page
    "Referrer-Policy": "no-referrer",
}
# only our own scripts and styles may run
CSP = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"


async def protect(request: Request, call_next):
    path = request.url.path
    if path.startswith(DOCS) and not get_settings().api_docs:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    if request.method == "POST":
        length = request.headers.get("content-length")
        if length is None or not length.isdigit():
            return JSONResponse({"detail": "Length required"}, status_code=411)
        if int(length) > MAX_BYTES:
            return JSONResponse({"detail": "Request too large"}, status_code=413)
    response = await call_next(request)
    response.headers.update(HEADERS)
    if not path.startswith(DOCS):  # the docs page loads scripts from elsewhere
        response.headers["Content-Security-Policy"] = CSP
    return response
