"""
Hourly pipeline scheduler.

Runs the full scrape → silver → gold pipeline immediately on start,
then repeats every hour. Each run is guarded so a crash does not
stop the scheduler.

Run from project root:
    python -m sreality.scheduler
"""

import logging
import time

from apscheduler.schedulers.blocking import BlockingScheduler
from sreality.data_pipelines.orchestration import run_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def _run() -> None:
    logger.info("Pipeline run starting")
    try:
        run_pipeline()
        logger.info("Pipeline run complete")
    except Exception as exc:
        logger.error("Pipeline run failed: %s", exc, exc_info=True)


if __name__ == "__main__":
    # Brief startup delay so the DB container is ready before the first scrape
    logger.info("Scheduler starting — initial run in 30 s, then every 1 h")
    time.sleep(30)

    _run()

    scheduler = BlockingScheduler()
    scheduler.add_job(
        _run,
        "interval",
        hours=1,
        id="hourly_pipeline",
        max_instances=1,
        misfire_grace_time=300,
    )
    scheduler.start()
