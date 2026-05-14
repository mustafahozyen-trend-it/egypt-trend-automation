import streamlit as st
import json
from pathlib import Path
import asyncio

from src.pipeline import Pipeline

st.set_page_config(page_title="AI Content System", layout="wide")

st.title("🚀 Egypt Trend Automation")

# زر تشغيل
if st.button("▶️ Run Pipeline"):
    pipeline = Pipeline()
    result = asyncio.run(pipeline.execute(dry_run=True))
    st.success(f"Run Completed: {result.status.value}")
    st.session_state["last_run"] = result.run_id[:12]

# عرض النتائج
st.header("📂 Runs")

runs_path = Path("artifacts/runs")

if runs_path.exists():
    runs = sorted([d.name for d in runs_path.iterdir() if d.is_dir()], reverse=True)
else:
    runs = []

if runs:
    selected = st.selectbox("Select Run", runs)

    def load(name):
        path = runs_path / selected / name
        if path.exists():
            return json.loads(path.read_text())
        return {}

    st.subheader("📊 Result")
    st.json(load("run_result.json"))

    st.subheader("🔥 Hook")
    st.json(load("hook_result.json"))

    st.subheader("🎬 Scene")
    st.json(load("scene_plan.json"))

    st.subheader("🧠 Fusion")
    st.json(load("fusion_upgrade.json"))

    st.subheader("📦 Publish")
    st.json(load("publish_item.json"))

else:
    st.info("No runs yet")