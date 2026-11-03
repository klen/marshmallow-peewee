from __future__ import annotations

import pytest
from playhouse.db_url import connect

from .models import Role, User, proxy


@pytest.fixture
def db():
    database = connect("sqlite:///:memory:")
    yield database
    if not database.is_closed():
        database.close()


@pytest.fixture(autouse=True)
def _setup(db):
    proxy.initialize(db)
    db.create_tables([Role, User])
