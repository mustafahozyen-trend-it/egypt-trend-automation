"""
واجهة إدارة نظام تطور الأوامر (Prompt Evolution UI)
- إدارة الأوامر
- توليد صور وفيديوهات
- نشر ومتابعة الأداء
- دوائر التعلم التلقائي
"""

import streamlit as st
import pandas as pd
import json
import random
import re
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any
import plotly.express as px

# ========== إعداد الصفحة ==========
st.set_page_config(
    page_title="Prompt Evolution System",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ========== تحميل البيانات ==========
@st.cache_data(ttl=10)
def load_prompts():
    path = Path("data/prompts/pool.json")
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return []

@st.cache_data(ttl=10)
def load_evolution_history():
    history_dir = Path("data/evolution_history")
    if not history_dir.exists():
        return []
    histories = []
    for f in sorted(history_dir.glob("generation_*.json")):
        histories.append(json.loads(f.read_text(encoding="utf-8")))
    return histories

@st.cache_data(ttl=10)
def load_generated_assets():
    assets_dir = Path("data/generated")
    if not assets_dir.exists():
        return []
    assets = []
    for f in assets_dir.glob("*.json"):
        assets.append(json.loads(f.read_text(encoding="utf-8")))
    return sorted(assets, key=lambda x: x.get("created_at", ""), reverse=True)

# ========== دوال المساعدة ==========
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
        "created_at": datetime.now().isoformat(),
        "versions": [{"text": text, "score": score, "created_at": datetime.now().isoformat()}]
    })
    save_prompts(prompts)
    return new_id

def update_prompt(prompt_id, new_text, new_score):
    prompts = load_prompts()
    for p in prompts:
        if p["id"] == prompt_id:
            # حفظ الإصدار القديم في history
            if "versions" not in p:
                p["versions"] = []
            p["versions"].append({
                "text": p["text"],
                "score": p["score"],
                "created_at": datetime.now().isoformat()
            })
            p["text"] = new_text
            p["score"] = new_score
            break
    save_prompts(prompts)

def delete_prompt(prompt_id):
    prompts = load_prompts()
    prompts = [p for p in prompts if p["id"] != prompt_id]
    save_prompts(prompts)

def mutate_prompt(prompt_text):
    """توليد طفرة من أمر موجود"""
    mutations = [
        lambda p: p.replace("satisfying", "oddly satisfying"),
        lambda p: p.replace("smooth", "fast and smooth"),
        lambda p: p + " slow motion at the end.",
        lambda p: p + " neon lighting, dark background.",
        lambda p: p.replace("colorful", "pastel"),
        lambda p: "Start with a zoom-in. " + p,
        lambda p: p + " cinematic lighting, 4k resolution.",
        lambda p: p.replace("loop", "continuous seamless loop"),
        lambda p: p[:len(p)//2] + " [NEW EFFECT] " + p[len(p)//2:],
    ]
    return random.choice(mutations)(prompt_text)

def crossover_prompt(p1_text, p2_text):
    """تهجين أمرين"""
    words1 = p1_text.split()
    words2 = p2_text.split()
    if len(words1) < 3 or len(words2) < 3:
        return p1_text
    mid1 = len(words1) // 2
    mid2 = len(words2) // 2
    child = " ".join(words1[:mid1] + words2[mid2:])
    return child if len(child) > 20 else p1_text

def generate_content(prompt_text, content_type="image"):
    """محاكاة توليد محتوى (سيتم ربطه بمولدات حقيقية لاحقاً)"""
    with st.spinner(f"جاري توليد {content_type}..."):
        time.sleep(1.5)  # محاكاة وقت التوليد
        return {
            "success": True,
            "prompt": prompt_text,
            "type": content_type,
            "created_at": datetime.now().isoformat(),
            "file_path": f"data/generated/{content_type}_{int(time.time())}.png"
        }

# ========== واجهة المستخدم ==========
st.title("🧬 Prompt Evolution System")
st.markdown("إدارة وتطوير أوامر توليد الصور والفيديوهات مع دائرة تعلم تلقائي")

# ========== الشريط الجانبي ==========
with st.sidebar:
    st.header("🎮 لوحة التحكم")
    page = st.radio("انتقل إلى", [
        "📋 إدارة الأوامر",
        "🧬 دورة التطور",
        "🎨 توليد المحتوى",
        "📊 الأداء والتحليلات",
        "⚙️ الإعدادات"
    ])
    
    st.divider()
    st.caption(f"📅 آخر تحديث: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    st.caption(f"📦 قاعدة الأوامر: {len(load_prompts())} أمر")

# ========== صفحة إدارة الأوامر ==========
if page == "📋 إدارة الأوامر":
    st.header("📋 إدارة الأوامر")
    
    # إضافة أمر جديد
    with st.expander("➕ إضافة أمر جديد", expanded=False):
        col1, col2 = st.columns([3, 1])
        with col1:
            new_prompt_text = st.text_area("نص الأمر:", height=100)
        with col2:
            new_score = st.slider("الدرجة الأولية:", 0.0, 10.0, 5.0, 0.5)
        if st.button("💾 إضافة الأمر", type="primary"):
            if new_prompt_text.strip():
                add_prompt(new_prompt_text, new_score)
                st.success("✅ تمت الإضافة بنجاح")
                st.rerun()
            else:
                st.error("❌ الرجاء إدخال نص الأمر")
    
    # عرض الأوامر
    prompts = load_prompts()
    if prompts:
        # فلترة وفرز
        col1, col2 = st.columns([2, 1])
        with col1:
            filter_text = st.text_input("🔍 فلترة:", placeholder="بحث في نصوص الأوامر...")
        with col2:
            sort_by = st.selectbox("ترتيب حسب:", ["الدرجة (تنازلي)", "الدرجة (تصاعدي)", "الأحدث", "الأقدم", "الأكثر استخداماً"])
        
        filtered = [p for p in prompts if filter_text.lower() in p["text"].lower()] if filter_text else prompts
        
        if sort_by == "الدرجة (تنازلي)":
            filtered = sorted(filtered, key=lambda x: x["score"], reverse=True)
        elif sort_by == "الدرجة (تصاعدي)":
            filtered = sorted(filtered, key=lambda x: x["score"])
        elif sort_by == "الأحدث":
            filtered = sorted(filtered, key=lambda x: x.get("created_at", ""), reverse=True)
        elif sort_by == "الأقدم":
            filtered = sorted(filtered, key=lambda x: x.get("created_at", ""))
        elif sort_by == "الأكثر استخداماً":
            filtered = sorted(filtered, key=lambda x: x.get("uses", 0), reverse=True)
        
        # عرض الجدول
        for p in filtered:
            with st.container():
                col1, col2, col3, col4 = st.columns([4, 1, 1, 1])
                with col1:
                    st.markdown(f"**{p['text'][:150]}...**" if len(p['text']) > 150 else f"**{p['text']}**")
                    st.caption(f"🆔 ID: {p['id']} | 📁 مصدر: {p.get('source', 'manual')} | 📅 {p.get('created_at', '')[:10]}")
                with col2:
                    new_score = st.number_input(f"درجة", value=float(p["score"]), step=0.5, key=f"score_{p['id']}", label_visibility="collapsed")
                    if new_score != p["score"]:
                        update_prompt(p["id"], p["text"], new_score)
                        st.rerun()
                with col3:
                    if st.button("✏️ تعديل", key=f"edit_{p['id']}"):
                        st.session_state[f"editing_{p['id']}"] = not st.session_state.get(f"editing_{p['id']}", False)
                with col4:
                    if st.button("🗑️ حذف", key=f"del_{p['id']}"):
                        delete_prompt(p['id'])
                        st.rerun()
                
                if st.session_state.get(f"editing_{p['id']}", False):
                    new_text = st.text_area("تعديل النص:", value=p["text"], key=f"edit_text_{p['id']}")
                    if st.button("💾 حفظ التعديل", key=f"save_{p['id']}"):
                        update_prompt(p["id"], new_text, p["score"])
                        st.session_state[f"editing_{p['id']}"] = False
                        st.rerun()
                st.divider()
    else:
        st.info("📭 لا توجد أوامر حالياً. أضف أمراً جديداً باستخدام القائمة أعلاه.")

# ========== صفحة دورة التطور ==========
elif page == "🧬 دورة التطور":
    st.header("🧬 دورة التطور")
    st.markdown("توليد أوامر جديدة من الأوامر الحالية باستخدام الطفرات والتهجين")
    
    prompts = load_prompts()
    if len(prompts) < 2:
        st.warning("⚠️ تحتاج إلى أمرين على الأقل لبدء دورة التطور")
    else:
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("🎲 الطفرات (Mutation)")
            mutation_source = st.selectbox("اختر أمراً للتطوير:", [f"{p['id']}: {p['text'][:50]}..." for p in prompts])
            if st.button("🔄 توليد طفرة"):
                source_id = int(mutation_source.split(":")[0])
                source = next(p for p in prompts if p["id"] == source_id)
                mutated = mutate_prompt(source["text"])
                st.session_state["mutated_prompt"] = mutated
                st.success("✅ تم توليد الطفرة")
        
        with col2:
            st.subheader("🧬 التهجين (Crossover)")
            parent1 = st.selectbox("الأمر الأول:", [f"{p['id']}: {p['text'][:50]}..." for p in prompts], key="parent1")
            parent2 = st.selectbox("الأمر الثاني:", [f"{p['id']}: {p['text'][:50]}..." for p in prompts], key="parent2")
            if st.button("🔀 تهجين"):
                p1_id = int(parent1.split(":")[0])
                p2_id = int(parent2.split(":")[0])
                p1 = next(p for p in prompts if p["id"] == p1_id)
                p2 = next(p for p in prompts if p["id"] == p2_id)
                hybrid = crossover_prompt(p1["text"], p2["text"])
                st.session_state["hybrid_prompt"] = hybrid
                st.success("✅ تم التهجين")
        
        st.divider()
        
        # عرض النتائج
        st.subheader("📝 النتائج")
        
        if "mutated_prompt" in st.session_state:
            st.markdown("**الطفرة:**")
            st.code(st.session_state["mutated_prompt"], language="text")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("💾 حفظ الطفرة", key="save_mutation"):
                    add_prompt(st.session_state["mutated_prompt"], score=5.0, source="mutation")
                    del st.session_state["mutated_prompt"]
                    st.rerun()
            with col2:
                if st.button("🎨 تجربة الطفرة", key="try_mutation"):
                    st.session_state["gen_prompt"] = st.session_state["mutated_prompt"]
                    st.session_state["page"] = "🎨 توليد المحتوى"
                    st.rerun()
        
        if "hybrid_prompt" in st.session_state:
            st.markdown("**الهجين:**")
            st.code(st.session_state["hybrid_prompt"], language="text")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("💾 حفظ الهجين", key="save_hybrid"):
                    add_prompt(st.session_state["hybrid_prompt"], score=5.0, source="crossover")
                    del st.session_state["hybrid_prompt"]
                    st.rerun()
            with col2:
                if st.button("🎨 تجربة الهجين", key="try_hybrid"):
                    st.session_state["gen_prompt"] = st.session_state["hybrid_prompt"]
                    st.session_state["page"] = "🎨 توليد المحتوى"
                    st.rerun()

# ========== صفحة توليد المحتوى ==========
elif page == "🎨 توليد المحتوى":
    st.header("🎨 توليد المحتوى")
    
    prompts = load_prompts()
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        # اختيار الأمر
        prompt_options = [f"{p['id']}: {p['text'][:80]}... (درجة: {p['score']})" for p in prompts]
        if prompt_options:
            selected = st.selectbox("اختر أمراً للتوليد:", ["-- جديد --"] + prompt_options)
            
            if selected == "-- جديد --":
                prompt_text = st.text_area("أو اكتب أمراً جديداً:", height=100)
                if st.button("➕ إضافة وحفظ"):
                    if prompt_text.strip():
                        add_prompt(prompt_text)
                        st.rerun()
            else:
                selected_id = int(selected.split(":")[0])
                selected_prompt = next(p for p in prompts if p["id"] == selected_id)
                prompt_text = selected_prompt["text"]
                st.text_area("نص الأمر:", value=prompt_text, height=100, key="display_prompt")
        else:
            prompt_text = st.text_area("اكتب أمراً للتوليد:", height=100)
        
        # نوع المحتوى
        content_type = st.radio("نوع المحتوى:", ["🖼️ صورة", "🎬 فيديو"], horizontal=True)
        
        if st.button("🚀 توليد", type="primary"):
            if prompt_text.strip():
                result = generate_content(prompt_text, "image" if "صورة" in content_type else "video")
                if result["success"]:
                    st.session_state["generated_result"] = result
                    st.success("✅ تم التوليد بنجاح")
            else:
                st.error("❌ الرجاء إدخال أمر للتوليد")
    
    with col2:
        st.subheader("📊 إحصائيات التوليد")
        assets = load_generated_assets()
        st.metric("إجمالي المحتوى المولد", len(assets))
        st.metric("أوامر نشطة", len(prompts))
        
        if assets:
            last_asset = assets[0]
            st.caption(f"آخر توليد: {last_asset.get('created_at', '')[:16]}")
    
    # عرض النتيجة
    if "generated_result" in st.session_state:
        st.divider()
        st.subheader("🖼️ النتيجة")
        result = st.session_state["generated_result"]
        st.json(result)
        
        # تحديث درجة الأمر المستخدم
        if selected != "-- جديد --" and selected_id:
            if st.button("⭐ تحديث درجة هذا الأمر بناءً على الأداء"):
                new_score = st.slider("الدرجة الجديدة:", 0.0, 10.0, 5.0, 0.5)
                update_prompt(selected_id, selected_prompt["text"], new_score)
                st.success("✅ تم تحديث الدرجة")

# ========== صفحة الأداء والتحليلات ==========
elif page == "📊 الأداء والتحليلات":
    st.header("📊 الأداء والتحليلات")
    
    prompts = load_prompts()
    history = load_evolution_history()
    
    if prompts:
        # إحصائيات سريعة
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("إجمالي الأوامر", len(prompts))
        with col2:
            avg_score = sum(p["score"] for p in prompts) / len(prompts)
            st.metric("متوسط الدرجة", f"{avg_score:.2f}")
        with col3:
            top_score = max(p["score"] for p in prompts)
            st.metric("أعلى درجة", f"{top_score:.2f}")
        with col4:
            total_uses = sum(p.get("uses", 0) for p in prompts)
            st.metric("إجمالي الاستخدامات", total_uses)
        
        st.divider()
        
        # توزيع الدرجات
        st.subheader("📈 توزيع الدرجات")
        df = pd.DataFrame(prompts)
        fig = px.histogram(df, x="score", nbins=20, title="توزيع الأوامر حسب الدرجة")
        st.plotly_chart(fig, use_container_width=True)
        
        # أفضل الأوامر
        st.subheader("🏆 أفضل 10 أوامر")
        top = sorted(prompts, key=lambda x: x["score"], reverse=True)[:10]
        for i, p in enumerate(top, 1):
            st.markdown(f"{i}. **[{p['score']:.1f}]** {p['text'][:100]}...")
        
        # أسوأ الأوامر (للتحسين)
        st.subheader("📉 أسوأ 5 أوامر (مقترحة للتطوير)")
        bottom = sorted(prompts, key=lambda x: x["score"])[:5]
        for i, p in enumerate(bottom, 1):
            st.markdown(f"{i}. **[{p['score']:.1f}]** {p['text'][:100]}...")
        
        # تاريخ التطور
        if history:
            st.subheader("📜 تاريخ الأجيال")
            history_df = pd.DataFrame([{
                "الجيل": h.get("generation", 0),
                "عدد الأوامر": len(h.get("prompts", [])),
                "متوسط الدرجة": h.get("avg_score", 0),
                "التاريخ": h.get("created_at", "")[:16]
            } for h in history[-10:]])
            st.dataframe(history_df, use_container_width=True)
    else:
        st.info("📭 لا توجد بيانات كافية للتحليل")

# ========== صفحة الإعدادات ==========
elif page == "⚙️ الإعدادات":
    st.header("⚙️ الإعدادات")
    
    st.subheader("⚙️ إعدادات التوليد")
    default_model = st.selectbox("نموذج التوليد الافتراضي:", ["Stable Diffusion", "DALL-E", "Midjourney", "Runway Gen-2"])
    st.number_input("الحد الأقصى للأوامر في القاعدة:", min_value=10, max_value=1000, value=100)
    st.number_input("عدد الطفرات لكل جيل:", min_value=1, max_value=20, value=5)
    
    st.divider()
    
    st.subheader("📊 إعدادات التعلم")
    st.slider("عتبة التفوق (top % للتكاثر):", 10, 50, 20)
    st.slider("عتبة الحذف (bottom % للإزالة):", 5, 30, 10)
    
    st.divider()
    
    st.subheader("🗄️ إدارة البيانات")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("📤 تصدير قاعدة الأوامر"):
            prompts = load_prompts()
            export_path = Path(f"data/prompts/export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
            export_path.write_text(json.dumps(prompts, indent=2, ensure_ascii=False), encoding="utf-8")
            st.success(f"✅ تم التصدير إلى {export_path}")
    with col2:
        if st.button("🗑️ مسح قاعدة الأوامر (تأكيد)", type="secondary"):
            if st.checkbox("أنا متأكد من رغبتي في مسح جميع الأوامر"):
                Path("data/prompts/pool.json").unlink(missing_ok=True)
                st.rerun()

# ========== تشغيل دورة تعلم تلقائي ==========
def run_learning_cycle():
    """تشغيل دورة تعلم واحدة"""
    prompts = load_prompts()
    if len(prompts) < 2:
        return
    
    # 1. اختيار أفضل الأوامر
    top = sorted(prompts, key=lambda x: x["score"], reverse=True)[:3]
    
    # 2. توليد أوامر جديدة
    new_prompts = []
    for p in top:
        for _ in range(2):
            new_prompts.append(mutate_prompt(p["text"]))
    
    # 3. تهجين
    if len(top) >= 2:
        new_prompts.append(crossover_prompt(top[0]["text"], top[1]["text"]))
    
    # 4. إضافة الأوامر الجديدة
    for np in new_prompts:
        add_prompt(np, score=3.0, source="auto_evolution")
    
    # 5. حذف الأسوأ
    bottom = sorted(prompts, key=lambda x: x["score"])[:3]
    for b in bottom:
        delete_prompt(b["id"])
    
    # 6. أرشفة الجيل
    generation_data = {
        "generation": len(load_evolution_history()) + 1,
        "created_at": datetime.now().isoformat(),
        "prompts": load_prompts(),
        "avg_score": sum(p["score"] for p in load_prompts()) / len(load_prompts())
    }
    archive_path = Path(f"data/evolution_history/generation_{generation_data['generation']}.json")
    archive_path.write_text(json.dumps(generation_data, indent=2, ensure_ascii=False), encoding="utf-8")
    
    return generation_data

# زر تشغيل الدورة في الشريط الجانبي
with st.sidebar:
    st.divider()
    if st.button("🔄 تشغيل دورة تعلم تلقائي", type="primary"):
        with st.spinner("جاري تشغيل دورة التعلم..."):
            result = run_learning_cycle()
        if result:
            st.success(f"✅ اكتملت دورة الجيل {result['generation']}")
            st.rerun()
        else:
            st.warning("⚠️ لا توجد أوامر كافية للتطور (تحتاج أمرين على الأقل)")

st.caption("🧬 نظام تطور الأوامر | يعمل مع pipeline.py و generators")
