from pathlib import Path

path = Path("ui_dashboard.py")
text = path.read_text(encoding="utf-8")

if "import sys" not in text:
    text = text.replace("import subprocess", "import subprocess\nimport sys")

old = '''def run_command(command: list[str]):
    result = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout, result.stderr, result.returncode
'''

new = '''def run_command(command: list[str]):
    if command and command[0] == "python":
        command = [sys.executable] + command[1:]

    result = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout, result.stderr, result.returncode
'''

if old not in text:
    print("run_command block not found exactly. No replacement made.")
else:
    text = text.replace(old, new)

path.write_text(text, encoding="utf-8")
print("ui_dashboard.py patched to use sys.executable.")
