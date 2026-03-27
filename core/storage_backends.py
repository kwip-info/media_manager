"""Cloud blob storage backends — GCS and S3 implementations.

These implement the same interface as Scoped's LocalBlobBackend so they
can be swapped in via BLOB_STORAGE_BACKEND env var.
"""

import io
import logging
import os

logger = logging.getLogger(__name__)


class GCSBlobBackend:
    """Google Cloud Storage blob backend."""

    def __init__(self, bucket_name, credentials_path=None):
        self.bucket_name = bucket_name
        self._bucket = None
        self._credentials_path = credentials_path

    def _get_bucket(self):
        if self._bucket is None:
            from google.cloud import storage as gcs_storage

            if self._credentials_path:
                client = gcs_storage.Client.from_service_account_json(
                    self._credentials_path
                )
            else:
                client = gcs_storage.Client()

            self._bucket = client.bucket(self.bucket_name)
        return self._bucket

    def store(self, blob_id, data, content_type="application/octet-stream"):
        bucket = self._get_bucket()
        blob = bucket.blob(blob_id)
        if isinstance(data, str):
            data = data.encode("utf-8")
        blob.upload_from_file(io.BytesIO(data), content_type=content_type)
        return blob_id

    def retrieve(self, blob_id):
        bucket = self._get_bucket()
        blob = bucket.blob(blob_id)
        if not blob.exists():
            return None
        return blob.download_as_bytes()

    def delete(self, blob_id):
        bucket = self._get_bucket()
        blob = bucket.blob(blob_id)
        if blob.exists():
            blob.delete()

    def exists(self, blob_id):
        bucket = self._get_bucket()
        return bucket.blob(blob_id).exists()


class S3BlobBackend:
    """AWS S3 blob backend."""

    def __init__(self, bucket_name, region=None):
        self.bucket_name = bucket_name
        self.region = region or os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
        self._client = None

    def _get_client(self):
        if self._client is None:
            import boto3
            self._client = boto3.client("s3", region_name=self.region)
        return self._client

    def store(self, blob_id, data, content_type="application/octet-stream"):
        client = self._get_client()
        if isinstance(data, str):
            data = data.encode("utf-8")
        client.put_object(
            Bucket=self.bucket_name,
            Key=blob_id,
            Body=data,
            ContentType=content_type,
        )
        return blob_id

    def retrieve(self, blob_id):
        client = self._get_client()
        try:
            response = client.get_object(Bucket=self.bucket_name, Key=blob_id)
            return response["Body"].read()
        except client.exceptions.NoSuchKey:
            return None

    def delete(self, blob_id):
        client = self._get_client()
        client.delete_object(Bucket=self.bucket_name, Key=blob_id)

    def exists(self, blob_id):
        client = self._get_client()
        try:
            client.head_object(Bucket=self.bucket_name, Key=blob_id)
            return True
        except Exception:
            return False


def get_blob_backend():
    """Factory — return the configured blob backend.

    Reads BLOB_STORAGE_BACKEND env var:
      - 'gcs' → GCSBlobBackend
      - 's3'  → S3BlobBackend
      - 'local' (default) → Scoped's LocalBlobBackend
    """
    from django.conf import settings

    backend_type = getattr(settings, "BLOB_STORAGE_BACKEND", "local")

    if backend_type == "gcs":
        bucket = getattr(settings, "GCS_BUCKET_NAME", "")
        creds = getattr(settings, "GCS_CREDENTIALS_PATH", "")
        if not bucket:
            raise ValueError("GCS_BUCKET_NAME must be set for GCS blob storage")
        return GCSBlobBackend(bucket, credentials_path=creds or None)

    elif backend_type == "s3":
        bucket = os.environ.get("S3_BUCKET_NAME", "")
        region = os.environ.get("AWS_DEFAULT_REGION")
        if not bucket:
            raise ValueError("S3_BUCKET_NAME must be set for S3 blob storage")
        return S3BlobBackend(bucket, region=region)

    else:
        from scoped.storage.blobs import LocalBlobBackend
        blob_dir = os.path.join(settings.MEDIA_ROOT, "blobs")
        os.makedirs(blob_dir, exist_ok=True)
        return LocalBlobBackend(root_dir=blob_dir)
