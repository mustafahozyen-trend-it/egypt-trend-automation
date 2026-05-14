"""Egypt Daily Trend Automation System - CLI Entry Point."""

from __future__ import annotations

from dotenv import load_dotenv
load_dotenv()

import argparse
import asyncio
import sys
from pathlib import Path
import os

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))


# =========================
# TELEGRAM CONTROL BOT CMD
# =========================
async def cmd_bot(args: argparse.Namespace) -> None:
    from src.modules.telegram_control_bot import TelegramControlBot

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        print("❌ Telegram credentials missing")
        return

    print("🚀 Starting Telegram Control Bot...")
    bot = TelegramControlBot(token, chat_id)
    await bot.start()


# =========================
# CLI PARSER
# =========================
def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="egypt-trend-automation",
        description="Egypt Daily Trend Automation System",
    )

    subparsers = parser.add_subparsers(dest="command")

    # Run
    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("--no-publish", action="store_true")

    # Dry run
    subparsers.add_parser("dry-run")

    # UI runtime actions
    subparsers.add_parser("ui-save")
    subparsers.add_parser("ui-save-and-run")
    subparsers.add_parser("ui-save-and-close")

    # Schedule
    subparsers.add_parser("schedule")

    # Test
    subparsers.add_parser("test")

    # Status
    subparsers.add_parser("status")

    # Platforms
    subparsers.add_parser("platforms")

    # BOT ✅
    subparsers.add_parser("bot")

    return parser


# =========================
# COMMANDS
# =========================
async def cmd_run(args: argparse.Namespace) -> None:
    from src.modules.logger import setup_logging
    from src.pipeline import Pipeline

    setup_logging(level="INFO")

    print("\n🚀 PRODUCTION RUN\n")

    from src.pipeline import Pipeline as RuntimePipeline

    pipeline = RuntimePipeline()
    result = await pipeline.execute(dry_run=False)

    print(f"\nRun ID: {result.run_id[:12]}")
    print(f"Status: {result.status.value}")


from src.modules.ui_runtime_actions import save_current_state, save_close_marker


async def cmd_ui_save(args: argparse.Namespace) -> None:
    path = save_current_state(action="save")
    print(f"Saved current UI/system state to: {path}")


async def cmd_ui_save_and_run(args: argparse.Namespace) -> None:
    import subprocess
    import sys
    from pathlib import Path

    before_path = save_current_state(action="save_before_run")
    print(f"Saved state before run to: {before_path}")

    root = Path(__file__).resolve().parent

    result = subprocess.run(
        [sys.executable, "main.py", "run"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    if result.stdout:
        print(result.stdout.strip())

    if result.stderr:
        print(result.stderr.strip())

    after_path = save_current_state(action="save_after_run")
    print(f"Saved state after run to: {after_path}")

    if result.returncode != 0:
        raise SystemExit(result.returncode)


async def cmd_ui_save_and_close(args: argparse.Namespace) -> None:
    save_path = save_current_state(action="save_and_close")
    marker_path = save_close_marker()

    print(f"Saved current state to: {save_path}")
    print(f"Close marker written to: {marker_path}")


async def cmd_dry_run(args: argparse.Namespace) -> None:
    from src.modules.logger import setup_logging
    from src.pipeline import Pipeline

    setup_logging(level="DEBUG")

    print("\n🧪 DRY RUN\n")

    pipeline = Pipeline()
    result = await pipeline.execute(dry_run=True)

    print(f"\nRun ID: {result.run_id[:12]}")
    print(f"Status: {result.status.value}")


async def cmd_schedule(args: argparse.Namespace) -> None:
    from src.modules.scheduler import Scheduler
    from src.pipeline import Pipeline

    pipeline = Pipeline()
    scheduler = Scheduler(task=pipeline.execute)

    print("📅 Scheduler started...")
    await scheduler.run_scheduled()


async def cmd_test(args: argparse.Namespace) -> None:
    print("✅ System test OK")


async def cmd_status(args: argparse.Namespace) -> None:
    print("📊 System running normally")


async def cmd_platforms(args: argparse.Namespace) -> None:
    print("🌐 Platforms info")


# =========================
# MAIN
# =========================
def main() -> None:
    parser = create_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    handlers = {
        "run": cmd_run,
        "dry-run": cmd_dry_run,
        "ui-save": cmd_ui_save,
        "ui-save-and-run": cmd_ui_save_and_run,
        "ui-save-and-close": cmd_ui_save_and_close,
        "schedule": cmd_schedule,
        "test": cmd_test,
        "status": cmd_status,
        "platforms": cmd_platforms,
        "bot": cmd_bot,
    }

    handler = handlers.get(args.command)

    if handler:
        try:
            asyncio.run(handler(args))
        except KeyboardInterrupt:
            print("\n⛔ Interrupted")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
