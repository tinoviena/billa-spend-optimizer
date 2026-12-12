from functools import lru_cache

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.db.repository import SqlAlchemyRepository


@lru_cache(maxsize=8)
def _repository_for_url(database_url: str, create_schema: bool) -> SqlAlchemyRepository:
    return SqlAlchemyRepository(database_url, create_schema=create_schema)


def get_repository(settings: Settings = Depends(get_settings)) -> SqlAlchemyRepository:
    return _repository_for_url(
        settings.database_url,
        settings.app_env != "production",
    )
