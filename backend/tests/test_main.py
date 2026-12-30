from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from app import main
from app.models.domain import DownloadStatus
from app.models.orm import Download


class TestAppStartup:
    async def test_docs_available(self, client):
        response = await client.get("/docs")
        assert response.status_code == 200

    async def test_openapi_schema(self, client):
        response = await client.get("/openapi.json")
        assert response.status_code == 200
        data = response.json()
        assert data["info"]["title"] == "dl_discord_bot API"
        assert data["info"]["version"] == main._VERSION

    async def test_unknown_route_returns_404(self, client):
        response = await client.get("/api/v1/nonexistent")
        assert response.status_code == 404


class TestResumePendingDownloads:
    @pytest.fixture
    def enqueue(self, db_engine, monkeypatch):
        monkeypatch.setattr(
            main,
            "AsyncSessionLocal",
            async_sessionmaker(db_engine, expire_on_commit=False),
        )
        mock = AsyncMock()
        monkeypatch.setattr(main.download_queue, "enqueue", mock)
        return mock

    @pytest.mark.parametrize(
        "status",
        [
            DownloadStatus.QUEUED,
            DownloadStatus.SCRAPING,
            DownloadStatus.RESOLVING,
            DownloadStatus.DEBRIDING,
            DownloadStatus.DOWNLOADING,
        ],
    )
    async def test_unfinished_download_is_requeued(self, db_session, enqueue, status):
        download = Download(
            title="Film",
            source_url="https://example.com/film",
            media_type="films",
            status=status,
            progress_pct=42.0,
            speed_mbps=3.5,
        )
        db_session.add(download)
        await db_session.commit()

        await main._resume_pending_downloads()

        await db_session.refresh(download)
        assert download.status == DownloadStatus.QUEUED
        enqueue.assert_awaited_once_with(download.id)
        if status != DownloadStatus.QUEUED:
            assert download.progress_pct == 0.0
            assert download.speed_mbps is None

    @pytest.mark.parametrize(
        "status",
        [
            DownloadStatus.COMPLETED,
            DownloadStatus.ERROR,
            DownloadStatus.CANCELLED,
            DownloadStatus.READY_FOR_CLIENT,
        ],
    )
    async def test_finished_download_is_left_alone(self, db_session, enqueue, status):
        download = Download(
            title="Film",
            source_url="https://example.com/film",
            media_type="films",
            status=status,
        )
        db_session.add(download)
        await db_session.commit()

        await main._resume_pending_downloads()

        await db_session.refresh(download)
        assert download.status == status
        enqueue.assert_not_awaited()
