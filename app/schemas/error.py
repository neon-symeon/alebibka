from pydantic import BaseModel


class ErrorDetail(BaseModel):
    """FastAPI's error shape: {"detail": "..."}; documents errors in OpenAPI."""

    detail: str
