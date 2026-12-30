import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app import main
from app.config import settings
from app.core.exceptions import DownloadError
from app.models.domain import DownloadStatus
from app.models.orm import Download, Notification, WatchedDownload
from app.services import download_service, notification_service
from app.services.download_service import DownloadService


@pytest.fixture
def sessions(db_engine, monkeypatch):
    factory = async_sessionmaker(db_engine, expire_on_commit=False)
    monkeypatch.setattr(main, "AsyncSessionLocal", factory)
    monkeypatch.setattr(notification_service, "AsyncSessionLocal", factory)
    return factory


@pytest.fixture
def send(monkeypatch):
    """Capture the Discord payloads; nothing leaves the process."""
    mock = AsyncMock()
    monkeypatch.setattr(
        notification_service.notification_scheduler, "_send_discord", mock
    )
    monkeypatch.setattr(settings, "bot_notify_url", "http://bot.invalid/notify")
    return mock


@pytest.fixture
def enqueue(monkeypatch):
    mock = AsyncMock()
    monkeypatch.setattr(notification_service.download_queue, "enqueue", mock)
    return mock


@pytest.fixture
def debrid(monkeypatch):
    client = MagicMock(spec=["debrid_link", "name", "display_name"])
    client.name = client.display_name = "alldebrid"
    client.debrid_link = AsyncMock(
        return_value={"link": "https://cdn.invalid/e.mkv", "filename": "e.mkv"}
    )
    monkeypatch.setattr(download_service, "get_debrid_client", lambda: client)
    monkeypatch.setattr(
        download_service,
        "get_scraper",
        lambda _: SimpleNamespace(resolve_link=AsyncMock(return_value="https://p/e")),
    )
    return client


@pytest.fixture
def stream(monkeypatch):
    async def complete(self, download, url, filename):
        await self._set_status(download, DownloadStatus.COMPLETED)

    monkeypatch.setattr(DownloadService, "_stream_to_disk", complete)


def _episode(number: int, urls: list[str] | None = None):
    urls = [f"https://1fichier.com/?e{number}"] if urls is None else urls
    return SimpleNamespace(
        number=number,
        title=f"Épisode {number}",
        provider_links=[SimpleNamespace(provider="1fichier", urls=urls)],
    )


async def _check(sessions, monkeypatch, episodes, **options) -> None:
    """Run one watch check that finds `episodes` after a first known one."""
    notif = Notification(
        title="Show",
        url="https://source.invalid/show",
        source="wawacity",
        last_episode_count=1,
        auto_download=True,
        discord_notify=True,
    )
    for key, value in options.items():
        setattr(notif, key, value)
    async with sessions() as session:
        session.add(notif)
        await session.commit()

    scraper = SimpleNamespace(
        get_episodes=AsyncMock(return_value=[_episode(1), *episodes])
    )
    monkeypatch.setattr(notification_service, "get_scraper", lambda _: scraper)
    await notification_service.notification_scheduler._check_one(notif)


async def _download_ids(sessions) -> list[str]:
    async with sessions() as session:
        result = await session.execute(select(Download.id).order_by(Download.title))
        return list(result.scalars().all())


def _statuses(send) -> list[tuple[str, str]]:
    return [(c.args[0]["episode"], c.args[0]["status"]) for c in send.await_args_list]


async def test_no_message_when_enqueued_nor_while_running(
    sessions, send, enqueue, monkeypatch
) -> None:
    await _check(sessions, monkeypatch, [_episode(2)])
    [download_id] = await _download_ids(sessions)

    enqueue.assert_awaited_once_with(download_id)
    await notification_service.notification_scheduler.notify_download_result(
        download_id
    )
    send.assert_not_awaited()


async def test_success_is_sent_once_after_the_download(
    sessions, send, enqueue, debrid, stream, monkeypatch
) -> None:
    await _check(sessions, monkeypatch, [_episode(2)])
    [download_id] = await _download_ids(sessions)

    await main._run_download(download_id)
    await notification_service.notification_scheduler.notify_download_result(
        download_id
    )

    assert _statuses(send) == [("Épisode 2", "success")]
    assert send.await_args.args[0]["total"] == 2


async def test_failure_then_successful_retry(
    sessions, send, enqueue, debrid, stream, monkeypatch
) -> None:
    await _check(sessions, monkeypatch, [_episode(2)])
    [download_id] = await _download_ids(sessions)

    debrid.debrid_link.side_effect = DownloadError("boom")
    with pytest.raises(DownloadError):
        await main._run_download(download_id)
    debrid.debrid_link.side_effect = None
    async with sessions() as session:
        await DownloadService(session).retry(download_id)
    await main._run_download(download_id)

    assert _statuses(send) == [("Épisode 2", "failure"), ("Épisode 2", "success")]


async def test_messages_follow_the_order_downloads_end(
    sessions, send, enqueue, debrid, stream, monkeypatch
) -> None:
    await _check(sessions, monkeypatch, [_episode(2), _episode(3)])
    second, third = await _download_ids(sessions)

    await main._run_download(third)
    assert _statuses(send) == [("Épisode 3", "success")]
    await main._run_download(second)

    assert _statuses(send) == [("Épisode 3", "success"), ("Épisode 2", "success")]


@pytest.mark.parametrize("action", ["cancel", "delete"])
async def test_cancelled_or_deleted_download_is_silent(
    sessions, send, enqueue, monkeypatch, action
) -> None:
    await _check(sessions, monkeypatch, [_episode(2)])
    [download_id] = await _download_ids(sessions)

    async with sessions() as session:
        await getattr(DownloadService(session), action)(download_id)
    await notification_service.notification_scheduler.notify_download_result(
        download_id
    )

    send.assert_not_awaited()
    async with sessions() as session:
        assert await session.get(WatchedDownload, download_id) is None


async def test_interrupted_job_is_silent(
    sessions, send, enqueue, debrid, monkeypatch
) -> None:
    await _check(sessions, monkeypatch, [_episode(2)])
    [download_id] = await _download_ids(sessions)
    debrid.debrid_link.side_effect = asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await main._run_download(download_id)

    send.assert_not_awaited()


async def test_episode_without_link_is_a_failure(
    sessions, send, enqueue, monkeypatch
) -> None:
    await _check(sessions, monkeypatch, [_episode(2, urls=[])])

    enqueue.assert_not_awaited()
    assert _statuses(send) == [("Épisode 2", "failure")]


async def test_without_discord_notify_stays_silent(
    sessions, send, enqueue, debrid, stream, monkeypatch
) -> None:
    await _check(sessions, monkeypatch, [_episode(2)], discord_notify=False)
    [download_id] = await _download_ids(sessions)

    await main._run_download(download_id)

    send.assert_not_awaited()


async def test_without_auto_download_announces_detection(
    sessions, send, enqueue, monkeypatch
) -> None:
    await _check(sessions, monkeypatch, [_episode(2)], auto_download=False)

    enqueue.assert_not_awaited()
    send.assert_awaited_once()
    payload = send.await_args.args[0]
    assert payload["status"] == "detected"
    assert (payload["new_count"], payload["total"]) == (1, 2)
