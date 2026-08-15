import asyncio
import re
from pyrogram import Client

# --- Telegram config ---
API_ID = 37222808
API_HASH = "1a3fffd60cab9a4b30358a3d6db65fbe"
PHONE_NUMBER = "+447450035092"
TARGET_BOT = "@telebrecheddb_bot"
TEST_USERNAME = "@RiteshYadav8650"  # Username to test

async def main():
    print("🚀 Starting OSINT X NAGI scanner...")
    print(f"📡 Connecting to Telegram Network...")

    async with Client("temp_session", api_id=API_ID, api_hash=API_HASH, phone_number=PHONE_NUMBER) as app:
        print(f"✅ Connected! Sending Query: {TEST_USERNAME}")
        
        # Send message
        sent = await app.send_message(TARGET_BOT, f"t.me/{TEST_USERNAME.replace('@','')}")
        print(f"📤 Request Sent. Waiting for reply...")
        
        # Wait for reply
        response_text = None
        for _ in range(30): # Wait up to 30 seconds
            await asyncio.sleep(1)
            async for msg in app.get_chat_history(TARGET_BOT, limit=5):
                if msg.id > sent.id and not msg.outgoing and msg.text:
                    response_text = msg.text
                    break
            if response_text:
                break
        
        if response_text:
            print("\n🔥 --- TARGET FOUND --- 🔥")
            print(response_text)
            print("-------------------------")
        else:
            print("❌ No reply received from the database bot.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Stopped.")
    except Exception as e:
        print(f"\n❌ Error: {e}")
