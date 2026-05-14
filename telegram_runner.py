import asyncio

from src.modules.telegram_delivery import TelegramDelivery
from src.pipeline import Pipeline

async def main():
    tg = TelegramDelivery()
    pipeline = Pipeline()

    last_update_id = 0

    print("Telegram runner started...")

    while True:
        updates = await tg._get_updates(offset=last_update_id + 1)

        for update in updates:
            last_update_id = update.get("update_id", last_update_id)

            message = update.get("message", {})
            text = message.get("text", "").lower()

            if "run" in text:
                print("🔥 Trigger received from Telegram")
                await pipeline.execute()

        await asyncio.sleep(3)

if __name__ == "__main__":
    asyncio.run(main())