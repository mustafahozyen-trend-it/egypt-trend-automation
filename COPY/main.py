"""Egypt Daily Trend Automation System - CLI Entry Point.

Usage:
    python main.py run              Run the pipeline once (production mode)
    python main.py dry-run          Run the pipeline in dry-run mode
    python main.py schedule         Start the scheduler (daily execution)
    python main.py test             Test configuration and connectivity
    python main.py status           Show system status and run history
    python main.py platforms        Show platform publisher capabilities
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))


def create_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="egypt-trend-automation",
        description="Egypt Daily Trend Automation System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py run              Run the full pipeline once
  python main.py dry-run          Run without generating/publishing
  python main.py schedule         Start daily scheduled execution
  python main.py test             Verify config and API connectivity
  python main.py status           View run history and system status
  python main.py platforms        Show social platform capabilities
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Run command
    run_parser = subparsers.add_parser("run", help="Execute the pipeline once")
    run_parser.add_argument(
        "--no-publish",
        action="store_true",
        help="Generate content but skip publishing",
    )

    # Dry-run command
    subparsers.add_parser(
        "dry-run", help="Run pipeline without generation/publishing"
    )

    # Schedule command
    subparsers.add_parser(
        "schedule", help="Start the daily scheduler"
    )

    # Test command
    subparsers.add_parser(
        "test", help="Test configuration and API connectivity"
    )

    # Status command
    status_parser = subparsers.add_parser(
        "status", help="Show system status and run history"
    )
    status_parser.add_argument(
        "--runs",
        type=int,
        default=5,
        help="Number of recent runs to show (default: 5)",
    )

    # Platforms command
    subparsers.add_parser(
        "platforms", help="Show platform publisher capabilities"
    )

    return parser


async def cmd_run(args: argparse.Namespace) -> None:
    """Execute the pipeline once."""
    from src.modules.logger import setup_logging
    from src.pipeline import Pipeline

    setup_logging(level="INFO")

    print("=" * 60)
    print("EGYPT DAILY TREND AUTOMATION - PRODUCTION RUN")
    print("=" * 60)
    print()

    pipeline = Pipeline()
    result = await pipeline.execute(dry_run=False)

    print()
    print(f"Run ID: {result.run_id[:12]}")
    print(f"Status: {result.status.value}")
    if result.selected_trend:
        print(f"Selected Trend: {result.selected_trend.trend.title}")
        print(f"Score: {result.selected_trend.score.weighted_total:.3f}")
    print(f"Errors: {len(result.errors)}")
    print(f"Warnings: {len(result.warnings)}")


async def cmd_dry_run(args: argparse.Namespace) -> None:
    """Execute the pipeline in dry-run mode."""
    from src.modules.logger import setup_logging
    from src.pipeline import Pipeline

    setup_logging(level="DEBUG")

    print("=" * 60)
    print("EGYPT DAILY TREND AUTOMATION - DRY RUN")
    print("=" * 60)
    print()

    pipeline = Pipeline()
    result = await pipeline.execute(dry_run=True)

    print()
    print(f"Run ID: {result.run_id[:12]}")
    print(f"Status: {result.status.value}")
    print(f"Raw trends collected: {result.raw_trends_count}")
    print(f"Normalized trends: {result.normalized_trends_count}")
    if result.selected_trend:
        print(f"Selected: {result.selected_trend.trend.title}")
        print(f"Score: {result.selected_trend.score.weighted_total:.3f}")
    else:
        print("No trend selected (all filtered)")

    if result.scored_trends:
        print(f"\nTop 5 trends:")
        for t in result.scored_trends[:5]:
            marker = " *" if t.selected else ""
            print(
                f"  [{t.score.weighted_total:.3f}] {t.trend.title[:50]}"
                f"{marker}"
            )

    if result.warnings:
        print(f"\nWarnings:")
        for w in result.warnings[:5]:
            print(f"  - {w}")


async def cmd_schedule(args: argparse.Namespace) -> None:
    """Start the daily scheduler."""
    from src.modules.logger import setup_logging
    from src.modules.scheduler import Scheduler
    from src.pipeline import Pipeline

    setup_logging(level="INFO")

    print("=" * 60)
    print("EGYPT DAILY TREND AUTOMATION - SCHEDULER")
    print("=" * 60)
    print()

    pipeline = Pipeline()
    scheduler = Scheduler(task=pipeline.execute)

    status = scheduler.get_status()
    print(f"Schedule: {status['cron']}")
    print(f"Timezone: {status['timezone']}")
    print(f"Next run: {status['next_run']}")
    print(f"Hours until next: {status['hours_until_next']}")
    print()
    print("Scheduler running. Press Ctrl+C to stop.")
    print()

    await scheduler.run_scheduled()


async def cmd_test(args: argparse.Namespace) -> None:
    """Test configuration and API connectivity."""
    from src.modules.config_manager import get_config

    print("=" * 60)
    print("EGYPT DAILY TREND AUTOMATION - SYSTEM TEST")
    print("=" * 60)
    print()

    config = get_config()
    results = []

    # Test config loading
    print("[1/6] Configuration...")
    try:
        _ = config.get_section("telegram")
        _ = config.get_section("scoring")
        _ = config.get_section("schedule")
        results.append(("Configuration", "OK", "Config loaded successfully"))
    except Exception as e:
        results.append(("Configuration", "FAIL", str(e)))

    # Test Telegram
    print("[2/6] Telegram...")
    try:
        bot_token = config.telegram_bot_token
        if bot_token and bot_token != "your_telegram_bot_token_here":
            import aiohttp
            url = f"https://api.telegram.org/bot{bot_token}/getMe"
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        bot_name = data.get("result", {}).get("username", "?")
                        results.append(("Telegram Bot", "OK", f"@{bot_name}"))
                    else:
                        results.append(("Telegram Bot", "FAIL", f"Status {resp.status}"))
        else:
            results.append(("Telegram Bot", "SKIP", "Token not configured"))
    except Exception as e:
        results.append(("Telegram Bot", "FAIL", str(e)))

    # Test Gemini
    print("[3/6] Gemini API...")
    try:
        import os
        api_key = os.environ.get("GEMINI_API_KEY", "") or config.get("gemini.api_key", "")
        if api_key and api_key != "your_gemini_api_key_here":
            import aiohttp
            url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        results.append(("Gemini API", "OK", "Connected"))
                    else:
                        results.append(("Gemini API", "FAIL", f"Status {resp.status}"))
        else:
            results.append(("Gemini API", "SKIP", "Key not configured"))
    except Exception as e:
        results.append(("Gemini API", "FAIL", str(e)))

    # Test storage
    print("[4/6] Storage...")
    try:
        from src.modules.artifact_store import ArtifactStore
        store = ArtifactStore(str(config.storage_base_path))
        results.append(("Storage", "OK", f"Path: {config.storage_base_path}"))
    except Exception as e:
        results.append(("Storage", "FAIL", str(e)))

    # Test social platforms
    print("[5/6] Social Platforms...")
    from src.modules.platform_publishers import PlatformPublishManager
    pm = PlatformPublishManager()
    for status in pm.get_all_status():
        name = status["platform"]
        if status["enabled"]:
            if status["configured"]:
                results.append((f"  {name}", "OK", "Enabled + configured"))
            else:
                results.append((f"  {name}", "WARN", "Enabled but not configured"))
        else:
            results.append((f"  {name}", "SKIP", "Disabled"))

    # Test scheduler
    print("[6/6] Scheduler...")
    try:
        from src.modules.scheduler import Scheduler
        from src.pipeline import Pipeline
        pipeline = Pipeline()
        sched = Scheduler(task=pipeline.execute)
        sched_status = sched.get_status()
        results.append((
            "Scheduler", "OK",
            f"Next: {sched_status['next_run'][:16]}"
        ))
    except Exception as e:
        results.append(("Scheduler", "FAIL", str(e)))

    # Print results
    print()
    print("-" * 60)
    print(f"{'Component':<20} {'Status':<8} {'Details'}")
    print("-" * 60)
    for name, status, details in results:
        marker = {"OK": "✓", "FAIL": "✗", "SKIP": "○", "WARN": "!"}.get(status, "?")
        print(f"{marker} {name:<19} {status:<8} {details[:40]}")
    print("-" * 60)

    ok_count = sum(1 for _, s, _ in results if s == "OK")
    fail_count = sum(1 for _, s, _ in results if s == "FAIL")
    print(f"\n{ok_count} passed, {fail_count} failed")


async def cmd_status(args: argparse.Namespace) -> None:
    """Show system status and run history."""
    from src.modules.artifact_store import ArtifactStore
    from src.modules.config_manager import get_config

    config = get_config()
    store = ArtifactStore(str(config.storage_base_path))

    print("=" * 60)
    print("EGYPT DAILY TREND AUTOMATION - STATUS")
    print("=" * 60)
    print()

    # Run history
    runs = store.get_run_history(limit=args.runs)

    if not runs:
        print("No previous runs found.")
    else:
        print(f"Last {len(runs)} runs:")
        print("-" * 60)
        for run in runs:
            run_id = run.get("run_id", "?")[:12]
            status = run.get("status", "?")
            trend = run.get("selected_trend", "None")
            score = run.get("selected_score")
            score_str = f"{score:.3f}" if score else "N/A"
            started = run.get("started_at", "?")[:16]
            errors = len(run.get("errors", []))
            print(
                f"  {run_id}  {status:<12} "
                f"Score: {score_str}  "
                f"Errors: {errors}  "
                f"{started}"
            )
            if trend:
                print(f"    → {trend}")
        print("-" * 60)


async def cmd_platforms(args: argparse.Namespace) -> None:
    """Show platform publisher capabilities."""
    from src.modules.platform_publishers import PlatformPublishManager

    print("=" * 60)
    print("SOCIAL PLATFORM PUBLISHER STATUS")
    print("=" * 60)
    print()

    pm = PlatformPublishManager()
    for status in pm.get_all_status():
        name = status["platform"].upper()
        enabled = "ENABLED" if status["enabled"] else "DISABLED"
        configured = "CONFIGURED" if status.get("configured") else "NOT CONFIGURED"

        print(f"{'─'*40}")
        print(f"{name}: {enabled} | {configured}")

        if status.get("capabilities"):
            print("  Capabilities:")
            for cap in status["capabilities"]:
                print(f"    ✓ {cap}")

        if status.get("limitations"):
            print("  Limitations:")
            for lim in status["limitations"]:
                print(f"    ! {lim}")

        if status.get("auth_requirements"):
            print("  Auth Requirements:")
            for req in status["auth_requirements"]:
                print(f"    → {req}")

        if status.get("fallback"):
            print(f"  Fallback: {status['fallback']}")

        print()


def main() -> None:
    """Main entry point."""
    parser = create_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Map commands to handlers
    handlers = {
        "run": cmd_run,
        "dry-run": cmd_dry_run,
        "schedule": cmd_schedule,
        "test": cmd_test,
        "status": cmd_status,
        "platforms": cmd_platforms,
    }

    handler = handlers.get(args.command)
    if handler:
        try:
            asyncio.run(handler(args))
        except KeyboardInterrupt:
            print("\nInterrupted. Shutting down...")
            sys.exit(0)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
