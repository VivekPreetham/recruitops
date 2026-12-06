import hashlib
import json
import uuid
from collections.abc import Callable
from typing import TypeVar

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.db.models import IdempotencyKey

T = TypeVar("T", bound=BaseModel)


def request_hash(payload: dict) -> str:
    blob = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()


def replay_or_run(
    db: Session,
    *,
    organization_id: uuid.UUID,
    key: str | None,
    payload: dict,
    schema: type[T],
    run: Callable[[], T],
) -> T:
    if not key:
        return run()
    digest = request_hash(payload)
    existing = db.scalar(
        select(IdempotencyKey).where(
            IdempotencyKey.organization_id == organization_id,
            IdempotencyKey.key == key,
        )
    )
    if existing is not None:
        if existing.request_hash != digest:
            raise ConflictError("Idempotency-Key reused with a different request")
        return schema.model_validate(existing.response_body)

    result = run()
    db.add(
        IdempotencyKey(
            organization_id=organization_id,
            key=key,
            request_hash=digest,
            status_code=200,
            response_body=result.model_dump(mode="json"),
        )
    )
    db.commit()
    return result
