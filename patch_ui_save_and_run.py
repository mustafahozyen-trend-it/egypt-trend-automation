from pathlib import Path

path = Path("main.py")
text = path.read_text(encoding="utf-8")

old = "    pipeline = Pipeline()\n    result = await pipeline.execute(dry_run=False)"

new = "    from src.pipeline import Pipeline as RuntimePipeline\n\n    pipeline = RuntimePipeline()\n    result = await pipeline.execute(dry_run=False)"

if old not in text:
    print("Target block not found exactly. Trying fallback replacement...")
    text = text.replace(
        "    pipeline = Pipeline()",
        "    from src.pipeline import Pipeline as RuntimePipeline\n\n    pipeline = RuntimePipeline()",
        1,
    )
else:
    text = text.replace(old, new, 1)

path.write_text(text, encoding="utf-8")
print("Patched ui-save-and-run Pipeline import.")
