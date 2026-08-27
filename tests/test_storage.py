import pytest

from storage.service import StorageService, get_storage

pytestmark = pytest.mark.unit


def test_local_backend_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "store"))
    from core.config import get_settings

    get_settings.cache_clear()
    svc = StorageService()
    assert not svc.is_s3

    key = svc.make_key("documents", 7, 3, ext="pdf")
    assert key.startswith("documents/7/3/") and key.endswith(".pdf")

    svc.put_bytes(key, b"hello world", "application/pdf")
    assert svc.exists(key)
    assert svc.get_bytes(key) == b"hello world"
    assert svc.public_url(key).endswith(key)

    svc.delete(key)
    assert not svc.exists(key)
    get_settings.cache_clear()


def test_make_key_is_unique():
    keys = {StorageService.make_key("models3d", 1, 2, 3, ext="glb") for _ in range(50)}
    assert len(keys) == 50


def test_get_storage_singleton():
    assert get_storage() is get_storage()
