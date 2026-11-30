import os
import threading
import asyncio
from flask import Flask
from bot import bot, dp, init_db

app = Flask(__name__)

@app.route('/')
@app.route('/health')
def health():
    return "Bot is running", 200

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

async def main():
    await init_db()
    # هذي هي الدالة الأساسية لي تشغل البوت
    await dp.start_polling(bot)

if __name__ == "__main__":
    # نشغلو Flask في Thread منفصل باش Render يرضى
    threading.Thread(target=run_flask, daemon=True).start()
    # نشغلو البوت في الـ Thread الرئيسي
    asyncio.run(main())
