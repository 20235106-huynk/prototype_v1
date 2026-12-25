"""Kho file S3: thời gian chờ, số lần thử và cách nhận ra file chưa có."""

import pytest
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.storage import S3StorageProvider, is_missing_key


@pytest.mark.parametrize("config", [None, Config(signature_version="s3v4")])
async def test_s3_clients_have_short_timeouts(config: Config | None):
    provider = S3StorageProvider()
    async with provider._session.client(**provider._client_kwargs(), config=config) as client:
        used = client.meta.config

    assert (used.connect_timeout, used.read_timeout) == (5, 30)
    assert (used.retries["mode"], used.retries["total_max_attempts"]) == ("standard", 3)


@pytest.mark.parametrize(
    ("code", "missing"),
    [
        ("NoSuchKey", True),
        ("404", True),
        ("NoSuchBucket", False),
        ("AccessDenied", False),
        ("SlowDown", False),
    ],
)
def test_only_a_missing_key_counts_as_missing(code: str, missing: bool):
    assert is_missing_key(ClientError({"Error": {"Code": code}}, "GetObject")) is missing
