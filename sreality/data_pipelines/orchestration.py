"""
Pipeline orchestration: runs the full data pipeline end-to-end.

Steps:
    1. Scrape  — scrapy crawl sreality
    2. Silver  — python -m sreality.silver
    3. Gold    — python -m sreality.gold

Run from the project root:
    python -m sreality.data_pipelines.orchestration
"""
import logging
import subprocess
import sys

logger = logging.getLogger(__name__)


def run_pipeline() -> None:
    steps = [
        (["scrapy", "crawl", "sreality"], "Scraping"),
        ([sys.executable, "-m", "sreality.data_pipelines.silver"], "Silver transform"),
        ([sys.executable, "-m", "sreality.data_pipelines.gold"], "Gold transform"),
    ]
    for cmd, label in steps:
        logger.info("Starting: %s", label)
        subprocess.run(cmd, check=True)
        logger.info("Done: %s", label)
    logger.info("Pipeline complete.")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    run_pipeline()
