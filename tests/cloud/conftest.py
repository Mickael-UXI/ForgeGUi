from __future__ import annotations

from collections.abc import Iterator

import pytest

from tests.cloud.platform import MISSING, Database, Platform, platform_running


@pytest.fixture(scope="session")
def shared() -> Iterator[Platform]:
    if MISSING:
        pytest.skip(f"not installed: {', '.join(MISSING)}")
    with platform_running() as running:
        yield running


@pytest.fixture
def platform(shared: Platform) -> Platform:
    """The same servers, without the people and things of the test before."""
    shared.db.sql(
        "truncate auth.users, storage.objects, public.moderation_log cascade; "
        "delete from public.app_limits; insert into public.app_limits default values"
    )
    fresh = Platform(shared.db, 0, 0)
    kept = ("db", "_rest", "_function", "url")
    vars(shared).update({k: v for k, v in vars(fresh).items() if k not in kept})
    return shared


@pytest.fixture
def db(platform: Platform) -> Database:
    return platform.db
