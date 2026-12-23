"""Database engine and per-request session."""

from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine
from sqlmodel import Session, create_engine

from app.config import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(
        get_settings().sqlalchemy_url,
        # Neon closes idle connections, so check each one before using it.
        pool_pre_ping=True,
        # Neon's pooled address can hand each transaction to a different connection.
        connect_args={"prepare_threshold": None},
    )


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
