"""CLI entry point for puppy data collection."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import threading

from dotenv import load_dotenv

from puppy_data.config import configure_logging
from puppy_data.processor import process_data
from puppy_data.scraper import run_scraper

logger = logging.getLogger(__name__)

# Cooperative shutdown for SIGTERM / SIGINT (set by signal handlers).
_shutdown = threading.Event()
_shutdown_signum: int | None = None

BANNER = r"""⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⢀⣤⣄⣀⠀⡀⢀⣴⣾⠿⠿⠛⠛⠛⠛⠳⢶⣄⡀⠀⠀⠀⢀⠀⠀⠀
⢀⣾⠛⠙⠻⠶⠷⠞⠛⠉⠀⠀⠀⠀⠀⠀⠀⠈⠙⠳⣤⠴⠶⠺⣦⠀⠀
⢸⡏⠀⢀⡀⢀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢠⡀⣤⡀⠈⠃⠀
⠻⠀⣠⡿⣧⡞⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢻⡾⢷⣦⡀⡗
⢟⣴⠋⢠⣾⠁⠀⠀⠀⣀⣀⡀⠀⠀⠀⠀⠀⣠⣀⡀⠀⢸⠇⠀⠈⠙⠛
⠈⠉⠀⠈⡿⠀⠀⠀⣴⠿⠛⠁⠀⢀⣀⣀⠀⠉⠻⣷⡄⣸⠀⠀⠀⠀⠀
⠀⣠⡴⠾⣿⡀⢠⡄⠀⠀⠀⠀⢸⣿⣿⣿⡿⠀⠀⠀⢾⡿⠶⠶⢤⡄⠀
⠼⠻⡄⣦⡈⠳⣾⡅⠀⠀⠀⠀⠀⠈⣹⡏⠀⠀⠀⠀⢨⡇⠀⣰⡄⠹⠀
⠀⠀⠻⠿⠟⠛⠋⠻⣦⣄⣀⣠⣠⣴⠟⢷⣤⣀⣠⡤⠿⠵⠶⠟⠷⠞⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠉⠉⠛⠋⠛⠿⠒⠚⠛⠛⠉⠁⠀⠀⠀⠀⠀⠀⠀
"""

# because python is not compiled, we need to build the parser at runtime
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Scrape and clean puppy listings.")
    parser.add_argument(
        "headless_legacy",
        nargs="?",
        default=None,
        help="Legacy positional: false/0/no/n/play for a visible browser",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Run the browser in headed (visible) mode",
    )
    parser.add_argument(
        "--export",
        choices=("csv", "xlsx", "both"),
        default="csv",
        help="Export format for cleaned data (default: csv)",
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="Database URL (overrides DATABASE_URL env). Default: local SQLite.",
    )
    return parser


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    return build_parser().parse_args(argv)


def resolve_export_formats(export: str) -> set[str]:
    if export == "both":
        return {"csv", "xlsx"}
    return {export}


def resolve_headless(args: argparse.Namespace) -> bool:
    if args.headed:
        return False
    if args.headless_legacy is not None:
        arg = args.headless_legacy.lower()
        if arg in ("false", "0", "no", "n", "play"):
            return False
    return True


def _install_signal_handlers() -> None:
    """Request cooperative shutdown on SIGTERM / SIGINT."""

    def _handle(signum: int, _frame) -> None:
        global _shutdown_signum
        if _shutdown.is_set():
            return
        _shutdown_signum = signum
        name = signal.Signals(signum).name
        logger.warning("Received %s; shutting down gracefully...", name)
        _shutdown.set()

    signal.signal(signal.SIGTERM, _handle)
    signal.signal(signal.SIGINT, _handle)


def _shutdown_exit_code() -> int:
    """Unix convention: 128 + signal number."""
    signum = _shutdown_signum if _shutdown_signum is not None else signal.SIGTERM
    return 128 + signum


def main(argv: list[str] | None = None) -> int:
    global _shutdown_signum
    _shutdown.clear()
    _shutdown_signum = None

    load_dotenv()
    configure_logging()
    _install_signal_handlers()

    args = parse_args(argv)
    headless = resolve_headless(args)
    export_formats = resolve_export_formats(args.export)

    print("Welcome to Puppy Data Collection!")
    print(BANNER)
    print("--- Processing Puppies (this will take ~2 min) ---")

    try:
        run_scraper(headless=headless, stop_event=_shutdown)
        if _shutdown.is_set():
            logger.info("Stopped during scraping.")
            return _shutdown_exit_code()
        logger.info("Scraping complete")

        logger.info("Processing and cleaning data...")
        success = process_data(
            export_formats=export_formats,
            database_url=args.database_url,
        )
        if _shutdown.is_set():
            logger.info("Stopped during processing.")
            return _shutdown_exit_code()
        if not success:
            logger.error("Processing failed.")
            return 1

        logger.info("Processing complete!")
        logger.info("Data ingestion completed successfully!")
        return 0
    except KeyboardInterrupt:
        _shutdown.set()
        logger.warning("Interrupted; shutting down.")
        return 128 + signal.SIGINT
    except (OSError, ValueError, RuntimeError) as e:
        if _shutdown.is_set():
            logger.info("Stopped after signal.")
            return _shutdown_exit_code()
        logger.error("Error during execution: %s", e)
        return 1
    except Exception as e:
        # Ctrl+C during Playwright often surfaces as TargetClosedError, not KeyboardInterrupt.
        if _shutdown.is_set():
            logger.info("Stopped during scraping (%s).", type(e).__name__)
            return _shutdown_exit_code()
        logger.exception("Unexpected error during execution")
        return 1


if __name__ == "__main__":
    sys.exit(main())
