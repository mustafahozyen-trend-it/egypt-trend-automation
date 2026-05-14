import streamlit as st
import json
import random
from pathlib import Path
from datetime import datetime

st.set_page_config(page_title="🧬 نظام تطور الأوامر", layout="wide")
st.title("🧬 نظام تطور الأوامر - Prompt Evolution")

# ========== دوال النظام ==========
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

# ========== الواجهة ==========
menu = st.sidebar.radio("📌 القائمة", ["🏠 الرئيسية", "📋 إدارة الأوامر", "🧬 طفرات", "🎨 توليد", "📊 إحصائيات"])

if menu == "🏠 الرئيسية":
    st.header("🏠 نظام تطور الأوامر")
    st.markdown("""
    **ما يمكنك فعله:**
    - إضافة أوامر جديدة
    - تطوير الأوامر عبر الطفرات
    - توليد محتوى باستخدام الأوامر
    - متابعة الإحصائيات
    """)
    prompts = load_prompts()
    st.metric("📦 إجمالي الأوامر", len(prompts))

elif menu == "📋 إدارة الأوامر":
    st.header("📋 إدارة الأوامر")
    
    with st.expander("➕ إضافة أمر جديد"):
        new_text = st.text_area("نص الأمر:", height=80)
        new_score = st.slider("الدرجة:", 0.0, 10.0, 5.0)
        if st.button("💾 إضافة"):
            if new_text.strip():
                add_prompt(new_text, new_score)
                st.rerun()
    
    prompts = load_prompts()
    for p in prompts:
        col1, col2, col3 = st.columns([4, 1, 1])
        with col1:
            st.markdown(f"**ID {p['id']}:** {p['text'][:100]}...")
        with col2:
            new_val = st.number_input("درجة", value=float(p["score"]), step=0.5, key=f"score_{p['id']}", label_visibility="collapsed")
            if new_val != p["score"]:
                update_score(p["id"], new_val)
                st.rerun()
        with col3:
            if st.button("🗑️", key=f"del_{p['id']}"):
                delete_prompt(p["id"])
                st.rerun()
        st.divider()

elif menu == "🧬 طفرات":
    st.header("🧬 طفرات")
    prompts = load_prompts()
    if prompts:
        src = st.selectbox("اختر أمراً:", [f"{p['id']}: {p['text'][:50]}" for p in prompts])
        if st.button("🔄 توليد طفرة"):
            sid = int(src.split(":")[0])
            sp = next(p for p in prompts if p["id"] == sid)
            mutated = mutate_prompt(sp["text"])
            st.code(mutated)
            if st.button("💾 حفظ الطفرة"):
                add_prompt(mutated, 5.0, "mutation")
                st.rerun()
    else:
        st.warning("أضف أوامر أولاً")

elif menu == "🎨 توليد":
    st.header("🎨 توليد سريع")
    prompt = st.text_area("أمر التوليد:", height=80)
    if st.button("🚀 توليد"):
        if prompt.strip():
            with st.spinner("جاري..."):
                import time
                time.sleep(1)
                st.success("✅ تم التوليد")
                st.info(f"الأمر: {prompt}")
        else:
            st.error("أدخل أمراً")

elif menu == "📊 إحصائيات":
    st.header("📊 إحصائيات")
    prompts = load_prompts()
    if prompts:
        c1, c2, c3 = st.columns(3)
        c1.metric("📦 إجمالي الأوامر", len(prompts))
        avg = sum(p["score"] for p in prompts) / len(prompts)
        c2.metric("⭐ متوسط الدرجة", f"{avg:.2f}")
        c3.metric("🏆 أعلى درجة", f"{max(p['score'] for p in prompts):.2f}")
        
        st.subheader("🏆 أفضل 5 أوامر")
        for i, p in enumerate(sorted(prompts, key=lambda x: x["score"], reverse=True)[:5], 1):
            st.markdown(f"{i}. **[{p['score']:.1f}]** {p['text'][:80]}...")
    else:
        st.info("لا توجد بيانات")
