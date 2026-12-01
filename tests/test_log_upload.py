import asyncio
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from starlette.datastructures import UploadFile

from app.logs import routes


MAX_SIZE = 5 * 1024 * 1024


def setup_mocks(monkeypatch):
    monkeypatch.setattr(
        routes,
        "analyze_log_file",
        lambda text: {"total_lines": 1},
    )

    monkeypatch.setattr(
        routes,
        "llm_client",
        SimpleNamespace(
            chat=AsyncMock(return_value="Test AI analysis")
        ),
    )


def test_upload_below_limit(monkeypatch):
    setup_mocks(monkeypatch)

    file = UploadFile(
        filename="sample.log",
        file=BytesIO(b"Sample log data\n"),
    )

    result = asyncio.run(
        routes.analyze_log(file, current_user=object())
    )

    assert result["report"]["total_lines"] == 1
    assert result["ai_analysis"] == "Test AI analysis"
    assert file.file.closed


def test_upload_exactly_at_limit(monkeypatch):
    setup_mocks(monkeypatch)

    file = UploadFile(
        filename="sample.log",
        file=BytesIO(b"x" * MAX_SIZE),
    )

    result = asyncio.run(
        routes.analyze_log(file, current_user=object())
    )

    assert result["report"]["total_lines"] == 1
    assert file.file.closed


def test_upload_above_limit(monkeypatch):
    file = UploadFile(
        filename="large.log",
        file=BytesIO(b"x" * (MAX_SIZE + 1)),
    )

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            routes.analyze_log(file, current_user=object())
        )

    assert exc.value.status_code == 413
    assert file.file.closed


def test_invalid_extension_closes_file():
    file = UploadFile(
        filename="sample.exe",
        file=BytesIO(b"Sample data"),
    )

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            routes.analyze_log(file, current_user=object())
        )

    assert exc.value.status_code == 400
    assert file.file.closed
