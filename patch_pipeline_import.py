from pathlib import Path

path = Path("main.py")
text = path.read_text(encoding="utf-8")

if "from src.pipeline import Pipeline" not in text:
    lines = text.splitlines()
    insert_at = 0

    for i, line in enumerate(lines):
        if line.startswith("import ") or line.startswith("from "):
            insert_at = i + 1

    lines.insert(insert_at, "from src.pipeline import Pipeline")
    text = "\n".join(lines) + "\n"

path.write_text(text, encoding="utf-8")

print("Pipeline import inserted.")
