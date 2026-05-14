from __future__ import annotations

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import aiohttp

from src.modules.artifact_store import ArtifactStore
from src.modules.config_manager import get_config
from src.modules.human_review_gate import HumanReviewGate
from src.modules.logger import get_logger
from src.pipeline import Pipeline

logger = get_logger("telegram_control_bot")


class TelegramControlBot:
    def __init__(self, token: str, chat_id: str):
        self.config = get_config()
        self.token = token
        self.chat_id = str(chat_id)
        self.api_url = f"https://api.telegram.org/bot{token}"
        self.last_update_id = 0

        self.mode = "cheap"
        self.paid_calls_allowed = False
        self.video_enabled = False
        self.emergency_stop = False

        self.artifact_store = ArtifactStore(str(self.config.storage_base_path))
        self.human_review_gate = HumanReviewGate()

    async def start(self) -> None:
        logger.info("Telegram Control Bot started")
        await self._send("🤖 Telegram Control Bot v3 اشتغل.\nاكتب /help")

        while True:
            try:
                updates = await self._get_updates()

                for update in updates:
                    self.last_update_id = update.get("update_id", self.last_update_id)

                    message = update.get("message", {})
                    chat = message.get("chat", {})
                    text = message.get("text", "")

                    if not text:
                        continue

                    if str(chat.get("id")) != self.chat_id:
                        logger.warning(f"Unauthorized chat tried to use bot: {chat.get('id')}")
                        continue

                    logger.info(f"Received command: {text}")
                    await self._handle_message(text)

            except Exception as e:
                logger.error(f"Telegram Control Bot error: {e}", exc_info=True)
                await self._send(f"⚠️ Bot error: {e}")

            await asyncio.sleep(2)

    async def _get_updates(self) -> list[dict[str, Any]]:
        url = f"{self.api_url}/getUpdates"
        params = {
            "offset": self.last_update_id + 1,
            "timeout": 5,
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get("result", [])

                error = await resp.text()
                logger.error(f"Telegram getUpdates failed: {resp.status} {error[:300]}")
                return []

    async def _send(self, text: str) -> None:
        url = f"{self.api_url}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": text[:3900],
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload) as resp:
                if resp.status != 200:
                    error = await resp.text()
                    logger.error(f"Telegram sendMessage failed: {resp.status} {error[:300]}")

    async def _send_photo(self, file_path: Path, caption: str = "") -> None:
        if not file_path.exists():
            await self._send(f"❌ الصورة غير موجودة:\n{file_path}")
            return

        url = f"{self.api_url}/sendPhoto"

        data = aiohttp.FormData()
        data.add_field("chat_id", self.chat_id)
        data.add_field(
            "photo",
            open(file_path, "rb"),
            filename=file_path.name,
            content_type="image/png",
        )
        if caption:
            data.add_field("caption", caption[:1000])

        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=data) as resp:
                if resp.status != 200:
                    error = await resp.text()
                    logger.error(f"Telegram sendPhoto failed: {resp.status} {error[:300]}")
                    await self._send(f"❌ فشل إرسال الصورة: {error[:200]}")

    async def _handle_message(self, text: str) -> None:
        normalized = text.strip().lower()
        intent, args = self._detect_intent(normalized)

        if intent == "help":
            await self._help()

        elif intent == "status":
            await self._status()

        elif intent == "run_dry":
            await self._run_pipeline(dry_run=True)

        elif intent == "run_production":
            await self._run_pipeline(dry_run=False)

        elif intent == "cost_status":
            await self._cost_status()

        elif intent == "cost_block_paid":
            self.paid_calls_allowed = False
            self.mode = "cheap"
            await self._send("✅ تم منع كل التكاليف المدفوعة وتفعيل الوضع الاقتصادي.")

        elif intent == "cost_allow_once":
            self.paid_calls_allowed = True
            await self._send("⚠️ تم السماح بتكلفة مدفوعة مرة واحدة. راقب التشغيل القادم.")

        elif intent == "trends_top":
            await self._trends_top(limit=args.get("limit", 10))

        elif intent == "safety_report":
            await self._send_last_json_summary("safety_check.json", "🛡️ آخر تقرير سلامة")

        elif intent == "content_prompt":
            await self._content_prompt()

        elif intent == "image_last":
            await self._image_last()

        elif intent == "image_regenerate":
            await self._send(
                "🖼️ إعادة توليد الصورة تحتاج تشغيل Production جديد حاليًا.\n"
                "استخدم: /run production"
            )

        elif intent == "video_enable":
            self.video_enabled = True
            await self._send(
                "⚠️ تم تفعيل الفيديو.\n"
                "ملاحظة: الـ Pipeline لن يحاول توليد فيديو إلا إذا كان القرار ليس image_only."
            )

        elif intent == "video_disable":
            self.video_enabled = False
            await self._send("✅ تم تعطيل الفيديو. لن يتم استدعاء Runway أو أي Video API.")

        elif intent == "telegram_test":
            await self._send("✅ Telegram test OK. البوت يرسل ويستقبل بنجاح.")

        elif intent == "publish_channels":
            await self._publish_channels()

        elif intent == "files_last_run":
            await self._files_last_run()

        elif intent == "review_ideas":
            await self._review_ideas()

        elif intent == "approve_idea":
            await self._approve_idea(args.get("index", 1))

        elif intent == "reject_idea":
            await self._reject_idea(args.get("index", 1))

        elif intent == "reject_all":
            await self._reject_all()

        elif intent == "more_ideas":
            await self._send(
                "🔁 طلب بدائل مسجل.\n"
                "حاليًا شغّل /run dry أو /run production لإنتاج دفعة أفكار جديدة."
            )

        elif intent == "change_angle":
            await self._send(
                f"🎬 تغيير الزاوية إلى: {args.get('angle', 'غير محدد')}\n"
                "سيتم دعم تنفيذ الزاوية داخل Reach Engine في المرحلة القادمة."
            )

        elif intent == "approve_cost":
            self.paid_calls_allowed = True
            await self._send("✅ تمت الموافقة على التكلفة مؤقتًا.")

        elif intent == "reject_cost":
            self.paid_calls_allowed = False
            await self._send("✅ تم رفض التكلفة ومنع أي عمليات مدفوعة.")

        elif intent == "approve_video":
            self.video_enabled = True
            await self._send("✅ تمت الموافقة على الفيديو. استخدم /run production عند الحاجة.")

        elif intent == "reject_video":
            self.video_enabled = False
            await self._send("✅ تم رفض الفيديو وتعطيله.")

        elif intent == "approve_publish":
            await self._send("✅ تمت الموافقة على النشر. Publishing Queue سيتم ربطه في المرحلة القادمة.")

        elif intent == "reject_publish":
            await self._send("✅ تم رفض النشر.")

        elif intent == "emergency_stop":
            self.emergency_stop = True
            self.paid_calls_allowed = False
            self.video_enabled = False
            await self._send("🛑 تم تفعيل Emergency Stop: منع الدفع + منع الفيديو + إيقاف التشغيل من البوت.")

        else:
            await self._send("❓ لم أفهم الأمر.\nاكتب /help لعرض الأوامر.")

    def _detect_intent(self, text: str) -> tuple[str, dict[str, Any]]:
        if text in {"/start", "/help", "help", "مساعدة", "الاوامر", "الأوامر"}:
            return "help", {}

        if text in {"/status", "status", "اعرض الحالة", "الحالة", "حالة النظام"}:
            return "status", {}

        if text in {"/run dry", "/dryrun", "/dry-run", "شغل تجربة", "تشغيل تجربة", "اختبار"}:
            return "run_dry", {}

        if text in {"/run production", "/run", "شغل إنتاج", "شغل انتاج", "تشغيل إنتاج", "تشغيل انتاج"}:
            return "run_production", {}

        if text in {"/cost status", "/cost", "التكلفة", "اعرض التكلفة", "حالة التكلفة"}:
            return "cost_status", {}

        if text in {"/cost block-paid", "اقفل الدفع", "امنع التكلفة", "امنع الدفع", "اقفل كل التكاليف"}:
            return "cost_block_paid", {}

        if text in {"/cost allow-once", "اسمح بتكلفة مرة واحدة", "اسمح بالتكلفة مرة واحدة", "اسمح بالدفع مرة واحدة"}:
            return "cost_allow_once", {}

        if text in {"/trends top 10", "اعرض أفضل 10", "اعرض افضل 10", "هات أفضل 10 ترندات"}:
            return "trends_top", {"limit": 10}

        if text in {"/trends top 30", "اعرض أفضل 30", "اعرض افضل 30", "هات أفضل 30 ترند"}:
            return "trends_top", {"limit": 30}

        if text in {"/trends", "اعرض الترندات", "هات الترندات"}:
            return "trends_top", {"limit": 10}

        if text in {"/safety report", "اعرض تقرير السلامة", "تقرير السلامة", "السلامة"}:
            return "safety_report", {}

        if text in {"/content prompt", "اعرض البرومبت", "هات البرومبت", "البرومبت"}:
            return "content_prompt", {}

        if text in {"/image last", "اعرض آخر صورة", "اعرض اخر صورة", "آخر صورة", "اخر صورة"}:
            return "image_last", {}

        if text in {"/image regenerate", "أعد توليد الصورة", "اعد توليد الصورة", "جدد الصورة"}:
            return "image_regenerate", {}

        if text in {"/video enable", "فعل الفيديو", "فعّل الفيديو", "شغل الفيديو"}:
            return "video_enable", {}

        if text in {"/video disable", "امنع الفيديو", "عطل الفيديو", "عطّل الفيديو", "لا تستخدم فيديو"}:
            return "video_disable", {}

        if text in {"/telegram test", "اختبر تليجرام", "اختبار تليجرام"}:
            return "telegram_test", {}

        if text in {"/publish channels", "/channels", "اعرض قنوات النشر", "قنوات النشر"}:
            return "publish_channels", {}

        if text in {"/files last-run", "اعرض آخر تشغيل", "اعرض اخر تشغيل", "آخر تشغيل", "اخر تشغيل"}:
            return "files_last_run", {}

        if text in {"/review ideas", "اعرض الأفكار", "اعرض الافكار", "راجع الأفكار", "راجع الافكار"}:
            return "review_ideas", {}

        if text.startswith("/approve idea"):
            return "approve_idea", {"index": self._extract_last_int(text, default=1)}

        if text.startswith("اعتمد الفكرة"):
            return "approve_idea", {"index": self._extract_last_int(text, default=1)}

        if text.startswith("/reject idea"):
            return "reject_idea", {"index": self._extract_last_int(text, default=1)}

        if text.startswith("ارفض الفكرة"):
            return "reject_idea", {"index": self._extract_last_int(text, default=1)}

        if text in {"/reject all", "ارفض الكل", "ارفض كل الأفكار", "ارفض كل الافكار"}:
            return "reject_all", {}

        if text in {"/more ideas", "هات بدائل", "أفكار أخرى", "افكار اخرى"}:
            return "more_ideas", {}

        if text.startswith("/change angle"):
            return "change_angle", {"angle": text.replace("/change angle", "").strip()}

        if text.startswith("غير الزاوية"):
            return "change_angle", {"angle": text.replace("غير الزاوية", "").strip()}

        if text in {"/approve cost", "وافق على التكلفة", "وافق علي التكلفة"}:
            return "approve_cost", {}

        if text in {"/reject cost", "ارفض التكلفة"}:
            return "reject_cost", {}

        if text in {"/approve video", "وافق على الفيديو", "وافق علي الفيديو"}:
            return "approve_video", {}

        if text in {"/reject video", "ارفض الفيديو"}:
            return "reject_video", {}

        if text in {"/approve publish", "وافق على النشر", "وافق علي النشر"}:
            return "approve_publish", {}

        if text in {"/reject publish", "ارفض النشر"}:
            return "reject_publish", {}

        if text in {"/emergency stop", "أوقف كل شيء", "اوقف كل شيء", "طوارئ", "اقفل كل حاجة"}:
            return "emergency_stop", {}

        return "unknown", {}

    def _extract_last_int(self, text: str, default: int = 1) -> int:
        parts = text.strip().split()
        for part in reversed(parts):
            try:
                return int(part)
            except ValueError:
                continue
        return default

    async def _help(self) -> None:
        await self._send(
            "🤖 Telegram Control Bot v3\n\n"
            "تشغيل:\n"
            "/status\n"
            "/run dry\n"
            "/run production\n\n"
            "Human Review:\n"
            "/review ideas\n"
            "/approve idea 1\n"
            "/reject idea 1\n"
            "/reject all\n"
            "/more ideas\n"
            "/change angle comedy\n\n"
            "تكلفة وفيديو:\n"
            "/cost status\n"
            "/cost block-paid\n"
            "/cost allow-once\n"
            "/approve cost\n"
            "/reject cost\n"
            "/approve video\n"
            "/reject video\n"
            "/video enable\n"
            "/video disable\n\n"
            "محتوى وملفات:\n"
            "/trends top 10\n"
            "/safety report\n"
            "/content prompt\n"
            "/image last\n"
            "/files last-run\n"
            "/publish channels\n"
            "/emergency stop"
        )

    async def _status(self) -> None:
        pending = self.human_review_gate.load_pending_review()
        pending_status = pending.get("status") if isinstance(pending, dict) else "none"

        await self._send(
            "📊 حالة النظام:\n"
            "✅ البوت شغال\n"
            f"Mode: {self.mode}\n"
            f"Paid calls allowed: {self.paid_calls_allowed}\n"
            f"Video enabled: {self.video_enabled}\n"
            f"Emergency stop: {self.emergency_stop}\n"
            f"Pending review: {pending_status}\n"
            f"UTC: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}"
        )

    async def _run_pipeline(self, dry_run: bool) -> None:
        if self.emergency_stop:
            await self._send("🛑 التشغيل ممنوع لأن Emergency Stop مفعل.")
            return

        await self._send("🧪 تشغيل تجربة..." if dry_run else "🔥 تشغيل Production...")

        pipeline = Pipeline()
        pipeline.video_enabled = self.video_enabled

        result = await pipeline.execute(dry_run=dry_run)

        msg = (
            f"✅ انتهى التشغيل\n"
            f"Run ID: {result.run_id[:12]}\n"
            f"Status: {result.status.value}\n"
            f"Errors: {len(result.errors)}\n"
            f"Warnings: {len(result.warnings)}"
        )

        if result.selected_trend:
            msg += (
                f"\n\nTrend:\n{result.selected_trend.trend.title[:300]}\n"
                f"Score: {result.selected_trend.score.weighted_total:.3f}"
            )

        await self._send(msg)

    async def _review_ideas(self) -> None:
        pending = self.human_review_gate.load_pending_review()

        if not pending:
            latest = self._latest_run_dir()
            if latest:
                pending_path = latest / "pending_review.json"
                if pending_path.exists():
                    try:
                        pending = json.loads(pending_path.read_text(encoding="utf-8"))
                    except Exception:
                        pending = None

        if not pending:
            await self._send("❌ لا توجد أفكار في انتظار المراجعة.")
            return

        ideas = pending.get("ideas", [])
        if not ideas:
            await self._send("❌ ملف المراجعة موجود لكن لا يحتوي على أفكار.")
            return

        lines = [
            "🧠 أفكار في انتظار المراجعة",
            f"Run ID: {pending.get('run_id', 'unknown')}",
            f"Reason: {pending.get('reason', '')}",
            "",
        ]

        for i, idea in enumerate(ideas, 1):
            lines.append(
                f"{i}) {idea.get('idea_title', 'Untitled')}\n"
                f"Reach: {idea.get('reach_score', 'N/A')} | "
                f"Confidence: {idea.get('confidence_score', 'N/A')}\n"
                f"Trigger: {idea.get('primary_trigger', idea.get('human_trigger', 'N/A'))}\n"
                f"Stop: {str(idea.get('stop_power', ''))[:180]}\n"
            )

        lines.append("الأوامر:")
        lines.append("/approve idea 1")
        lines.append("/reject idea 1")
        lines.append("/reject all")
        lines.append("/more ideas")

        await self._send("\n".join(lines))

    async def _approve_idea(self, index: int) -> None:
        result = self.human_review_gate.approve_idea(index)

        if not result.get("success"):
            await self._send(f"❌ فشل الاعتماد: {result.get('error')}")
            return

        idea = result.get("approved_idea", {})
        await self._send(
            f"✅ تم اعتماد الفكرة رقم {index}\n\n"
            f"{idea.get('idea_title', 'Untitled')}\n"
            f"Reach: {idea.get('reach_score', 'N/A')}\n"
            f"Confidence: {idea.get('confidence_score', 'N/A')}\n\n"
            "شغّل /run production عند الاستعداد للتنفيذ."
        )

    async def _reject_idea(self, index: int) -> None:
        result = self.human_review_gate.reject_idea(index)

        if not result.get("success"):
            await self._send(f"❌ فشل الرفض: {result.get('error')}")
            return

        await self._send(f"✅ تم رفض الفكرة رقم {index}")

    async def _reject_all(self) -> None:
        result = self.human_review_gate.reject_all(reason="Rejected from Telegram")

        if not result.get("success"):
            await self._send(f"❌ فشل رفض الكل: {result.get('error')}")
            return

        await self._send(f"✅ تم رفض كل الأفكار. العدد: {result.get('rejected_count')}")

    async def _cost_status(self) -> None:
        await self._send(
            "💰 Cost Guard:\n"
            f"Mode: {self.mode}\n"
            f"Paid calls allowed: {self.paid_calls_allowed}\n"
            f"Video enabled: {self.video_enabled}\n"
            "ملاحظة: التنفيذ الحالي يمنع الفيديو إلا بتفعيل صريح."
        )

    def _runs_dir(self) -> Path:
        return Path(self.config.storage_base_path) / "runs"

    def _latest_run_dir(self) -> Path | None:
        runs_dir = self._runs_dir()
        if not runs_dir.exists():
            return None

        dirs = [p for p in runs_dir.iterdir() if p.is_dir()]
        if not dirs:
            return None

        return max(dirs, key=lambda p: p.stat().st_mtime)

    def _load_latest_json(self, filename: str) -> dict[str, Any] | list[Any] | None:
        latest = self._latest_run_dir()
        if not latest:
            return None

        path = latest / filename
        if not path.exists():
            return None

        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            logger.warning(f"Failed to read {path}: {e}")
            return None

    async def _trends_top(self, limit: int = 10) -> None:
        data = self._load_latest_json("scored_trends.json")
        if not isinstance(data, list):
            await self._send("❌ لا يوجد ملف scored_trends.json في آخر تشغيل.")
            return

        lines = [f"📈 أفضل {min(limit, len(data))} ترندات:"]
        for i, item in enumerate(data[:limit], 1):
            score = item.get("score", {}).get("weighted_total", 0)
            trend = item.get("trend", {})
            title = trend.get("title", "Untitled")
            lines.append(f"{i}. [{score:.3f}] {title[:80]}")

        await self._send("\n".join(lines))

    async def _send_last_json_summary(self, filename: str, title: str) -> None:
        data = self._load_latest_json(filename)
        if data is None:
            await self._send(f"❌ لا يوجد {filename} في آخر تشغيل.")
            return

        text = json.dumps(data, ensure_ascii=False, indent=2, default=str)
        await self._send(f"{title}:\n{text[:3500]}")

    async def _content_prompt(self) -> None:
        data = self._load_latest_json("content_package.json")
        if not isinstance(data, dict):
            await self._send("❌ لا يوجد content_package.json في آخر تشغيل.")
            return

        image_prompt = data.get("image_prompt", "")
        video_prompt = data.get("video_prompt", "")
        hook = data.get("hook", "")

        await self._send(
            "📝 آخر برومبت:\n\n"
            f"Hook:\n{hook[:500]}\n\n"
            f"Image Prompt:\n{image_prompt[:1000]}\n\n"
            f"Video Prompt:\n{video_prompt[:1000]}"
        )

    async def _image_last(self) -> None:
        images_dir = Path(self.config.storage_base_path) / "images"
        latest = images_dir / "latest.png"

        if latest.exists():
            await self._send_photo(latest, "🖼️ آخر صورة مولدة")
            return

        await self._send("❌ لم أجد latest.png داخل artifacts/images")

    async def _publish_channels(self) -> None:
        platforms = self.config.get("social_platforms", {})
        telegram_enabled = self.config.get("telegram.enabled", False)

        lines = ["📡 قنوات النشر:"]
        lines.append(f"Telegram: {'ON' if telegram_enabled else 'OFF'}")

        if isinstance(platforms, dict):
            for name, cfg in platforms.items():
                enabled = cfg.get("enabled", False) if isinstance(cfg, dict) else False
                lines.append(f"{name}: {'ON' if enabled else 'OFF'}")

        await self._send("\n".join(lines))

    async def _files_last_run(self) -> None:
        latest = self._latest_run_dir()
        if not latest:
            await self._send("❌ لا يوجد أي run محفوظ.")
            return

        files = sorted([p.name for p in latest.iterdir()])[:40]

        await self._send(
            f"📁 آخر Run:\n{latest.name}\n\n"
            "Files:\n" + "\n".join(files)
        )