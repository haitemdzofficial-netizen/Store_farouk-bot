import os
from flask import Flask, request
import telebot
from bot import bot # استدعاء البوت من ملف bot.py

app = Flask(__name__)
TOKEN = os.environ.get('9196240240:AAEv6a4luNwIsmezKpezKt99Xx74-Y_-Hbk') # قراءة التوكن من إعدادات Render

@app.route('/' + TOKEN, methods=['POST'])
def getMessage():
    json_string = request.get_data().decode('utf-8')
    update = telebot.types.Update.de_json(json_string)
    bot.process_new_updates([update])
    return "!", 200

@app.route("/")
def webhook():
    bot.remove_webhook()
    # ⚠️ ضع رابط خدمتك في Render هنا بدلاً من الرابط الوهمي
    bot.set_webhook(url=f"https://your-service-name.onrender.com/{TOKEN}")
    return "Webhook set successfully!", 200

if __name__ == "__main__":
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
