"""Object storage (spec §8, §12). S3/MinIO in prod; a local-filesystem backend
when no credentials are configured so dev + tests work offline.

3D models, floor plans, images and raw documents live here — never in Postgres.
"""
from __future__ import annotations

import mimetypes
import uuid
from pathlib import Path

from core.config import get_settings
from core.files import resolve_within, validate_storage_key
from core.logging import get_logger

log = get_logger("storage")


class StorageService:
    def __init__(self) -> None:
        s = get_settings()
        self.bucket = s.S3_BUCKET
        self.public_base = s.S3_PUBLIC_BASE_URL
        self.presign_ttl = s.S3_PRESIGN_EXPIRE_SECONDS
        self._s3 = None
        if s.S3_ACCESS_KEY and s.S3_SECRET_KEY:
            import boto3

            self._s3 = boto3.client(
                "s3",
                endpoint_url=s.S3_ENDPOINT_URL,
                region_name=s.S3_REGION,
                aws_access_key_id=s.S3_ACCESS_KEY.get_secret_value(),
                aws_secret_access_key=s.S3_SECRET_KEY.get_secret_value(),
            )
            try:
                self._s3.head_bucket(Bucket=self.bucket)
            except Exception:  # noqa: BLE001
                # Auto-create is a local/MinIO convenience. In production the
                # bucket is provisioned by infrastructure with its public-access
                # block already set, and the app's IAM role has no CreateBucket
                # permission (§39, §98).
                if get_settings().is_prod:
                    log.error("storage.bucket_missing", bucket=self.bucket)
                    raise
                try:
                    self._s3.create_bucket(Bucket=self.bucket)
                except Exception as exc:  # noqa: BLE001
                    log.warning("storage.bucket_setup_failed", error=str(exc))
        else:
            self._root = Path(s.LOCAL_STORAGE_DIR)
            if not self._root.is_absolute():
                self._root = Path(__file__).resolve().parent.parent / self._root
            self._root.mkdir(parents=True, exist_ok=True)
            log.info("storage.local_backend", path=str(self._root))

    # ── key helpers ─────────────────────────────────────────────
    @staticmethod
    def make_key(prefix: str, *parts: object, ext: str | None = None) -> str:
        stem = "/".join(str(p) for p in parts if p is not None)
        name = uuid.uuid4().hex
        key = f"{prefix.strip('/')}/{stem + '/' if stem else ''}{name}"
        return f"{key}.{ext.lstrip('.')}" if ext else key

    @property
    def is_s3(self) -> bool:
        return self._s3 is not None

    # ── operations ──────────────────────────────────────────────
    def put_bytes(self, key: str, data: bytes, content_type: str | None = None) -> str:
        key = validate_storage_key(key)
        content_type = content_type or mimetypes.guess_type(key)[0] or "application/octet-stream"
        if self._s3:
            self._s3.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                # Buckets are private (§39); server-side encryption at rest (§55).
                ServerSideEncryption="AES256",
            )
        else:
            path = resolve_within(self._root, key)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return key

    def get_bytes(self, key: str) -> bytes:
        key = validate_storage_key(key)
        if self._s3:
            return self._s3.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        return resolve_within(self._root, key).read_bytes()

    def exists(self, key: str) -> bool:
        try:
            key = validate_storage_key(key)
        except Exception:  # noqa: BLE001
            return False
        if self._s3:
            try:
                self._s3.head_object(Bucket=self.bucket, Key=key)
                return True
            except Exception:  # noqa: BLE001
                return False
        try:
            return resolve_within(self._root, key).exists()
        except Exception:  # noqa: BLE001
            return False

    def delete(self, key: str) -> None:
        key = validate_storage_key(key)
        if self._s3:
            self._s3.delete_object(Bucket=self.bucket, Key=key)
        else:
            resolve_within(self._root, key).unlink(missing_ok=True)

    def presigned_put_url(self, key: str, content_type: str) -> str:
        """Short-lived, single-object, single-method upload URL (§39–40).

        The content type is bound into the signature, so the URL cannot be
        reused to upload something else. Expiry comes from
        ``S3_PRESIGN_EXPIRE_SECONDS`` — permanent links to private objects are
        never issued.
        """
        key = validate_storage_key(key)
        if self._s3:
            return self._s3.generate_presigned_url(
                "put_object",
                Params={"Bucket": self.bucket, "Key": key, "ContentType": content_type},
                ExpiresIn=self.presign_ttl,
            )
        # local backend: no real presign; return an app path the client PUTs to
        return f"/api/v1/_local-storage/{key}"

    def public_url(self, key: str) -> str:
        """Read URL for an object.

        With ``S3_PUBLIC_BASE_URL`` set this returns a CDN path, which is only
        appropriate for content meant to be public. Otherwise it is a
        short-lived presigned GET — the bucket itself stays private (§39–40).
        """
        key = validate_storage_key(key)
        if self.public_base:
            return f"{self.public_base.rstrip('/')}/{key}"
        if self._s3:
            return self._s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": key},
                ExpiresIn=self.presign_ttl,
            )
        return f"/api/v1/_local-storage/{key}"


_singleton: StorageService | None = None


def get_storage() -> StorageService:
    global _singleton
    if _singleton is None:
        _singleton = StorageService()
    return _singleton
