import asyncio
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from config.settings import get_settings
from orchestrator import PlacementOrchestrator
from utils.logger import get_logger

logger = get_logger("scheduler")


def _parse_hhmm(time_str: str) -> tuple[int, int]:
    parts = time_str.strip().split(":")
    return int(parts[0]), int(parts[1])


def _run_job(run_type: str) -> None:
    orchestrator = PlacementOrchestrator()
    asyncio.run(orchestrator.run_pipeline(run_type=run_type, dry_run=False, send_notifications=True))


def start_scheduler() -> None:
    settings = get_settings()
    tz = settings.TIMEZONE
    scheduler = BlockingScheduler(timezone=tz)

    m_hr, m_min = _parse_hhmm(settings.MORNING_RUN_TIME)
    a_hr, a_min = _parse_hhmm(settings.AFTERNOON_RUN_TIME)
    e_hr, e_min = _parse_hhmm(settings.EVENING_RUN_TIME)

    scheduler.add_job(_run_job, CronTrigger(hour=m_hr, minute=m_min, timezone=tz), args=["morning"], id="morning_run")
    scheduler.add_job(_run_job, CronTrigger(hour=a_hr, minute=a_min, timezone=tz), args=["afternoon"], id="afternoon_run")
    scheduler.add_job(_run_job, CronTrigger(hour=e_hr, minute=e_min, timezone=tz), args=["evening"], id="evening_run")

    logger.info(
        f"Scheduler started ({tz}): Morning={settings.MORNING_RUN_TIME}, "
        f"Afternoon={settings.AFTERNOON_RUN_TIME}, Evening={settings.EVENING_RUN_TIME}"
    )
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped.")
