import argparse
import asyncio
import sys

from agents.telegram_agent import TelegramNotificationAgent
from orchestrator import PlacementOrchestrator
from scheduler import start_scheduler
from services.database import DatabaseService
from sources import get_enabled_platform_sources, get_mnc_source
from utils.logger import get_logger

logger = get_logger("main")


async def test_telegram() -> int:
    agent = TelegramNotificationAgent()
    ok = await agent.test_connection()
    print("Telegram connection:", "OK" if ok else "FAILED (check TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL_ID)")
    return 0 if ok else 1


def test_database() -> int:
    db = DatabaseService()
    ok = db.ping()
    print("MongoDB Atlas connection:", "OK" if ok else "FAILED (check MONGODB_URI)")
    return 0 if ok else 1


async def test_sources() -> int:
    sources = get_enabled_platform_sources() + [get_mnc_source()]
    results = await asyncio.gather(*(s.health_check() for s in sources), return_exceptions=True)
    all_ok = True
    for src, res in zip(sources, results):
        ok = res is True
        if not ok:
            all_ok = False
        print(f"Source [{src.name:16s}]: {'OK' if ok else 'UNAVAILABLE'}")
    return 0 if all_ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Placement AI - Autonomous Multi-Agent Job Recommendation System")
    parser.add_argument("--test-telegram", action="store_true", help="Test Telegram Bot API connectivity")
    parser.add_argument("--test-database", action="store_true", help="Test MongoDB Atlas connectivity")
    parser.add_argument("--test-sources", action="store_true", help="Test job discovery source endpoints")
    parser.add_argument("--dry-run", action="store_true", help="Run full pipeline without sending Telegram messages")
    parser.add_argument("--discover", action="store_true", help="Discover and verify jobs without sending Telegram messages")
    parser.add_argument("--send", action="store_true", help="Run full pipeline and send top 3-4 jobs to Telegram")
    parser.add_argument("--schedule", action="store_true", help="Start daily APScheduler (08:00, 14:00, 19:00 IST)")
    parser.add_argument("--run-type", default="manual", choices=["morning", "afternoon", "evening", "manual"], help="Execution type")

    args = parser.parse_args()

    if args.test_telegram:
        return asyncio.run(test_telegram())
    if args.test_database:
        return test_database()
    if args.test_sources:
        return asyncio.run(test_sources())
    if args.schedule:
        start_scheduler()
        return 0

    orchestrator = PlacementOrchestrator()
    if args.dry_run:
        summary = asyncio.run(orchestrator.run_pipeline(run_type=args.run_type, dry_run=True, send_notifications=True))
        print(f"Dry-run completed: {summary.model_dump(mode='json')}")
        return 0
    if args.discover:
        summary = asyncio.run(orchestrator.run_pipeline(run_type=args.run_type, dry_run=True, send_notifications=False))
        print(f"Discovery completed: {summary.model_dump(mode='json')}")
        return 0
    if args.send:
        summary = asyncio.run(orchestrator.run_pipeline(run_type=args.run_type, dry_run=False, send_notifications=True))
        print(f"Send run completed: {summary.model_dump(mode='json')}")
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
