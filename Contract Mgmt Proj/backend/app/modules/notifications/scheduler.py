"""In-process scheduler for the MVP. Production: move to a dedicated worker (Celery beat /
Azure Functions timer / APScheduler with a DB job store) so it runs once per cluster, not per pod."""
import asyncio
import logging

from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.database import SessionLocal
from app.modules.notifications.service import scan_renewal_alerts

log = logging.getLogger("clm.scheduler")


def _run_scan_once() -> int:
    with SessionLocal() as db:
        return scan_renewal_alerts(db)


async def alert_loop() -> None:
    while True:
        try:
            await run_in_threadpool(_run_scan_once)
        except Exception as exc:  # keep the loop alive (e.g. DB not ready yet)
            log.warning("Alert scan failed: %s", exc)
        await asyncio.sleep(settings.alert_scan_interval_hours * 3600)
