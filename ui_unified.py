import streamlit as st
import json
import subprocess
import sys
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

def add_prompt(text, score=0, source="manual"):
    prompts = load_prompts()
    new_id = max([p.get("id", 0) for p in prompts]) + 1 if prompts else 1
    prompts.append({
        "id": new_id,
        "text": text,
        "score": score,
        "source": source,
        "uses": 0,
        "created_at": datetime.now().isoformat()
    })
    save_prompts(prompts)
    return new_id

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
        lambda t: t.replace("satisfying", "oddly satisfying"),
        lambda t: t.replace("smooth", "fast and smooth"),
        lambda t: t + " slow motion at the end.",
        lambda t: t + " neon lighting, dark background.",
        lambda t: "Start with a zoom-in. " + t,
    ]
    return random.choice(mutations)(text)

# ========== دوال الواجهة الأصلية ==========
ROOT = Path(__file__).parent
RUNS_DIR = ROOT / "artifacts" / "runs"

def get_runs():
    if not RUNS_DIR.exists():
        return []
    return sorted([p for p in RUNS_DIR.iterdir() if p.is_dir()], key=lambda p: p.stat().st_mtime, reverse=True)

def load_run(run_dir):
    def read_json(path):
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return {}
    return {
        "formatted": read_json(run_dir / "formatted_publish_output.json"),
        "publish_item": read_json(run_dir / "publish_item.json"),
    }

# ========== الشريط الجانبي ==========
with st.sidebar:
    st.header("⚙️ التحكم")
    
    if st.button("🚀 Run Production", use_container_width=True):
        st.success("تم تشغيل الإنتاج")
    
    if st.button("🧪 Dry Run", use_container_width=True):
        st.info("تشغيل تجريبي")
    
    if st.button("🔄 Refresh", use_container_width=True):
        st.rerun()
    
    if st.button("🧪 Run Tests", use_container_width=True):
        result = subprocess.run([
            r'C:\Users\pentavalue\Desktop\egypt-trend-automation\.venv\Scripts\pytest.exe',
            '-v'
        ], capture_output=True, text=True, cwd=r'C:\Users\pentavalue\Desktop\egypt-trend-automation')
        st.session_state["test_output"] = result.stdout + result.stderr
        st.rerun()
    
    if "test_output" in st.session_state:
        with st.expander("📋 Test Results", expanded=False):
            st.code(st.session_state["test_output"])
    
    st.divider()
    runs = get_runs()
    if runs:
        selected_run = st.selectbox("Run History", runs, format_func=lambda p: p.name)
    else:
        selected_run = None
        st.info("لا توجد Runs")

# ========== تبويبات رئيسية ==========
tab_main, tab_evolution = st.tabs(["🎮 لوحة التحكم", "🧬 تطور الأوامر"])

# ========== تبويب لوحة التحكم ==========
with tab_main:
    if not selected_run:
        st.warning("لا توجد Runs. ابدأ بـ Run Production")
    else:
        data = load_run(selected_run)
        formatted = data.get("formatted", {})
        metadata = formatted.get("metadata", {})
        idea = formatted.get("idea", {})
        
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Run ID", selected_run.name)
        c2.metric("Platform", metadata.get("platform", "N/A"))
        c3.metric("Status", metadata.get("status", "Unknown"))
        c4.metric("Idea", idea.get("title", "N/A"))
        
        if formatted:
            st.subheader("📌 Executive Output")
            st.markdown(f"**Hook:** {formatted.get('creative_decision', {}).get('hook', '')}")
            st.markdown(f"**Caption:** {formatted.get('platform_plan', {}).get('caption', '')}")

# ========== تبويب تطور الأوامر ==========
with tab_evolution:
    st.header("🧬 تطور الأوامر")
    
    menu = st.radio("القائمة", ["📋 إدارة الأوامر", "🧬 طفرات", "🎨 توليد", "📊 إحصائيات"], horizontal=True)
    
    if menu == "📋 إدارة الأوامر":
        with st.expander("➕ إضافة أمر جديد"):
            new_text = st.text_area("نص الأمر:", height=80)
            new_score = st.slider("الدرجة:", 0.0, 10.0, 5.0)
            if st.button("إضافة"):
                if new_text.strip():
                    add_prompt(new_text, new_score)
                    st.rerun()
        
        prompts = load_prompts()
        if prompts:
            for p in prompts:
                col1, col2, col3 = st.columns([4, 1, 1])
                col1.write(f"**ID {p['id']}:** {p['text'][:100]}")
                new_val = col2.number_input("درجة", value=float(p["score"]), step=0.5, key=f"s_{p['id']}", label_visibility="collapsed")
                if new_val != p["score"]:
                    update_score(p["id"], new_val)
                    st.rerun()
                if col3.button("🗑️", key=f"d_{p['id']}"):
                    delete_prompt(p["id"])
                    st.rerun()
        else:
            st.info("📭 لا توجد أوامر. أضف أمراً جديداً")
    
    elif menu == "🧬 طفرات":
        prompts = load_prompts()
        if prompts:
            src = st.selectbox("اختر أمراً:", [f"{p['id']}: {p['text'][:50]}" for p in prompts])
            if st.button("توليد طفرة"):
                sid = int(src.split(":")[0])
                sp = next(p for p in prompts if p["id"] == sid)
                mutated = mutate_prompt(sp["text"])
                st.code(mutated)
                if st.button("حفظ"):
                    add_prompt(mutated, 5.0)
                    st.rerun()
        else:
            st.warning("لا توجد أوامر")
    
    elif menu == "🎨 توليد":
        prompt = st.text_area("أمر التوليد:", height=80)
        if st.button("توليد"):
            if prompt.strip():
                st.success(f"تم توليد محتوى من: {prompt[:100]}")
    
    elif menu == "📊 إحصائيات":
        prompts = load_prompts()
        st.metric("عدد الأوامر", len(prompts))
        if prompts:
            avg = sum(p["score"] for p in prompts) / len(prompts)
            st.metric("متوسط الدرجة", f"{avg:.2f}")
            st.subheader("أفضل 5")
            for p in sorted(prompts, key=lambda x: x["score"], reverse=True)[:5]:
                st.write(f"**{p['score']:.1f}** - {p['text'][:80]}")
