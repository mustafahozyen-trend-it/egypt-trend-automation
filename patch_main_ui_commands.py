from pathlib import Path

path = Path("main.py")
text = path.read_text(encoding="utf-8")

if "ui-save" not in text:
    parser_marker = 'subparsers.add_parser("dry-run")'
    parser_insert = '''subparsers.add_parser("dry-run")

    # UI runtime actions
    subparsers.add_parser("ui-save")
    subparsers.add_parser("ui-save-and-run")
    subparsers.add_parser("ui-save-and-close")'''

    text = text.replace(parser_marker, parser_insert)

if "cmd_ui_save" not in text:
    function_marker = "async def cmd_dry_run(args: argparse.Namespace) -> None:"
    insert_functions = '''from src.modules.ui_runtime_actions import save_current_state, save_close_marker


async def cmd_ui_save(args: argparse.Namespace) -> None:
    path = save_current_state(action="save")
    print(f"Saved current UI/system state to: {path}")


async def cmd_ui_save_and_run(args: argparse.Namespace) -> None:
    before_path = save_current_state(action="save_before_run")
    print(f"Saved state before run to: {before_path}")

    pipeline = Pipeline()
    result = await pipeline.execute(dry_run=False)

    after_path = save_current_state(
        action="save_after_run",
        run_id=result.run_id[:12],
    )

    print(f"Run ID: {result.run_id[:12]}")
    print(f"Status: {result.status.value}")
    print(f"Saved state after run to: {after_path}")


async def cmd_ui_save_and_close(args: argparse.Namespace) -> None:
    save_path = save_current_state(action="save_and_close")
    marker_path = save_close_marker()

    print(f"Saved current state to: {save_path}")
    print(f"Close marker written to: {marker_path}")


'''
    text = text.replace(function_marker, insert_functions + function_marker)

if '"ui-save": cmd_ui_save' not in text:
    text = text.replace(
        '"dry-run": cmd_dry_run,',
        '"dry-run": cmd_dry_run,\n        "ui-save": cmd_ui_save,\n        "ui-save-and-run": cmd_ui_save_and_run,\n        "ui-save-and-close": cmd_ui_save_and_close,'
    )

path.write_text(text, encoding="utf-8")
print("main.py patched with UI save/run/close commands.")
