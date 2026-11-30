import os
from flask import Flask, request
import telebot
from bot import bot

app = Flask(__name__)
TOKEN = os.environ.get('BOT_TOKEN')

# لو التوكن مازال None، هنعمل حماية عشان السيرفر ميطيحش
if not TOKEN:
    print("❌ خطأ: التوكن غير موجود في إعدادات Render!")
    # ممكن نوقف السيرفر هنا أو نكمل بدون ويب هوك
else:
    @app.route('/' + TOKEN, methods=['POST'])
    def getMessage():
        json_string = request.get_data().decode('utf-8')
        update = telebot.types.Update.de_json(json_string)
        bot.process_new_updates([update])
        return "!", 200

    @app.route("/")
    def webhook():
        bot.remove_webhook()
        bot.set_webhook(url=f"https://اسم-خدمتك-في-ريندر.onrender.com/{TOKEN}")
        return "Webhook set successfully!", 200

if __name__ == "__main__":
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
