import streamlit as st
import json
import subprocess
import random
from pathlib import Path
from datetime import datetime

st.set_page_config(page_title="Egypt Trend Automation", layout="wide")
st.title("⚙️ Egypt Trend Automation - Control Center")

# ========== دوال تطور الأوامر ==========
@st.cache_data(ttl=5)
def load_prompts():
    path = Path("data/prompts/pool.json")
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return []

def save_prompts(prompts):
    path = Path("data/prompts/pool.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(prompts, indent=2, ensure_ascii=False), encoding="utf-8")

def add_prompt(text, score=0):
    prompts = load_prompts()
    new_id = max([p.get("id", 0) for p in prompts]) + 1 if prompts else 1
    prompts.append({"id": new_id, "text": text, "score": score, "uses": 0, "created_at": datetime.now().isoformat()})
    save_prompts(prompts)

def update_score(pid, score):
    prompts = load_prompts()
    for p in prompts:
        if p["id"] == pid:
            p["score"] = score
            p["uses"] = p.get("uses", 0) + 1
            break
    save_prompts(prompts)

def delete_prompt(pid):
    prompts = load_prompts()
    prompts = [p for p in prompts if p["id"] != pid]
    save_prompts(prompts)

def mutate_prompt(text):
    mutations = [
        lambda t: t + " slow motion at the end.",
        lambda t: t + " neon lighting, dark background.",
        lambda t: "Start with a zoom-in. " + t,
    ]
    return random.choice(mutations)(text)

# ========== دوال الواجهة ==========
ROOT = Path(__file__).parent
RUNS_DIR = ROOT / "artifacts" / "runs"

def get_runs():
    if not RUNS_DIR.exists():
        return []
    return sorted([p for p in RUNS_DIR.iterdir() if p.is_dir()], key=lambda p: p.stat().st_mtime, reverse=True)

# ========== الشريط الجانبي ==========
with st.sidebar:
    st.header("⚙️ التحكم")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🚀 Run", use_container_width=True):
            st.success("Running...")
    with col2:
        if st.button("🧪 Dry", use_container_width=True):
            st.info("Dry run...")
    
    if st.button("🔄 Refresh", use_container_width=True):
        st.rerun()
    
    if st.button("🧪 Test", use_container_width=True):
        result = subprocess.run([
            r'C:\Users\pentavalue\Desktop\egypt-trend-automation\.venv\Scripts\pytest.exe',
            '-v'
        ], capture_output=True, text=True, cwd=r'C:\Users\pentavalue\Desktop\egypt-trend-automation')
        st.session_state["test_output"] = result.stdout + result.stderr
        st.rerun()
    
    if "test_output" in st.session_state:
        with st.expander("📋 Test Results"):
            st.code(st.session_state["test_output"])
    
    st.divider()
    runs = get_runs()
    if runs:
        selected_run = st.selectbox("Run History", runs, format_func=lambda p: p.name)
    else:
        selected_run = None

# ========== تبويبات ==========
tab1, tab2 = st.tabs(["🎮 Dashboard", "🧬 Evolution"])

with tab1:
    if selected_run:
        st.write(f"Run ID: {selected_run.name}")
    else:
        st.info("No runs found")

with tab2:
    st.header("🧬 تطور الأوامر")
    
    menu = st.radio("Menu", ["📋 Manage", "🧬 Mutate", "🎨 Generate", "📊 Stats"], horizontal=True)
    
    if menu == "📋 Manage":
        with st.expander("➕ Add"):
            new_text = st.text_area("Prompt:")
            new_score = st.slider("Score:", 0.0, 10.0, 5.0)
            if st.button("Add"):
                if new_text.strip():
                    add_prompt(new_text, new_score)
                    st.rerun()
        
        for p in load_prompts():
            c1, c2, c3 = st.columns([4, 1, 1])
            c1.write(p["text"][:100])
            new_val = c2.number_input("Score", value=float(p["score"]), step=0.5, key=f"s_{p['id']}", label_visibility="collapsed")
            if new_val != p["score"]:
                update_score(p["id"], new_val)
                st.rerun()
            if c3.button("🗑️", key=f"d_{p['id']}"):
                delete_prompt(p["id"])
                st.rerun()
    
    elif menu == "🧬 Mutate":
        prompts = load_prompts()
        if prompts:
            src = st.selectbox("Select prompt:", [f"{p['id']}: {p['text'][:50]}" for p in prompts])
            if st.button("Mutate"):
                sid = int(src.split(":")[0])
                sp = next(p for p in prompts if p["id"] == sid)
                mutated = mutate_prompt(sp["text"])
                st.code(mutated)
                if st.button("Save"):
                    add_prompt(mutated, 5.0)
                    st.rerun()
    
    elif menu == "🎨 Generate":
        prompt = st.text_area("Prompt:")
        if st.button("Generate"):
            if prompt.strip():
                st.success(f"Generated from: {prompt[:100]}")
    
    elif menu == "📊 Stats":
        prompts = load_prompts()
        st.metric("Total prompts", len(prompts))
        if prompts:
            avg = sum(p["score"] for p in prompts) / len(prompts)
            st.metric("Average score", f"{avg:.2f}")
