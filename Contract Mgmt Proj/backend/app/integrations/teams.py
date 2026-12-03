"""Microsoft Teams notifier (MVP stub).

If TEAMS_WEBHOOK_URL is configured, posts a simple message card to an incoming webhook;
otherwise logs. Production: Graph API channel messages + adaptive cards with action buttons.
"""
import json
import logging
import urllib.request

from app.core.config import settings

log = logging.getLogger("clm.teams")


def channel_url_for(contract_reference: str) -> str:
    return f"{settings.teams_channel_base_url}/{contract_reference}"


def notify(title: str, text: str) -> None:
    if not settings.teams_webhook_url:
        log.info("[Teams stub] %s — %s", title, text)
        return
    body = json.dumps({"title": title, "text": text}).encode()
    req = urllib.request.Request(settings.teams_webhook_url, data=body, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=5)  # noqa: S310 - URL comes from trusted config
    except Exception as exc:  # never let a notification failure break a workflow transaction
        log.warning("Teams notification failed: %s", exc)
