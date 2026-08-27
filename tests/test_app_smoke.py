import pytest

pytestmark = pytest.mark.unit


def test_app_builds_with_expected_routes():
    from main import create_app

    app = create_app()
    paths = {r.path for r in app.routes if hasattr(r, "path")}

    # legacy RAG surface stays mounted during the migration (D10)
    assert "/api/v1/nlp/index/answer/{project_id}" in paths
    assert "/api/v1/data/upload/{project_id}" in paths
    assert "/api/v1/" in paths


def test_settings_singleton_is_cached():
    from core.config import get_settings

    assert get_settings() is get_settings()


def test_secrets_are_not_plain_strings():
    from pydantic import SecretStr

    from core.config import get_settings

    s = get_settings()
    assert isinstance(s.JWT_SECRET, SecretStr)
    assert "change-me" not in repr(s.JWT_SECRET)  # SecretStr masks in repr
