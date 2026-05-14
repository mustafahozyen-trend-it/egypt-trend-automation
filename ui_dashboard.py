import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import streamlit as st


ROOT = Path(__file__).parent
RUNS_DIR = ROOT / "artifacts" / "runs"
REPORTS_DIR = ROOT / "artifacts" / "reports"


st.set_page_config(
    page_title="Egypt Trend Automation",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.markdown("""
<style>
.main-header {
    padding: 18px 22px;
    border-radius: 18px;
    background: linear-gradient(90deg, #111827, #1f2937);
    color: white;
    margin-bottom: 18px;
}
.card {
    padding: 18px;
    border-radius: 16px;
    background: #f8fafc;
    border: 1px solid #e5e7eb;
    margin-bottom: 12px;
}
.small-muted {
    color: #6b7280;
    font-size: 14px;
}
.status-pill {
    display: inline-block;
    padding: 4px 10px;
    border-radius: 999px;
    background: #eef2ff;
    color: #3730a3;
    font-weight: 600;
}
</style>
""", unsafe_allow_html=True)


def read_json(path: Path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return {"error": str(e)}


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )


def get_runs():
    if not RUNS_DIR.exists():
        return []
    return sorted(
        [p for p in RUNS_DIR.iterdir() if p.is_dir()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )


def run_command(command: list[str]):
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


def load_run(run_dir: Path):
    return {
        "formatted": read_json(run_dir / "formatted_publish_output.json"),
        "publish_item": read_json(run_dir / "publish_item.json"),
        "run_result": read_json(run_dir / "run_result.json"),
        "run_meta": read_json(run_dir / "run_meta.json"),
        "state": read_json(run_dir / "state.json"),
    }


def set_review_status(run_dir: Path, approved: bool):
    publish_path = run_dir / "publish_item.json"
    formatted_path = run_dir / "formatted_publish_output.json"

    publish_item = read_json(publish_path) or {}
    formatted = read_json(formatted_path) or {}

    status = "approved" if approved else "rejected"

    publish_item["human_approved"] = approved
    publish_item["status"] = status
    publish_item["reviewed_at"] = datetime.now().isoformat()

    formatted.setdefault("review_state", {})
    formatted.setdefault("metadata", {})

    formatted["review_state"]["human_approved"] = approved
    formatted["review_state"]["requires_human_approval"] = False
    formatted["review_state"]["status"] = status
    formatted["review_state"]["reviewed_at"] = datetime.now().isoformat()
    formatted["metadata"]["status"] = status

    write_json(publish_path, publish_item)
    write_json(formatted_path, formatted)

    write_json(
        run_dir / "review_decision.json",
        {
            "run_id": run_dir.name,
            "decision": status,
            "reviewed_at": datetime.now().isoformat(),
        },
    )


def export_client_report(run_dir: Path):
    data = load_run(run_dir)
    formatted = data["formatted"] or {}
    publish_item = data["publish_item"] or {}

    report = {
        "report_title": "AI Content Production Output Report",
        "run_id": run_dir.name,
        "generated_at": datetime.now().isoformat(),
        "production_summary": {
            "platform": formatted.get("metadata", {}).get("platform"),
            "status": formatted.get("metadata", {}).get("status"),
            "content_package_generated": bool(formatted),
            "ready_for_human_review": formatted.get("review_state", {}).get("requires_human_approval"),
        },
        "content_output": formatted,
        "raw_publish_payload": publish_item,
    }

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORTS_DIR / f"client_content_output_{run_dir.name}.json"
    write_json(report_path, report)
    return report_path


runs = get_runs()


with st.sidebar:
    st.title("⚙️ Control Center")
    st.caption("Egypt Trend Automation")

    st.divider()

    if st.button("🚀 Run Production", use_container_width=True):
        with st.spinner("Running production pipeline..."):
            stdout, stderr, code = run_command(["python", "main.py", "run"])
        st.session_state["last_command_output"] = stdout or stderr
        st.session_state["last_command_code"] = code
        st.rerun()

    if st.button("🧪 Run Dry Run", use_container_width=True):
        with st.spinner("Running dry run..."):
            stdout, stderr, code = run_command(["python", "main.py", "dry-run"])
        st.session_state["last_command_output"] = stdout or stderr
        st.session_state["last_command_code"] = code
        st.rerun()

    if st.button("🔄 Refresh", use_container_width=True):
        st.rerun()

    st.divider()
    st.caption("Session Controls")

    if st.button("💾 Save", use_container_width=True):
        stdout, stderr, code = run_command(["python", "main.py", "ui-save"])
        st.session_state["last_command_output"] = stdout or stderr
        st.session_state["last_command_code"] = code
        st.rerun()

    if st.button("💾▶️ Save & Run", use_container_width=True):
        stdout, stderr, code = run_command(["python", "main.py", "ui-save-and-run"])
        st.session_state["last_command_output"] = stdout or stderr
        st.session_state["last_command_code"] = code
        st.rerun()

    if st.button("💾⛔ Save & Close", use_container_width=True):
        stdout, stderr, code = run_command(["python", "main.py", "ui-save-and-close"])
        st.session_state["last_command_output"] = stdout or stderr
        st.session_state["last_command_code"] = code
        st.success("Saved. Closing UI server...")
        import os
        os._exit(0)

    if st.button("✅ Validate System", use_container_width=True):
        stdout, stderr, code = run_command(["powershell", "-ExecutionPolicy", "Bypass", "-File", ".\\launchers\\validate_system.ps1"])
        st.session_state["last_command_output"] = stdout or stderr
        st.session_state["last_command_code"] = code
        st.rerun()

    

    st.divider()
    if st.button("🧬 تطور الأوامر", use_container_width=True):
        st.session_state["show_evolution"] = True
        st.rerun()

    if st.session_state.get("show_evolution", False):
        st.stop()
        stdout, stderr, code = run_command([r'C:\Users\pentavalue\Desktop\egypt-trend-automation\.venv\Scripts\pytest.exe', '-v'])
        st.session_state["last_command_output"] = stdout or stderr
        st.session_state["last_command_code"] = code
        st.rerun()

    st.divider()

    if runs:
        selected_run = st.selectbox(
            "Run History",
            runs,
            format_func=lambda p: p.name,
        )
    else:
        selected_run = None

    st.divider()
    st.caption("Connected backend commands:")
    st.success("run")
    st.success("dry-run")
    st.caption("Image/video direct buttons hidden until backend commands exist.")


st.markdown("""
<div class="main-header">
    <h1 style="margin:0;">Egypt Trend Automation</h1>
    <p style="margin:6px 0 0 0;">AI Content Production Control Panel</p>
</div>
""", unsafe_allow_html=True)


if "last_command_output" in st.session_state:
    with st.expander("Last Command Output", expanded=True):
        st.code(st.session_state["last_command_output"], language="text")


if not selected_run:
    st.warning("No runs found. Start with Run Production from the sidebar.")
    st.stop()


data = load_run(selected_run)
formatted = data["formatted"]
publish_item = data["publish_item"]
run_result = data["run_result"]
run_meta = data["run_meta"]
state = data["state"]


metadata = formatted.get("metadata", {}) if formatted else {}
idea = formatted.get("idea", {}) if formatted else {}
creative = formatted.get("creative_decision", {}) if formatted else {}
media = formatted.get("media_plan", {}) if formatted else {}
platform = formatted.get("platform_plan", {}) if formatted else {}
review = formatted.get("review_state", {}) if formatted else {}


top1, top2, top3, top4 = st.columns(4)

top1.metric("Run ID", selected_run.name)
top2.metric("Platform", metadata.get("platform", "N/A"))
top3.metric("Status", metadata.get("status", "Unknown"))
top4.metric("Idea", idea.get("title", "N/A"))


action1, action2, action3, action4 = st.columns(4)

with action1:
    if st.button("✅ Approve Output", use_container_width=True):
        set_review_status(selected_run, approved=True)
        st.success("Output approved.")
        st.rerun()

with action2:
    if st.button("❌ Reject Output", use_container_width=True):
        set_review_status(selected_run, approved=False)
        st.warning("Output rejected.")
        st.rerun()

with action3:
    if st.button("📄 Export Client Report", use_container_width=True):
        report_path = export_client_report(selected_run)
        st.success(f"Exported: {report_path}")

with action4:
    if st.button("📂 Open Run Folder", use_container_width=True):
        import os
        os.startfile(selected_run)

media_action1, media_action2 = st.columns(2)

with media_action1:
    if st.button("🖼 Open Image Folder", use_container_width=True):
        import os
        image_dir = selected_run / "image"
        if image_dir.exists():
            os.startfile(image_dir)
        else:
            st.warning("No image folder found for this run.")

with media_action2:
    if st.button("🎥 Open Video Folder", use_container_width=True):
        import os
        video_dir = selected_run / "video"
        if video_dir.exists():
            os.startfile(video_dir)
        else:
            st.warning("No video folder found for this run.")


st.divider()


tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "📌 Executive Output",
        "🎬 Prompt Package",
        "🖼 Media Assets",
        "🧾 Raw Artifacts",
        "⬇️ Downloads",
    ]
)


with tab1:
    if not formatted:
        st.warning("No structured output found.")
    else:
        left, right = st.columns([1.1, 1])

        with left:
            st.markdown("### Generated Idea")
            st.markdown(f"""
<div class="card">
<b>Title:</b> {idea.get("title", "")}<br>
<b>Pattern ID:</b> {idea.get("pattern_id", "")}<br>
<b>Trigger:</b> {idea.get("trigger", "")}<br>
<b>Reach Score:</b> {idea.get("reach_score", "")}<br>
<b>Confidence Score:</b> {idea.get("confidence_score", "")}
</div>
""", unsafe_allow_html=True)

            st.markdown("### Platform Package")
            st.markdown(f"""
<div class="card">
<b>Platform:</b> {platform.get("platform", "")}<br>
<b>Asset Type:</b> {media.get("asset_type", "")}<br>
<b>Video Style:</b> {media.get("video_style", "")}<br>
<b>Duration:</b> {media.get("duration_seconds", "")} seconds
</div>
""", unsafe_allow_html=True)

        with right:
            st.markdown("### Creative Decision")
            st.markdown(f"""
<div class="card">
<b>Decision:</b> {creative.get("decision", "")}<br>
<b>Fusion Score:</b> {creative.get("fusion_score", "")}/10<br>
<b>Hook:</b> {creative.get("hook", "")}<br>
<b>Open Loop:</b> {creative.get("open_loop_question", "")}<br>
<b>Loop Design:</b> {creative.get("loop_design", "")}
</div>
""", unsafe_allow_html=True)

            st.markdown("### Review State")
            st.json(review)

        st.markdown("### Caption")
        st.code(platform.get("caption", ""), language="text")

        st.markdown("### Hashtags")
        st.code(" ".join(platform.get("hashtags", [])), language="text")


with tab2:
    if not formatted:
        st.warning("No prompt package found.")
    else:
        st.markdown("### Hook")
        st.code(creative.get("hook", ""), language="text")

        st.markdown("### AI Video Prompt")
        st.code(media.get("video_prompt", ""), language="text")

        st.markdown("### Negative Prompt")
        st.code(media.get("negative_prompt", ""), language="text")

        st.markdown("### Caption")
        st.code(platform.get("caption", ""), language="text")

        st.markdown("### Hashtags")
        st.code(" ".join(platform.get("hashtags", [])), language="text")


with tab3:
    image_dir = selected_run / "image"
    video_dir = selected_run / "video"

    final_image = image_dir / "final.png"
    video_files = list(video_dir.glob("*.mp4")) if video_dir.exists() else []

    media_col1, media_col2 = st.columns(2)

    with media_col1:
        st.markdown("### Image")
        if final_image.exists():
            st.image(str(final_image), use_container_width=True)
        else:
            st.info("No final image found for this run.")

    with media_col2:
        st.markdown("### Video")
        if video_files:
            st.video(str(video_files[0]))
        else:
            st.info("No generated MP4 video found for this run.")

    image_attempts = read_json(image_dir / "image_attempts.json")
    video_attempts = read_json(video_dir / "video_attempts.json")

    if image_attempts:
        with st.expander("Image Attempts"):
            st.json(image_attempts)

    if video_attempts:
        with st.expander("Video Attempts"):
            st.json(video_attempts)


with tab4:
    artifact_files = list(selected_run.rglob("*.json"))

    if artifact_files:
        selected_file = st.selectbox(
            "Artifact file",
            artifact_files,
            format_func=lambda p: str(p.relative_to(selected_run)),
        )
        st.json(read_json(selected_file))
    else:
        st.warning("No JSON artifacts found.")


with tab5:
    if formatted:
        st.download_button(
            "Download Structured Output JSON",
            data=json.dumps(formatted, ensure_ascii=False, indent=2),
            file_name=f"formatted_publish_output_{selected_run.name}.json",
            mime="application/json",
            use_container_width=True,
        )

    if publish_item:
        st.download_button(
            "Download Raw Publish Payload JSON",
            data=json.dumps(publish_item, ensure_ascii=False, indent=2),
            file_name=f"publish_item_{selected_run.name}.json",
            mime="application/json",
            use_container_width=True,
        )

    report_path = REPORTS_DIR / f"client_content_output_{selected_run.name}.json"
    if report_path.exists():
        st.download_button(
            "Download Client Report JSON",
            data=report_path.read_text(encoding="utf-8"),
            file_name=report_path.name,
            mime="application/json",
            use_container_width=True,
        )




# ========== نظام تطور الأوامر (Prompt Evolution) ==========
# أضيفت بواسطة سكريبت التأمين والتطوير

import json
import random
import re
from pathlib import Path
from datetime import datetime

# ========== دوال نظام التطور ==========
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

def update_prompt_score(prompt_id, new_score):
    prompts = load_prompts()
    for p in prompts:
        if p["id"] == prompt_id:
            p["score"] = new_score
            p["uses"] = p.get("uses", 0) + 1
            break
    save_prompts(prompts)

def delete_prompt(prompt_id):
    prompts = load_prompts()
    prompts = [p for p in prompts if p["id"] != prompt_id]
    save_prompts(prompts)

def mutate_prompt(prompt_text):
    mutations = [
        lambda p: p.replace("satisfying", "oddly satisfying"),
        lambda p: p.replace("smooth", "fast and smooth"),
        lambda p: p + " slow motion at the end.",
        lambda p: p + " neon lighting, dark background.",
        lambda p: p.replace("colorful", "pastel"),
        lambda p: "Start with a zoom-in. " + p,
        lambda p: p + " cinematic lighting, 4k resolution.",
    ]
    return random.choice(mutations)(prompt_text)

def crossover_prompt(p1_text, p2_text):
    words1 = p1_text.split()
    words2 = p2_text.split()
    if len(words1) < 3 or len(words2) < 3:
        return p1_text
    mid1 = len(words1) // 2
    mid2 = len(words2) // 2
    return " ".join(words1[:mid1] + words2[mid2:])

# ========== إضافة صفحة التطور إلى القائمة ==========
# إضافة تبويب جديد في الـ radio

# البحث عن قائمة الصفحات الحالية وإضافة "🧬 تطور الأوامر"
if "pages" not in st.session_state:
    # تحديد القائمة الحالية
    pass

# ========== عرض صفحة تطور الأوامر ==========
    st.header("🧬 تطور الأوامر (Prompt Evolution)")
    st.markdown("إدارة وتطوير أوامر توليد الصور والفيديوهات")
    
    prompts = load_prompts()
    
    # تبويبات داخل الصفحة
    tab1, tab2, tab3, tab4 = st.tabs(["📋 إدارة الأوامر", "🧬 طفرات وتهجين", "🎨 توليد سريع", "📊 إحصائيات"])
    
    # ===== التبويب 1: إدارة الأوامر =====
    with tab1:
        st.subheader("📋 قائمة الأوامر")
        
        # إضافة أمر جديد
        with st.expander("➕ إضافة أمر جديد", expanded=False):
            new_text = st.text_area("نص الأمر:", height=80, key="new_prompt_text")
            new_score = st.slider("الدرجة الأولية:", 0.0, 10.0, 5.0, 0.5, key="new_prompt_score")
            if st.button("💾 إضافة وحفظ", key="btn_add_prompt"):
                if new_text.strip():
                    add_prompt(new_text, new_score)
                    st.success("✅ تمت الإضافة")
                    st.rerun()
                else:
                    st.error("❌ الرجاء إدخال نص")
        
        # عرض الأوامر
        if prompts:
            # فلترة
            search = st.text_input("🔍 بحث:", placeholder="كلمة في الأمر...", key="prompt_search")
            filtered = [p for p in prompts if search.lower() in p["text"].lower()] if search else prompts
            
            # جدول الأوامر
            for p in filtered:
                col1, col2, col3 = st.columns([4, 1, 1])
                with col1:
                    st.markdown(f"**{p['text'][:120]}...**" if len(p['text']) > 120 else f"**{p['text']}**")
                    st.caption(f"🆔 {p['id']} | درجة: {p['score']:.1f} | استخدامات: {p.get('uses', 0)} | {p.get('created_at', '')[:10]}")
                with col2:
                    new_val = st.number_input("درجة", value=float(p["score"]), step=0.5, key=f"score_{p['id']}", label_visibility="collapsed")
                    if new_val != p["score"]:
                        update_prompt_score(p["id"], new_val)
                        st.rerun()
                with col3:
                    if st.button("🗑️", key=f"del_{p['id']}"):
                        delete_prompt(p["id"])
                        st.rerun()
                st.divider()
        else:
            st.info("📭 لا توجد أوامر. أضف أمراً جديداً باستخدام القائمة أعلاه.")
    
    # ===== التبويب 2: طفرات وتهجين =====
    with tab2:
        st.subheader("🧬 توليد أوامر جديدة")
        
        if len(prompts) >= 1:
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("**🎲 الطفرة (Mutation)**")
                source = st.selectbox("اختر أمراً:", [f"{p['id']}: {p['text'][:60]}..." for p in prompts], key="mutation_source")
                if st.button("🔄 توليد طفرة", key="btn_mutate"):
                    source_id = int(source.split(":")[0])
                    source_prompt = next(p for p in prompts if p["id"] == source_id)
                    mutated = mutate_prompt(source_prompt["text"])
                    st.session_state["mutated_result"] = mutated
                    st.success("✅ تم توليد الطفرة")
                
                if "mutated_result" in st.session_state:
                    st.code(st.session_state["mutated_result"], language="text")
                    col_a, col_b = st.columns(2)
                    with col_a:
                        if st.button("💾 حفظ الطفرة", key="save_mut"):
                            add_prompt(st.session_state["mutated_result"], score=5.0, source="mutation")
                            del st.session_state["mutated_result"]
                            st.rerun()
                    with col_b:
                        if st.button("🎨 تجربة", key="try_mut"):
                            st.session_state["quick_prompt"] = st.session_state["mutated_result"]
                            st.session_state["quick_tab"] = 2
                            st.rerun()
            
            with col2:
                st.markdown("**🧬 التهجين (Crossover)**")
                if len(prompts) >= 2:
                    parent1 = st.selectbox("الأمر الأول:", [f"{p['id']}: {p['text'][:60]}..." for p in prompts], key="parent1")
                    parent2 = st.selectbox("الأمر الثاني:", [f"{p['id']}: {p['text'][:60]}..." for p in prompts], key="parent2")
                    if st.button("🔀 تهجين", key="btn_cross"):
                        p1_id = int(parent1.split(":")[0])
                        p2_id = int(parent2.split(":")[0])
                        p1 = next(p for p in prompts if p["id"] == p1_id)
                        p2 = next(p for p in prompts if p["id"] == p2_id)
                        hybrid = crossover_prompt(p1["text"], p2["text"])
                        st.session_state["hybrid_result"] = hybrid
                        st.success("✅ تم التهجين")
                    
                    if "hybrid_result" in st.session_state:
                        st.code(st.session_state["hybrid_result"], language="text")
                        col_a, col_b = st.columns(2)
                        with col_a:
                            if st.button("💾 حفظ الهجين", key="save_hyb"):
                                add_prompt(st.session_state["hybrid_result"], score=5.0, source="crossover")
                                del st.session_state["hybrid_result"]
                                st.rerun()
                        with col_b:
                            if st.button("🎨 تجربة", key="try_hyb"):
                                st.session_state["quick_prompt"] = st.session_state["hybrid_result"]
                                st.session_state["quick_tab"] = 2
                                st.rerun()
                else:
                    st.warning("⚠️ تحتاج إلى أمرين على الأقل للتهجين")
        else:
            st.warning("⚠️ أضف أوامر أولاً باستخدام تبويب 'إدارة الأوامر'")
    
    # ===== التبويب 3: توليد سريع =====
    with tab3:
        st.subheader("🎨 توليد سريع باستخدام أمر مخصص")
        
        # استخدام أمر موجود أو جديد
        use_existing = st.checkbox("استخدام أمر من القائمة", key="use_existing")
        if use_existing and prompts:
            selected = st.selectbox("اختر أمراً:", [f"{p['id']}: {p['text'][:80]}..." for p in prompts], key="quick_select")
            if selected:
                selected_id = int(selected.split(":")[0])
                selected_prompt = next(p for p in prompts if p["id"] == selected_id)
                quick_prompt = st.text_area("نص الأمر:", value=selected_prompt["text"], height=80, key="quick_prompt_display")
            else:
                quick_prompt = st.text_area("أو اكتب أمراً جديداً:", height=80, key="quick_prompt_new")
        else:
            quick_prompt = st.text_area("اكتب أمر التوليد:", height=80, key="quick_prompt_new")
        
        content_type = st.radio("نوع المحتوى:", ["🖼️ صورة", "🎬 فيديو"], horizontal=True, key="quick_type")
        
        if st.button("🚀 توليد", key="btn_quick_generate"):
            if quick_prompt.strip():
                with st.spinner(f"جاري توليد {'صورة' if 'صورة' in content_type else 'فيديو'}..."):
                    time.sleep(1.5)  # محاكاة
                    st.success("✅ تم التوليد (محاكاة)")
                    st.info(f"الأمر المستخدم:\n{quick_prompt}")
                    # هنا يمكن إضافة استدعاء المولدات الحقيقية لاحقاً
            else:
                st.error("❌ الرجاء إدخال أمر")
    
    # ===== التبويب 4: إحصائيات =====
    with tab4:
        st.subheader("📊 إحصائيات الأوامر")
        
        if prompts:
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("إجمالي الأوامر", len(prompts))
            with col2:
                avg_score = sum(p["score"] for p in prompts) / len(prompts)
                st.metric("متوسط الدرجة", f"{avg_score:.2f}")
            with col3:
                top_score = max(p["score"] for p in prompts)
                st.metric("أعلى درجة", f"{top_score:.2f}")
            
            st.divider()
            
            # أفضل 5 أوامر
            st.subheader("🏆 أفضل 5 أوامر")
            top = sorted(prompts, key=lambda x: x["score"], reverse=True)[:5]
            for i, p in enumerate(top, 1):
                st.markdown(f"{i}. **[{p['score']:.1f}]** {p['text'][:100]}...")
            
            # أسوأ 5 أوامر
            st.subheader("📉 أسوأ 5 أوامر (مقترحة للتطوير)")
            bottom = sorted(prompts, key=lambda x: x["score"])[:5]
            for i, p in enumerate(bottom, 1):
                st.markdown(f"{i}. **[{p['score']:.1f}]** {p['text'][:100]}...")
        else:
            st.info("📭 لا توجد بيانات كافية")

# ========== إضافة التبويب إلى القائمة الرئيسية ==========
# تعديل قائمة الصفحات في الشريط الجانبي
# البحث عن مكان الـ radio وإضافة خيار جديد



# ========== نظام تطور الأوامر (Prompt Evolution System) ==========
import json
import random
import re
from pathlib import Path
from datetime import datetime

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

def update_prompt_score(prompt_id, new_score):
    prompts = load_prompts()
    for p in prompts:
        if p["id"] == prompt_id:
            p["score"] = new_score
            p["uses"] = p.get("uses", 0) + 1
            break
    save_prompts(prompts)

def delete_prompt(prompt_id):
    prompts = load_prompts()
    prompts = [p for p in prompts if p["id"] != prompt_id]
    save_prompts(prompts)

def mutate_prompt(prompt_text):
    mutations = [
        lambda p: p.replace("satisfying", "oddly satisfying"),
        lambda p: p.replace("smooth", "fast and smooth"),
        lambda p: p + " slow motion at the end.",
        lambda p: p + " neon lighting, dark background.",
        lambda p: p.replace("colorful", "pastel"),
        lambda p: "Start with a zoom-in. " + p,
        lambda p: p + " cinematic lighting, 4k resolution.",
        lambda p: p + " dark gradient background, soft shadows.",
        lambda p: p.replace("loop", "seamless infinite loop"),
    ]
    return random.choice(mutations)(prompt_text)

def crossover_prompt(p1_text, p2_text):
    words1 = p1_text.split()
    words2 = p2_text.split()
    if len(words1) < 3 or len(words2) < 3:
        return p1_text
    mid1 = len(words1) // 2
    mid2 = len(words2) // 2
    return " ".join(words1[:mid1] + words2[mid2:])

# ========== صفحة تطور الأوامر ==========
    st.header("🧬 تطور الأوامر (Prompt Evolution)")
    st.markdown("إدارة وتطوير أوامر توليد الصور والفيديوهات")
    
    prompts = load_prompts()
    
    tab1, tab2, tab3, tab4 = st.tabs(["📋 إدارة الأوامر", "🧬 طفرات وتهجين", "🎨 توليد سريع", "📊 إحصائيات"])
    
    # تبويب 1: إدارة الأوامر
    with tab1:
        st.subheader("📋 إدارة الأوامر")
        
        with st.expander("➕ إضافة أمر جديد", expanded=False):
            new_text = st.text_area("نص الأمر:", height=80, key="new_prompt_text")
            new_score = st.slider("الدرجة الأولية:", 0.0, 10.0, 5.0, 0.5, key="new_prompt_score")
            if st.button("💾 إضافة وحفظ", key="btn_add_prompt"):
                if new_text.strip():
                    add_prompt(new_text, new_score)
                    st.success("✅ تمت الإضافة")
                    st.rerun()
                else:
                    st.error("❌ الرجاء إدخال نص")
        
        if prompts:
            search = st.text_input("🔍 بحث:", placeholder="كلمة في الأمر...", key="prompt_search")
            filtered = [p for p in prompts if search.lower() in p["text"].lower()] if search else prompts
            
            for p in filtered:
                col1, col2, col3 = st.columns([4, 1, 1])
                with col1:
                    st.markdown(f"**{p['text'][:120]}...**" if len(p['text']) > 120 else f"**{p['text']}**")
                    st.caption(f"🆔 {p['id']} | درجة: {p['score']:.1f} | استخدامات: {p.get('uses', 0)}")
                with col2:
                    new_val = st.number_input("درجة", value=float(p["score"]), step=0.5, key=f"score_{p['id']}", label_visibility="collapsed")
                    if new_val != p["score"]:
                        update_prompt_score(p["id"], new_val)
                        st.rerun()
                with col3:
                    if st.button("🗑️", key=f"del_{p['id']}"):
                        delete_prompt(p["id"])
                        st.rerun()
                st.divider()
        else:
            st.info("📭 لا توجد أوامر. أضف أمراً جديداً باستخدام القائمة أعلاه.")
    
    # تبويب 2: طفرات وتهجين
    with tab2:
        st.subheader("🧬 توليد أوامر جديدة")
        
        if len(prompts) >= 1:
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("**🎲 الطفرة (Mutation)**")
                source = st.selectbox("اختر أمراً:", [f"{p['id']}: {p['text'][:60]}..." for p in prompts], key="mutation_source")
                if st.button("🔄 توليد طفرة", key="btn_mutate"):
                    source_id = int(source.split(":")[0])
                    source_prompt = next(p for p in prompts if p["id"] == source_id)
                    mutated = mutate_prompt(source_prompt["text"])
                    st.session_state["mutated_result"] = mutated
                    st.success("✅ تم توليد الطفرة")
                
                if "mutated_result" in st.session_state:
                    st.code(st.session_state["mutated_result"], language="text")
                    col_a, col_b = st.columns(2)
                    with col_a:
                        if st.button("💾 حفظ الطفرة", key="save_mut"):
                            add_prompt(st.session_state["mutated_result"], score=5.0, source="mutation")
                            del st.session_state["mutated_result"]
                            st.rerun()
            
            with col2:
                st.markdown("**🧬 التهجين (Crossover)**")
                if len(prompts) >= 2:
                    parent1 = st.selectbox("الأمر الأول:", [f"{p['id']}: {p['text'][:60]}..." for p in prompts], key="parent1")
                    parent2 = st.selectbox("الأمر الثاني:", [f"{p['id']}: {p['text'][:60]}..." for p in prompts], key="parent2")
                    if st.button("🔀 تهجين", key="btn_cross"):
                        p1_id = int(parent1.split(":")[0])
                        p2_id = int(parent2.split(":")[0])
                        p1 = next(p for p in prompts if p["id"] == p1_id)
                        p2 = next(p for p in prompts if p["id"] == p2_id)
                        hybrid = crossover_prompt(p1["text"], p2["text"])
                        st.session_state["hybrid_result"] = hybrid
                        st.success("✅ تم التهجين")
                    
                    if "hybrid_result" in st.session_state:
                        st.code(st.session_state["hybrid_result"], language="text")
                        if st.button("💾 حفظ الهجين", key="save_hyb"):
                            add_prompt(st.session_state["hybrid_result"], score=5.0, source="crossover")
                            del st.session_state["hybrid_result"]
                            st.rerun()
                else:
                    st.warning("⚠️ تحتاج إلى أمرين على الأقل للتهجين")
        else:
            st.warning("⚠️ أضف أوامر أولاً باستخدام تبويب 'إدارة الأوامر'")
    
    # تبويب 3: توليد سريع
    with tab3:
        st.subheader("🎨 توليد سريع")
        
        use_existing = st.checkbox("استخدام أمر من القائمة", key="use_existing")
        if use_existing and prompts:
            selected = st.selectbox("اختر أمراً:", [f"{p['id']}: {p['text'][:80]}..." for p in prompts], key="quick_select")
            if selected:
                selected_id = int(selected.split(":")[0])
                selected_prompt = next(p for p in prompts if p["id"] == selected_id)
                quick_prompt = st.text_area("نص الأمر:", value=selected_prompt["text"], height=80, key="quick_prompt_display")
            else:
                quick_prompt = st.text_area("اكتب أمراً:", height=80, key="quick_prompt_new")
        else:
            quick_prompt = st.text_area("اكتب أمر التوليد:", height=80, key="quick_prompt_new")
        
        content_type = st.radio("نوع المحتوى:", ["🖼️ صورة", "🎬 فيديو"], horizontal=True, key="quick_type")
        
        if st.button("🚀 توليد", key="btn_quick_generate"):
            if quick_prompt.strip():
                with st.spinner(f"جاري توليد {'صورة' if 'صورة' in content_type else 'فيديو'}..."):
                    import time
                    time.sleep(1)
                    st.success("✅ تم التوليد")
                    st.info(f"الأمر المستخدم:\n{quick_prompt}")
            else:
                st.error("❌ الرجاء إدخال أمر")
    
    # تبويب 4: إحصائيات
    with tab4:
        st.subheader("📊 إحصائيات")
        
        if prompts:
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("إجمالي الأوامر", len(prompts))
            with col2:
                avg_score = sum(p["score"] for p in prompts) / len(prompts)
                st.metric("متوسط الدرجة", f"{avg_score:.2f}")
            with col3:
                top_score = max(p["score"] for p in prompts)
                st.metric("أعلى درجة", f"{top_score:.2f}")
            
            st.divider()
            st.subheader("🏆 أفضل 5 أوامر")
            top = sorted(prompts, key=lambda x: x["score"], reverse=True)[:5]
            for i, p in enumerate(top, 1):
                st.markdown(f"{i}. **[{p['score']:.1f}]** {p['text'][:100]}...")
            
            st.subheader("📉 أسوأ 5 أوامر")
            bottom = sorted(prompts, key=lambda x: x["score"])[:5]
            for i, p in enumerate(bottom, 1):
                st.markdown(f"{i}. **[{p['score']:.1f}]** {p['text'][:100]}...")
        else:
            st.info("📭 لا توجد بيانات")




