from pathlib import Path
import re

path = Path("main.py")
text = path.read_text(encoding="utf-8")

pattern = r"async def cmd_ui_save_and_run\(args: argparse\.Namespace\) -> None:\n(?:(?:    .*\n)|\n)*?(?=\nasync def cmd_)"

new_function = '''async def cmd_ui_save_and_run(args: argparse.Namespace) -> None:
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

'''

if not re.search(pattern, text):
    raise SystemExit("ERROR: cmd_ui_save_and_run function not found")

text = re.sub(pattern, new_function, text, count=1)

path.write_text(text, encoding="utf-8")

print("cmd_ui_save_and_run replaced successfully.")
