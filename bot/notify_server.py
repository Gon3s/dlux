import logging
import os
from hmac import compare_digest

import discord
from aiohttp import web

logger = logging.getLogger(__name__)

PORT = int(os.getenv("BOT_NOTIFY_PORT", "8766"))


async def _handle_notify(request: web.Request) -> web.Response:
    api_token = os.getenv("API_TOKEN", "")
    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if (
        not api_token
        or scheme.lower() != "bearer"
        or not compare_digest(token, api_token)
    ):
        return web.json_response({"error": "unauthorized"}, status=401)

    try:
        data = await request.json()
    except Exception:
        return web.json_response({"error": "invalid JSON"}, status=400)

    title = data.get("title", "Série inconnue")
    url = data.get("url", "")
    app_url = data.get("app_url", "")
    new_count = data.get("new_count", 0)
    total = data.get("total", 0)
    poster_url = data.get("poster_url")

    bot: discord.Client = request.app["bot"]

    # Lu à la demande pour être sûr que load_dotenv a été appelé avant
    channel_id = int(os.getenv("DISCORD_CHANNEL_ID", "0"))
    channel = bot.get_channel(channel_id)
    if channel is None:
        logger.warning("DISCORD_CHANNEL_ID %d not found or bot not ready", channel_id)
        return web.json_response({"error": "channel not found"}, status=503)

    # Par défaut (statut « detected ») : détection sans téléchargement automatique
    heading = (
        "Épisodes détectés, non téléchargés"
        if new_count > 1
        else "Épisode détecté, non téléchargé"
    )
    kwargs: dict = {
        "title": f"{heading} — {title}",
        "description": (
            f"**{new_count}** nouvel(s) épisode(s) détecté(s), "
            f"non téléchargé(s) ({total} au total)"
        ),
        "color": 0xA7D129,
    }
    status = data.get("status")
    episode = data.get("episode", "")
    if status == "success":
        kwargs["title"] = f"Épisode téléchargé — {title}"
        kwargs["description"] = f"**{episode}** est disponible ({total} au total)"
    elif status == "failure":
        kwargs["title"] = f"Échec du téléchargement — {title}"
        kwargs["description"] = f"**{episode}** n'a pas pu être téléchargé"
        kwargs["color"] = 0xE5484D
    if url:
        kwargs["url"] = url

    embed = discord.Embed(**kwargs)
    if poster_url:
        embed.set_thumbnail(url=poster_url)

    view = None
    if url or app_url:
        view = discord.ui.View()
        if url:
            view.add_item(
                discord.ui.Button(
                    label="Voir la série", url=url, style=discord.ButtonStyle.link
                )
            )
        if app_url:
            view.add_item(
                discord.ui.Button(
                    label="Télécharger dans l'app",
                    url=app_url,
                    style=discord.ButtonStyle.link,
                )
            )

    await channel.send(embed=embed, view=view)
    return web.json_response({"ok": True})


def create_notify_app(bot: discord.Client) -> web.Application:
    app = web.Application()
    app["bot"] = bot
    app.router.add_post("/notify", _handle_notify)
    return app


async def start_notify_server(bot: discord.Client) -> web.AppRunner:
    app = create_notify_app(bot)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logger.info("Notify server listening on port %d", PORT)
    return runner
