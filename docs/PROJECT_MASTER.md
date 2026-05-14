# Egypt Trend Automation - Project Master Notes

## Current System Status
- Pattern Engine: Active
- Prompt Engine: Active
- Publish Optimizer: Active
- Social Accounts Library: Planned / In Progress
- Video Generation: Manual
- Auto Publishing: Not Active Yet
- Learning Engine: Not Active Yet

## Current Workflow
Pattern Engine -> Video Prompt -> Caption -> Hashtags -> Manual Video Generation -> Manual Publishing

## Important Commands
Production Run:
python main.py run

Dry Run:
python main.py dry-run

Latest Run:
Get-ChildItem .\artifacts\runs\ | Sort-Object LastWriteTime -Descending | Select-Object -First 1

Read Publish Output:
Get-Content .\artifacts\runs\RUN_ID\publish_item.json

## Notes
Do not store API keys, passwords, or tokens in docs.
Keep .env private.
