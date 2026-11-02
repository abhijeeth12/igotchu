from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .settings import settings

engine = create_engine(settings.database_url, pool_size=5)
SessionLocal = sessionmaker(engine)


def get_session():
    with SessionLocal() as s:
        yield s
