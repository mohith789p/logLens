import uuid
from fastapi import Request

from app.core.logging import request_id_var


async def request_context_middleware(request: Request, call_next):
    token = request_id_var.set(request.headers.get("X-Request-ID") or str(uuid.uuid4())[:8])
    try:
        return await call_next(request)
    finally:
        request_id_var.reset(token)
