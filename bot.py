import telebot
from telebot import types
import sqlite3
import datetime
import random
import time
import os # <-- تمت الإضافة

# ================== الإعدادات الأساسية ==================
BOT_TOKEN = os.environ.get('9196240240:AAEv6a4luNwIsmezKpezKt99Xx74-Y_-Hbk') # <-- تم التعديل ليقرأ من Render
OWNER_ID = 9162090295
DEFAULT_SUPPORT_LINK = "https://t.me/YourSupportUsername"
# ========================================================

bot = telebot.TeleBot(BOT_TOKEN)

# ================== قاعدة البيانات ==================
conn = sqlite3.connect('shop_bot.db', check_same_thread=False)
cursor = conn.cursor()

cursor.execute('''CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    points INTEGER DEFAULT 0,
    referred_by INTEGER DEFAULT NULL,
    is_banned INTEGER DEFAULT 0,
    last_gift INTEGER DEFAULT 0
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS admins (user_id INTEGER PRIMARY KEY)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    price INTEGER,
    quantity INTEGER
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    product_id INTEGER,
    product_name TEXT,
    price INTEGER,
    status TEXT DEFAULT 'pending',
    created_at TEXT
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS force_channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_username TEXT,
    channel_link TEXT
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)''')
conn.commit()

# --- فحص وإضافة الأعمدة الناقصة ---
def check_and_add_column():
    cursor.execute("PRAGMA table_info(users)")
    columns = [col[1] for col in cursor.fetchall()]
    if "last_gift" not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN last_gift INTEGER DEFAULT 0")
        conn.commit()
        print("✅ تمت إضافة عمود last_gift للجدول.")

check_and_add_column()
cursor.execute("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (OWNER_ID,))
conn.commit()

# ================== دوال مساعدة ==================
def is_admin(user_id):
    if user_id == OWNER_ID: return True
    cursor.execute("SELECT user_id FROM admins WHERE user_id=?", (user_id,))
    return cursor.fetchone() is not None

def is_banned(user_id):
    cursor.execute("SELECT is_banned FROM users WHERE user_id=?", (user_id,))
    row = cursor.fetchone()
    return row is not None and row[0] == 1

def get_user_points(user_id):
    cursor.execute("SELECT points FROM users WHERE user_id=?", (user_id,))
    row = cursor.fetchone()
    return row[0] if row else 0

def update_points(user_id, amount):
    cursor.execute("UPDATE users SET points = points + ? WHERE user_id=?", (amount, user_id))
    conn.commit()

def get_setting(key, default=""):
    cursor.execute("SELECT value FROM settings WHERE key=?", (key,))
    row = cursor.fetchone()
    return row[0] if row else default

def set_setting(key, value):
    cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    conn.commit()

def check_subscription(user_id):
    cursor.execute("SELECT channel_username FROM force_channels")
    channels = cursor.fetchall()
    if not channels:
        return True
    for ch in channels:
        channel_username = ch[0]
        if "t.me/" in channel_username:
            channel_username = channel_username.split("t.me/")[-1].replace("/", "")
        else:
            channel_username = channel_username.replace("@", "")
        if not channel_username:
            continue
        try:
            member = bot.get_chat_member(f"@{channel_username}", user_id)
            if member.status in ['left', 'kicked']:
                return False
        except Exception as e:
            print(f"خطأ في التحقق من القناة @{channel_username}: {e}")
            return False
    return True

# ================== الأزرار ==================
def main_menu(user_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    btn_account = get_setting("btn_account", "👤 حسابي")
    btn_ref = get_setting("btn_ref", "🔗 رابط الإحالة")
    btn_support = get_setting("btn_support", "📞 تواصل مع الدعم")
    btn_shop = get_setting("btn_shop", "🛍️ المتجر")
    btn_points = get_setting("btn_points", "⭐ نقاطي")
    btn_gift = get_setting("btn_gift", "🎁 الهدية الأسبوعية")
    btn_transfer = get_setting("btn_transfer", "💸 تحويل نقاط")

    markup.add(
        types.KeyboardButton(btn_account),
        types.KeyboardButton(btn_ref),
        types.KeyboardButton(btn_support),
        types.KeyboardButton(btn_shop),
        types.KeyboardButton(btn_points),
        types.KeyboardButton(btn_gift),
        types.KeyboardButton(btn_transfer)
    )
    if is_admin(user_id):
        markup.add(types.KeyboardButton("⚙️ لوحة التحكم"))
    return markup

def back_button():
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_main"))
    return markup

def check_sub_markup():
    markup = types.InlineKeyboardMarkup(row_width=1)
    cursor.execute("SELECT channel_username, channel_link FROM force_channels")
    channels = cursor.fetchall()
    for ch in channels:
        markup.add(types.InlineKeyboardButton(f"📢 القناة: {ch[0]}", url=ch[1]))
    markup.add(types.InlineKeyboardButton("✅ تحققت من الاشتراك", callback_data="check_sub"))
    return markup

def back_to_admin():
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back"))
    return markup

# ================== أوامر البوت ==================
@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    username = message.from_user.username or "بدون يوزر"
    full_name = message.from_user.full_name

    if is_banned(user_id):
        bot.send_message(user_id, "🚫 أنت محظور من استخدام البوت.")
        return

    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ اشتراك إجباري\n\nللدخول إلى البوت يجب الاشتراك في القنوات التالية ثم الضغط على زر (تحققت من الاشتراك).", reply_markup=check_sub_markup())
        return

    args = message.text.split()
    referred_by = None
    if len(args) > 1:
        try: referred_by = int(args[1])
        except: pass

    cursor.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    user = cursor.fetchone()

    if not user:
        cursor.execute("INSERT INTO users (user_id, username, points, referred_by) VALUES (?, ?, 0, ?)", (user_id, username, referred_by))
        conn.commit()
        if referred_by and referred_by != user_id:
            ref_points = int(get_setting("referral_points", "1"))
            update_points(referred_by, ref_points)
            bot.send_message(OWNER_ID, f"🆕 مستخدم جديد دخل:\n👤 الاسم: {full_name}\n🔗 اليوزر: @{username}\n🆔 الآيدي: {user_id}\n📥 دخل من طرف: {referred_by}\n⭐ النقاط المضافة: {ref_points}")
        else:
            bot.send_message(OWNER_ID, f"🆕 مستخدم جديد دخل:\n👤 الاسم: {full_name}\n🔗 اليوزر: @{username}\n🆔 الآيدي: {user_id}\n📥 دخل مباشرة")

    welcome_text = get_setting("welcome_text", "مرحبا بك في البوت! اختر من القائمة أدناه.")
    bot.send_message(user_id, welcome_text, reply_markup=main_menu(user_id))

@bot.callback_query_handler(func=lambda call: call.data == "check_sub")
def check_sub_callback(call):
    if check_subscription(call.from_user.id):
        bot.answer_callback_query(call.id, "✅ تم التحقق بنجاح!")
        bot.delete_message(call.message.chat.id, call.message.message_id)
        welcome_text = get_setting("welcome_text", "مرحبا بك في البوت! اختر من القائمة أدناه.")
        bot.send_message(call.from_user.id, welcome_text, reply_markup=main_menu(call.from_user.id))
    else:
        bot.answer_callback_query(call.id, "❌ لم تشترك في كل القنوات!", show_alert=True)

@bot.callback_query_handler(func=lambda call: call.data == "back_main")
def back_main(call):
    bot.delete_message(call.message.chat.id, call.message.message_id)
    welcome_text = get_setting("welcome_text", "مرحبا بك في البوت! اختر من القائمة أدناه.")
    bot.send_message(call.from_user.id, welcome_text, reply_markup=main_menu(call.from_user.id))

# ================== أزرار المستخدم ==================
@bot.message_handler(func=lambda m: m.text == get_setting("btn_account", "👤 حسابي"))
def my_account(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return
    cursor.execute("SELECT username, points FROM users WHERE user_id=?", (user_id,))
    user = cursor.fetchone()
    if user:
        cursor.execute("SELECT COUNT(*) FROM users WHERE referred_by=?", (user_id,))
        refs = cursor.fetchone()[0]
        text = get_setting("text_account", "👤 حسابك:\n\n🆔 الآيدي: {id}\n🔗 اليوزر: @{username}\n⭐ النقاط: {points}\n👥 الإحالات: {refs}")
        text = text.replace("{id}", str(user_id)).replace("{username}", str(user[0])).replace("{points}", str(user[1])).replace("{refs}", str(refs))
        bot.send_message(user_id, text, reply_markup=back_button())

@bot.message_handler(func=lambda m: m.text == get_setting("btn_ref", "🔗 رابط الإحالة"))
def ref_link(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return
    bot_username = bot.get_me().username
    link = f"https://t.me/{bot_username}?start={user_id}"
    text = get_setting("text_ref", "🔗 رابط الإحالة الخاص بك\n\n{link}\n\n📌 كل شخص ينضم عبر هذا الرابط = نقطة في رصيدك ✅")
    text = text.replace("{link}", link)
    bot.send_message(user_id, text, reply_markup=back_button())

@bot.message_handler(func=lambda m: m.text == get_setting("btn_support", "📞 تواصل مع الدعم"))
def support(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return
    support_link = get_setting("support_link", DEFAULT_SUPPORT_LINK)
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("💬 الدعم الفني", url=support_link))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_main"))
    bot.send_message(user_id, get_setting("text_support", "📞 للتواصل مع الدعم الفني:"), reply_markup=markup)

@bot.message_handler(func=lambda m: m.text == get_setting("btn_points", "⭐ نقاطي"))
def my_points(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return
    points = get_user_points(user_id)
    text = get_setting("text_points", "⭐ رصيدك الحالي: {points} نقطة")
    text = text.replace("{points}", str(points))
    bot.send_message(user_id, text, reply_markup=back_button())

# ================== الهدية الأسبوعية ==================
@bot.message_handler(func=lambda m: m.text == get_setting("btn_gift", "🎁 الهدية الأسبوعية"))
def weekly_gift(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return

    cursor.execute("SELECT last_gift FROM users WHERE user_id=?", (user_id,))
    row = cursor.fetchone()
    last_gift = row[0] if row and row[0] else 0
    now = int(time.time())

    if now - last_gift < 604800:
        remaining = 604800 - (now - last_gift)
        days = remaining // 86400
        hours = (remaining % 86400) // 3600
        minutes = (remaining % 3600) // 60
        bot.send_message(user_id, f"⏳ لقد أخذت هديتك هذا الأسبوع!\n\n⌛ يتبقى لك: {days} يوم و {hours} ساعة و {minutes} دقيقة")
        return

    gift_points = random.randint(2, 10)
    update_points(user_id, gift_points)
    cursor.execute("UPDATE users SET last_gift=? WHERE user_id=?", (now, user_id))
    conn.commit()

    bot.send_message(user_id, f"🎉 مبروك! لقد حصلت على هدية أسبوعية:\n\n⭐ +{gift_points} نقطة\n\n📅 يمكنك أخذ هدية جديدة بعد 7 أيام.", reply_markup=back_button())

# ================== تحويل النقاط ==================
@bot.message_handler(func=lambda m: m.text == get_setting("btn_transfer", "💸 تحويل نقاط"))
def transfer_points(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return

    fee = int(get_setting("transfer_fee", "15"))
    min_amount = int(get_setting("transfer_min", "5"))
    max_amount = int(get_setting("transfer_max", "100"))

    text = (
        f"💸 تحويل النقاط\n\n"
        f"📌 رسوم التحويل: {fee} نقطة\n"
        f"📌 الحد الأدنى للتحويل: {min_amount} نقطة\n"
        f"📌 الحد الأقصى للتحويل: {max_amount} نقطة\n\n"
        f"💡 يجب أن يكون رصيدك كافياً لتغطية مبلغ التحويل + الرسوم\n\n"
        f"📝 أرسل الآيدي الخاص بالمستخدم الذي تريد التحويل له:"
    )
    msg = bot.send_message(user_id, text)
    bot.register_next_step_handler(msg, transfer_get_user, fee, min_amount, max_amount)

def transfer_get_user(message, fee, min_amount, max_amount):
    user_id = message.from_user.id
    try:
        to_user = int(message.text.strip())
    except:
        bot.send_message(user_id, "❌ خطأ: أرسل آيدي صحيح (أرقام فقط).")
        return

    if to_user == user_id:
        bot.send_message(user_id, "❌ لا يمكنك تحويل النقاط لنفسك!")
        return

    cursor.execute("SELECT * FROM users WHERE user_id=?", (to_user,))
    target = cursor.fetchone()
    if not target:
        bot.send_message(user_id, "❌ هذا المستخدم غير مسجل في البوت!")
        return

    msg = bot.send_message(user_id, f"📤 المستخدم المستلم: {to_user}\n\nأرسل عدد النقاط التي تريد تحويلها:")
    bot.register_next_step_handler(msg, transfer_execute, to_user, fee, min_amount, max_amount)

def transfer_execute(message, to_user, fee, min_amount, max_amount):
    user_id = message.from_user.id
    try:
        amount = int(message.text.strip())
    except:
        bot.send_message(user_id, "❌ خطأ: أرسل رقم صحيح.")
        return

    if amount < min_amount:
        bot.send_message(user_id, f"❌ الحد الأدنى للتحويل هو {min_amount} نقطة.")
        return

    if amount > max_amount:
        bot.send_message(user_id, f"❌ الحد الأقصى للتحويل هو {max_amount} نقطة في المرة الواحدة.")
        return

    user_points = get_user_points(user_id)
    total_needed = amount + fee

    if user_points < total_needed:
        bot.send_message(
            user_id,
            f"❌ رصيدك غير كافٍ!\n\n"
            f"💰 رصيدك: {user_points} نقطة\n"
            f"📤 مبلغ التحويل: {amount} نقطة\n"
            f"💸 الرسوم: {fee} نقطة\n"
            f"📊 المجموع المطلوب: {total_needed} نقطة"
        )
        return

    # تنفيذ التحويل
    update_points(user_id, -total_needed)
    update_points(to_user, amount)

    bot.send_message(
        user_id,
        f"✅ تم التحويل بنجاح!\n\n"
        f"📤 أرسلت: {amount} نقطة\n"
        f"💸 الرسوم: {fee} نقطة\n"
        f"📊 المجموع المخصوم: {total_needed} نقطة\n"
        f"💰 رصيدك الحالي: {get_user_points(user_id)} نقطة"
    )

    try:
        bot.send_message(
            to_user,
            f"🎁 وصلك تحويل نقاط!\n\n"
            f"📥 من: {user_id}\n"
            f"⭐ المبلغ: {amount} نقطة\n"
            f"💰 رصيدك الحالي: {get_user_points(to_user)} نقطة"
        )
    except:
        pass

    try:
        bot.send_message(
            OWNER_ID,
            f"💸 عملية تحويل جديدة:\n\n"
            f"📤 من: {user_id}\n"
            f"📥 إلى: {to_user}\n"
            f"⭐ المبلغ: {amount} نقطة\n"
            f"💸 الرسوم: {fee} نقطة"
        )
    except:
        pass

# ================== المتجر ==================
@bot.message_handler(func=lambda m: m.text == get_setting("btn_shop", "🛍️ المتجر"))
def shop(message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        bot.send_message(user_id, "⚠️ يجب الاشتراك أولاً!", reply_markup=check_sub_markup())
        return
    points = get_user_points(user_id)
    cursor.execute("SELECT * FROM products WHERE quantity > 0")
    products = cursor.fetchall()
    text = get_setting("text_shop", "🎁 المسابقات\n\n💵 رصيدك: {points} نقطة\n\nاختر الجائزة التي تريد استبدالها:")
    text = text.replace("{points}", str(points))
    markup = types.InlineKeyboardMarkup(row_width=1)
    if not products:
        text += "\n\n⚠️ لا توجد منتجات متوفرة حالياً."
    else:
        for p in products:
            markup.add(types.InlineKeyboardButton(f"🎁 {p[1]} | ⭐ {p[2]} نقطة (متوفر: {p[3]})", callback_data=f"buy_{p[0]}"))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_main"))
    bot.send_message(user_id, text, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("buy_"))
def buy_product(call):
    product_id = int(call.data.split("_")[1])
    user_id = call.from_user.id
    if not check_subscription(user_id):
        bot.answer_callback_query(call.id, "⚠️ يجب الاشتراك أولاً!", show_alert=True)
        return
    cursor.execute("SELECT * FROM products WHERE id=?", (product_id,))
    p = cursor.fetchone()
    if not p:
        bot.answer_callback_query(call.id, "❌ المنتج غير موجود!", show_alert=True)
        return
    points = get_user_points(user_id)
    if points < p[2]:
        bot.answer_callback_query(call.id, "❌ رصيدك غير كافي!", show_alert=True)
        return
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(types.InlineKeyboardButton("✅ نعم موافق", callback_data=f"confirm_buy_{product_id}"),
               types.InlineKeyboardButton("❌ لا رجوع", callback_data="back_shop_menu"))
    bot.edit_message_text(f"❓ هل تريد شراء: {p[1]} بسعر {p[2]} نقطة؟", call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "back_shop_menu")
def back_shop_menu(call):
    user_id = call.from_user.id
    points = get_user_points(user_id)
    cursor.execute("SELECT * FROM products WHERE quantity > 0")
    products = cursor.fetchall()
    text = get_setting("text_shop", "🎁 المسابقات\n\n💵 رصيدك: {points} نقطة\n\nاختر الجائزة التي تريد استبدالها:")
    text = text.replace("{points}", str(points))
    markup = types.InlineKeyboardMarkup(row_width=1)
    for p in products:
        markup.add(types.InlineKeyboardButton(f"🎁 {p[1]} | ⭐ {p[2]} نقطة (متوفر: {p[3]})", callback_data=f"buy_{p[0]}"))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_main"))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("confirm_buy_"))
def confirm_buy(call):
    product_id = int(call.data.split("_")[2])
    user_id = call.from_user.id
    if not check_subscription(user_id):
        bot.answer_callback_query(call.id, "⚠️ يجب الاشتراك أولاً!", show_alert=True)
        return
    cursor.execute("SELECT * FROM products WHERE id=?", (product_id,))
    p = cursor.fetchone()
    points = get_user_points(user_id)
    if points < p[2]:
        bot.answer_callback_query(call.id, "❌ رصيدك غير كافي!", show_alert=True)
        return
    if p[3] <= 0:
        bot.answer_callback_query(call.id, "❌ الكمية غير متوفرة!", show_alert=True)
        return
    update_points(user_id, -p[2])
    cursor.execute("UPDATE products SET quantity = quantity - 1 WHERE id=?", (product_id,))
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    cursor.execute("INSERT INTO orders (user_id, product_id, product_name, price, created_at) VALUES (?, ?, ?, ?, ?)", (user_id, product_id, p[1], p[2], now))
    order_id = cursor.lastrowid
    conn.commit()
    support_link = get_setting("support_link", DEFAULT_SUPPORT_LINK)
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ تنفيذ الطلب", callback_data=f"admin_complete_{order_id}"),
               types.InlineKeyboardButton("❌ لم يتم التنفيذ", callback_data=f"admin_reject_{order_id}"))
    bot.send_message(OWNER_ID, f"🛒 طلب جديد #{order_id}\n\n👤 المستخدم: {user_id}\n📦 السلعة: {p[1]}\n💰 السعر: {p[2]} نقطة\n🕐 التاريخ: {now}", reply_markup=markup)
    user_markup = types.InlineKeyboardMarkup()
    user_markup.add(types.InlineKeyboardButton("📞 تواصل مع المالك", url=support_link))
    user_markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_main"))
    bot.edit_message_text(f"✅ تم تسجيل طلبك بنجاح!\n\n🔢 رقم الطلب: {order_id}\n📦 السلعة: {p[1]}\n💰 السعر: {p[2]} نقطة\n\nيرجى التواصل مع المالك للتسليم.", call.message.chat.id, call.message.message_id, reply_markup=user_markup)
    bot.answer_callback_query(call.id, "✅ تم الشراء بنجاح!")

# ================== لوحة التحكم ==================
@bot.message_handler(func=lambda m: m.text == "⚙️ لوحة التحكم" and is_admin(m.from_user.id))
def admin_panel(message):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("📦 إدارة السلع", callback_data="admin_products"),
        types.InlineKeyboardButton("📢 قنوات الاشتراك", callback_data="admin_channels"),
        types.InlineKeyboardButton("👑 إدارة الآدمنز", callback_data="admin_admins"),
        types.InlineKeyboardButton("🚫 الحظر", callback_data="admin_ban"),
        types.InlineKeyboardButton("💰 إدارة النقاط", callback_data="admin_points_menu"),
        types.InlineKeyboardButton("✏️ تعديل الأزرار", callback_data="admin_buttons"),
        types.InlineKeyboardButton("📋 الطلبات المعلقة", callback_data="admin_orders"),
        types.InlineKeyboardButton("✅ الطلبات المنفذة", callback_data="admin_done_orders"),
        types.InlineKeyboardButton("✏️ تعديل الرسالة الرئيسية", callback_data="admin_welcome"),
        types.InlineKeyboardButton("📞 تعديل الدعم الفني", callback_data="admin_support"),
        types.InlineKeyboardButton("⚙️ إعدادات الإحالة", callback_data="admin_ref_settings"),
        types.InlineKeyboardButton("💸 إعدادات تحويل النقاط", callback_data="admin_transfer_settings"),
        types.InlineKeyboardButton("📊 الإحصائيات", callback_data="admin_stats"),
        types.InlineKeyboardButton("⬅️ رجوع", callback_data="back_main")
    )
    bot.send_message(message.chat.id, "⚙️ لوحة التحكم\nاختر ما تريد إدارته:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "admin_back")
def admin_back(call):
    admin_panel(call.message)

# --- إعدادات الإحالة ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_ref_settings")
def admin_ref_settings(call):
    if not is_admin(call.from_user.id): return
    current_points = get_setting("referral_points", "1")
    msg = bot.send_message(call.message.chat.id, f"⚙️ إعدادات الإحالة\n\nعدد النقاط الحالية لكل إحالة: {current_points}\n\nأرسل العدد الجديد (أرقام فقط):")
    bot.register_next_step_handler(msg, save_ref_points)

def save_ref_points(message):
    try:
        points = int(message.text)
        set_setting("referral_points", str(points))
        bot.send_message(message.chat.id, f"✅ تم تحديد عدد النقاط لكل إحالة: {points} نقطة.")
    except:
        bot.send_message(message.chat.id, "❌ خطأ، أرسل رقم صحيح.")

# --- إعدادات تحويل النقاط ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_transfer_settings")
def admin_transfer_settings(call):
    if not is_admin(call.from_user.id): return
    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(call.id, "❌ هذا الخيار للمالك فقط!", show_alert=True)
        return
    fee = get_setting("transfer_fee", "15")
    min_amount = get_setting("transfer_min", "5")
    max_amount = get_setting("transfer_max", "100")
    text = (
        f"💸 إعدادات تحويل النقاط\n\n"
        f"📌 رسوم التحويل الحالية: {fee} نقطة\n"
        f"📌 الحد الأدنى الحالي: {min_amount} نقطة\n"
        f"📌 الحد الأقصى الحالي: {max_amount} نقطة\n\n"
        f"📝 أرسل القيمة الجديدة للرسوم (أرقام فقط):"
    )
    msg = bot.send_message(call.message.chat.id, text)
    bot.register_next_step_handler(msg, save_transfer_fee)

def save_transfer_fee(message):
    if message.from_user.id != OWNER_ID:
        return
    try:
        fee = int(message.text)
        if fee < 0:
            bot.send_message(message.chat.id, "❌ الرسوم لا يمكن أن تكون سالبة.")
            return
        set_setting("transfer_fee", str(fee))
        msg = bot.send_message(message.chat.id, f"✅ تم تحديث الرسوم إلى {fee} نقطة.\n\n📝 أرسل الحد الأدنى الجديد للتحويل:")
        bot.register_next_step_handler(msg, save_transfer_min)
    except:
        bot.send_message(message.chat.id, "❌ خطأ، أرسل رقم صحيح.")

def save_transfer_min(message):
    if message.from_user.id != OWNER_ID:
        return
    try:
        min_amount = int(message.text)
        if min_amount < 1:
            bot.send_message(message.chat.id, "❌ الحد الأدنى يجب أن يكون 1 على الأقل.")
            return
        set_setting("transfer_min", str(min_amount))
        msg = bot.send_message(message.chat.id, f"✅ تم تحديث الحد الأدنى إلى {min_amount} نقطة.\n\n📝 أرسل الحد الأقصى الجديد للتحويل:")
        bot.register_next_step_handler(msg, save_transfer_max, min_amount)
    except:
        bot.send_message(message.chat.id, "❌ خطأ، أرسل رقم صحيح.")

def save_transfer_max(message, min_amount):
    if message.from_user.id != OWNER_ID:
        return
    try:
        max_amount = int(message.text)
        if max_amount < min_amount:
            bot.send_message(message.chat.id, f"❌ الحد الأقصى يجب أن يكون أكبر من أو يساوي الحد الأدنى ({min_amount}).")
            return
        set_setting("transfer_max", str(max_amount))
        bot.send_message(
            message.chat.id,
            f"✅ تم حفظ إعدادات تحويل النقاط بنجاح!\n\n"
            f"📌 الرسوم: {get_setting('transfer_fee', '15')} نقطة\n"
            f"📌 الحد الأدنى: {get_setting('transfer_min', '5')} نقطة\n"
            f"📌 الحد الأقصى: {get_setting('transfer_max', '100')} نقطة"
        )
    except:
        bot.send_message(message.chat.id, "❌ خطأ، أرسل رقم صحيح.")

# --- إدارة النقاط ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_points_menu")
def admin_points_menu(call):
    if not is_admin(call.from_user.id): return
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("➕ إضافة نقاط لمستخدم", callback_data="points_add_user"),
        types.InlineKeyboardButton("➖ خصم نقاط من مستخدم", callback_data="points_remove_user"),
        types.InlineKeyboardButton("🔄 تصفير نقاط الجميع", callback_data="points_reset_all"),
        types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back")
    )
    bot.edit_message_text("💰 إدارة النقاط:\n\nاختر العملية اللي تحب تديرها:", call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "points_add_user")
def points_add_user(call):
    msg = bot.send_message(call.message.chat.id, "أرسل الآيدي تاع المستخدم متبوع بمسافة ثم عدد النقاط.\nمثال: 123456789 50")
    bot.register_next_step_handler(msg, points_add_save)

def points_add_save(message):
    try:
        parts = message.text.split()
        user_id = int(parts[0])
        amount = int(parts[1])
        update_points(user_id, amount)
        bot.send_message(message.chat.id, f"✅ تمت إضافة {amount} نقطة للمستخدم {user_id}.")
    except:
        bot.send_message(message.chat.id, "❌ خطأ، تأكد من الصيغة: الآيدي النقاط")

@bot.callback_query_handler(func=lambda call: call.data == "points_remove_user")
def points_remove_user(call):
    msg = bot.send_message(call.message.chat.id, "أرسل الآيدي تاع المستخدم متبوع بمسافة ثم عدد النقاط اللي تحب تحذفها.\nمثال: 123456789 50")
    bot.register_next_step_handler(msg, points_remove_save)

def points_remove_save(message):
    try:
        parts = message.text.split()
        user_id = int(parts[0])
        amount = int(parts[1])
        update_points(user_id, -amount)
        bot.send_message(message.chat.id, f"✅ تم خصم {amount} نقطة من المستخدم {user_id}.")
    except:
        bot.send_message(message.chat.id, "❌ خطأ، تأكد من الصيغة: الآيدي النقاط")

@bot.callback_query_handler(func=lambda call: call.data == "points_reset_all")
def points_reset_all(call):
    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(call.id, "❌ هذا الخيار للمالك فقط!", show_alert=True)
        return
    cursor.execute("UPDATE users SET points=0")
    conn.commit()
    bot.answer_callback_query(call.id, "✅ تم تصفير نقاط جميع المستخدمين!")
    bot.edit_message_text("✅ تم تصفير نقاط جميع المستخدمين بنجاح.", call.message.chat.id, call.message.message_id, reply_markup=back_to_admin())

# --- تعديل الأزرار ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_buttons")
def admin_buttons(call):
    if not is_admin(call.from_user.id): return
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("✏️ تعديل زر حسابي", callback_data="edit_btn_account"),
        types.InlineKeyboardButton("✏️ تعديل زر رابط الإحالة", callback_data="edit_btn_ref"),
        types.InlineKeyboardButton("✏️ تعديل زر الدعم", callback_data="edit_btn_support"),
        types.InlineKeyboardButton("✏️ تعديل زر المتجر", callback_data="edit_btn_shop"),
        types.InlineKeyboardButton("✏️ تعديل زر نقاطي", callback_data="edit_btn_points"),
        types.InlineKeyboardButton("✏️ تعديل زر الهدية الأسبوعية", callback_data="edit_btn_gift"),
        types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back")
    )
    bot.edit_message_text("✏️ تعديل الأزرار:\nاختر الزر اللي تحب تبدلو:", call.message.chat.id, call.message.message_id, reply_markup=markup)

def edit_button_flow(call, btn_key, text_key, default_btn, default_text):
    msg = bot.send_message(call.message.chat.id, f"أرسل اسم الزر الجديد (مع الإيموجي إذا حبيت):\n\nالحالي: {get_setting(btn_key, default_btn)}")
    bot.register_next_step_handler(msg, save_btn_name, btn_key, text_key, default_btn, default_text)

def save_btn_name(message, btn_key, text_key, default_btn, default_text):
    set_setting(btn_key, message.text)
    msg = bot.send_message(message.chat.id, f"✅ تم تحديث اسم الزر.\n\nدوكا أرسل المحتوى الجديد اللي يطلع كي يضغط عليه المستخدم:\n\nالحالي: {get_setting(text_key, default_text)}")
    bot.register_next_step_handler(msg, save_btn_text, btn_key, text_key)

def save_btn_text(message, btn_key, text_key):
    set_setting(text_key, message.text)
    bot.send_message(message.chat.id, "✅ تم تحديث محتوى الزر بنجاح!")

@bot.callback_query_handler(func=lambda call: call.data == "edit_btn_account")
def edit_btn_account(call):
    edit_button_flow(call, "btn_account", "text_account", "👤 حسابي", "👤 حسابك:\n\n🆔 الآيدي: {id}\n🔗 اليوزر: @{username}\n⭐ النقاط: {points}\n👥 الإحالات: {refs}")

@bot.callback_query_handler(func=lambda call: call.data == "edit_btn_ref")
def edit_btn_ref(call):
    edit_button_flow(call, "btn_ref", "text_ref", "🔗 رابط الإحالة", "🔗 رابط الإحالة الخاص بك\n\n{link}\n\n📌 كل شخص ينضم عبر هذا الرابط = نقطة في رصيدك ✅")

@bot.callback_query_handler(func=lambda call: call.data == "edit_btn_support")
def edit_btn_support(call):
    edit_button_flow(call, "btn_support", "text_support", "📞 تواصل مع الدعم", "📞 للتواصل مع الدعم الفني:")

@bot.callback_query_handler(func=lambda call: call.data == "edit_btn_shop")
def edit_btn_shop(call):
    edit_button_flow(call, "btn_shop", "text_shop", "🛍️ المتجر", "🎁 المسابقات\n\n💵 رصيدك: {points} نقطة\n\nاختر الجائزة التي تريد استبدالها:")

@bot.callback_query_handler(func=lambda call: call.data == "edit_btn_points")
def edit_btn_points(call):
    edit_button_flow(call, "btn_points", "text_points", "⭐ نقاطي", "⭐ رصيدك الحالي: {points} نقطة")

@bot.callback_query_handler(func=lambda call: call.data == "edit_btn_gift")
def edit_btn_gift(call):
    edit_button_flow(call, "btn_gift", "text_gift", "🎁 الهدية الأسبوعية", "🎉 مبروك! لقد حصلت على هدية أسبوعية:\n\n⭐ +{points} نقطة\n\n📅 يمكنك أخذ هدية جديدة بعد 7 أيام.")

# --- إدارة السلع ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_products")
def admin_products(call):
    if not is_admin(call.from_user.id): return
    cursor.execute("SELECT * FROM products")
    prods = cursor.fetchall()
    text = "📦 إدارة السلع:\n\n"
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton("➕ إضافة سلعة", callback_data="add_product"))
    for p in prods:
        text += f"🔹 {p[1]} | السعر: {p[2]} | الكمية: {p[3]}\n"
        markup.add(types.InlineKeyboardButton(f"🗑️ حذف {p[1]}", callback_data=f"del_prod_{p[0]}"))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back"))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "add_product")
def add_product(call):
    msg = bot.send_message(call.message.chat.id, "أرسل اسم السلعة:")
    bot.register_next_step_handler(msg, add_product_price)

def add_product_price(message):
    name = message.text
    msg = bot.send_message(message.chat.id, "أرسل السعر (نقاط):")
    bot.register_next_step_handler(msg, add_product_qty, name)

def add_product_qty(message, name):
    try: price = int(message.text)
    except:
        bot.send_message(message.chat.id, "❌ خطأ، أرسل رقم صحيح.")
        return
    msg = bot.send_message(message.chat.id, "أرسل الكمية المتوفرة:")
    bot.register_next_step_handler(msg, save_product, name, price)

def save_product(message, name, price):
    try: qty = int(message.text)
    except:
        bot.send_message(message.chat.id, "❌ خطأ، أرسل رقم صحيح.")
        return
    cursor.execute("INSERT INTO products (name, price, quantity) VALUES (?, ?, ?)", (name, price, qty))
    conn.commit()
    bot.send_message(message.chat.id, f"✅ تمت إضافة السلعة: {name}")

@bot.callback_query_handler(func=lambda call: call.data.startswith("del_prod_"))
def del_product(call):
    pid = int(call.data.split("_")[2])
    cursor.execute("DELETE FROM products WHERE id=?", (pid,))
    conn.commit()
    bot.answer_callback_query(call.id, "✅ تم حذف السلعة!")
    admin_products(call)

# --- إدارة القنوات ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_channels")
def admin_channels(call):
    if not is_admin(call.from_user.id): return
    cursor.execute("SELECT * FROM force_channels")
    channels = cursor.fetchall()
    text = "📢 قنوات الاشتراك الإجباري:\n\n"
    markup = types.InlineKeyboardMarkup(row_width=1)
    if not channels: text += "⚠️ لا توجد قنوات مضافة حالياً."
    else:
        for ch in channels:
            text += f"🔹 القناة: @{ch[1]}\n"
            markup.add(types.InlineKeyboardButton(f"🗑️ حذف @{ch[1]}", callback_data=f"del_ch_{ch[0]}"))
    text += "\n\n⚠️ ملاحظة: لازم ترفع البوت مشرف في القناة وتديرلو صلاحية (دعوة مستخدمين) باش يقدر يتحقق من الاشتراك."
    markup.add(types.InlineKeyboardButton("➕ إضافة قناة", callback_data="add_channel"))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back"))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "add_channel")
def add_channel(call):
    msg = bot.send_message(call.message.chat.id, "أرسل معرف القناة أو الرابط (مثلاً: @MyChannel أو https://t.me/MyChannel):")
    bot.register_next_step_handler(msg, add_channel_link)

def add_channel_link(message):
    text = message.text.strip()
    if "t.me/" in text:
        username = text.split("t.me/")[-1].replace("/", "")
    else:
        username = text.replace("@", "")
    msg = bot.send_message(message.chat.id, "أرسل رابط القناة (مثلاً: https://t.me/MyChannel):")
    bot.register_next_step_handler(msg, save_channel, username)

def save_channel(message, username):
    link = message.text
    cursor.execute("INSERT INTO force_channels (channel_username, channel_link) VALUES (?, ?)", (username, link))
    conn.commit()
    bot.send_message(message.chat.id, f"✅ تمت إضافة القناة @{username} بنجاح!\nتأكد من رفع البوت مشرف فيها.")

@bot.callback_query_handler(func=lambda call: call.data.startswith("del_ch_"))
def del_channel(call):
    ch_id = int(call.data.split("_")[2])
    cursor.execute("DELETE FROM force_channels WHERE id=?", (ch_id,))
    conn.commit()
    bot.answer_callback_query(call.id, "✅ تم حذف القناة!")
    admin_channels(call)

# --- إدارة الآدمنز ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_admins")
def admin_admins(call):
    if call.from_user.id != OWNER_ID:
        bot.answer_callback_query(call.id, "❌ هذا الخيار للمالك فقط!", show_alert=True)
        return
    cursor.execute("SELECT user_id FROM admins")
    admins = cursor.fetchall()
    text = "👑 إدارة الآدمنز:\n\n"
    markup = types.InlineKeyboardMarkup(row_width=1)
    for a in admins:
        text += f"🔹 الآيدي: {a[0]}\n"
        if a[0] != OWNER_ID:
            markup.add(types.InlineKeyboardButton(f"🗑️ تنحية {a[0]}", callback_data=f"del_admin_{a[0]}"))
    markup.add(types.InlineKeyboardButton("➕ رفع آدمن", callback_data="add_admin"))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back"))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "add_admin")
def add_admin(call):
    if call.from_user.id != OWNER_ID: return
    msg = bot.send_message(call.message.chat.id, "أرسل آيدي المستخدم اللي تحب ترفعو آدمن:")
    bot.register_next_step_handler(msg, save_admin)

def save_admin(message):
    try: uid = int(message.text)
    except:
        bot.send_message(message.chat.id, "❌ أرسل آيدي صحيح (أرقام فقط).")
        return
    cursor.execute("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (uid,))
    conn.commit()
    bot.send_message(message.chat.id, f"✅ تم رفع الآيدي {uid} كآدمن!")

@bot.callback_query_handler(func=lambda call: call.data.startswith("del_admin_"))
def del_admin(call):
    uid = int(call.data.split("_")[2])
    cursor.execute("DELETE FROM admins WHERE user_id=?", (uid,))
    conn.commit()
    bot.answer_callback_query(call.id, "✅ تم تنحية الآدمن!")
    admin_admins(call)

# --- الحظر ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_ban")
def admin_ban_menu(call):
    if not is_admin(call.from_user.id): return
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("🚫 حظر مستخدم", callback_data="ban_user"),
        types.InlineKeyboardButton("✅ رفع الحظر", callback_data="unban_user"),
        types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back")
    )
    bot.edit_message_text("🚫 إدارة الحظر:", call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "ban_user")
def ban_user_prompt(call):
    msg = bot.send_message(call.message.chat.id, "أرسل آيدي المستخدم اللي تحب تحظر:")
    bot.register_next_step_handler(msg, ban_user_save)

def ban_user_save(message):
    try: uid = int(message.text)
    except:
        bot.send_message(message.chat.id, "❌ أرسل آيدي صحيح.")
        return
    cursor.execute("UPDATE users SET is_banned=1 WHERE user_id=?", (uid,))
    conn.commit()
    bot.send_message(message.chat.id, f"🚫 تم حظر المستخدم {uid}.")

@bot.callback_query_handler(func=lambda call: call.data == "unban_user")
def unban_user_prompt(call):
    msg = bot.send_message(call.message.chat.id, "أرسل آيدي المستخدم اللي تحب ترفع عليه الحظر:")
    bot.register_next_step_handler(msg, unban_user_save)

def unban_user_save(message):
    try: uid = int(message.text)
    except:
        bot.send_message(message.chat.id, "❌ أرسل آيدي صحيح.")
        return
    cursor.execute("UPDATE users SET is_banned=0 WHERE user_id=?", (uid,))
    conn.commit()
    bot.send_message(message.chat.id, f"✅ تم رفع الحظر على {uid}.")

# --- الطلبات ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_orders")
def admin_orders(call):
    if not is_admin(call.from_user.id): return
    cursor.execute("SELECT * FROM orders WHERE status='pending'")
    orders = cursor.fetchall()
    markup = types.InlineKeyboardMarkup(row_width=1)
    text = "📋 الطلبات المعلقة:\n\n"
    if not orders: text += "لا توجد طلبات معلقة."
    for o in orders:
        text += f"🔢 #{o[0]} | 👤 {o[1]} | 📦 {o[3]} | 💰 {o[4]}\n"
        markup.add(types.InlineKeyboardButton(f"✅ تنفيذ #{o[0]}", callback_data=f"admin_complete_{o[0]}"),
                   types.InlineKeyboardButton(f"❌ رفض #{o[0]}", callback_data=f"admin_reject_{o[0]}"))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back"))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "admin_done_orders")
def admin_done_orders(call):
    if not is_admin(call.from_user.id): return
    cursor.execute("SELECT * FROM orders WHERE status='completed'")
    orders = cursor.fetchall()
    text = "✅ الطلبات المنفذة:\n\n"
    for o in orders:
        text += f"🔢 #{o[0]} | 👤 {o[1]} | 📦 {o[3]} | 💰 {o[4]} | 🕐 {o[6]}\n"
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back"))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_complete_"))
def complete_order(call):
    order_id = int(call.data.split("_")[2])
    cursor.execute("SELECT * FROM orders WHERE id=?", (order_id,))
    o = cursor.fetchone()
    cursor.execute("UPDATE orders SET status='completed' WHERE id=?", (order_id,))
    conn.commit()
    support_link = get_setting("support_link", DEFAULT_SUPPORT_LINK)
    bot.send_message(o[1], f"✅ تم تنفيذ طلبك #{order_id} بنجاح!\n📦 السلعة: {o[3]}", reply_markup=types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("📞 تواصل مع المالك", url=support_link)))
    bot.answer_callback_query(call.id, "✅ تم التنفيذ!")
    admin_orders(call)

@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_reject_"))
def reject_order(call):
    order_id = int(call.data.split("_")[2])
    cursor.execute("SELECT * FROM orders WHERE id=?", (order_id,))
    o = cursor.fetchone()
    update_points(o[1], o[4])
    cursor.execute("UPDATE orders SET status='rejected' WHERE id=?", (order_id,))
    conn.commit()
    bot.send_message(o[1], f"❌ للأسف، لم يتم تنفيذ طلبك #{order_id}.\nتم إرجاع {o[4]} نقطة لرصيدك.")
    bot.answer_callback_query(call.id, "❌ تم الرفض وإرجاع النقاط!")
    admin_orders(call)

# --- الإعدادات ---
@bot.callback_query_handler(func=lambda call: call.data == "admin_welcome")
def admin_welcome(call):
    if not is_admin(call.from_user.id): return
    msg = bot.send_message(call.message.chat.id, "أرسل النص الجديد للرسالة الترحيبية:")
    bot.register_next_step_handler(msg, save_welcome)

def save_welcome(message):
    set_setting("welcome_text", message.text)
    bot.send_message(message.chat.id, "✅ تم تحديث الرسالة الترحيبية!")

@bot.callback_query_handler(func=lambda call: call.data == "admin_support")
def edit_support(call):
    if not is_admin(call.from_user.id): return
    msg = bot.send_message(call.message.chat.id, "أرسل رابط الدعم الفني الجديد (مثلاً: https://t.me/YourSupport):")
    bot.register_next_step_handler(msg, save_support)

def save_support(message):
    set_setting("support_link", message.text)
    bot.send_message(message.chat.id, "✅ تم تحديث رابط الدعم الفني بنجاح!")

@bot.callback_query_handler(func=lambda call: call.data == "admin_stats")
def admin_stats(call):
    if not is_admin(call.from_user.id): return
    cursor.execute("SELECT COUNT(*) FROM users")
    users = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM orders")
    orders = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM orders WHERE status='pending'")
    pending = cursor.fetchone()[0]
    text = f"📊 الإحصائيات:\n\n👥 المستخدمين: {users}\n🛒 إجمالي الطلبات: {orders}\n⏳ طلبات معلقة: {pending}"
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=back_to_admin())

# ================== تشغيل البوت ==================
print("✅ البوت يعمل الآن...")
# تم تعطيل هذا السطر ليعمل عبر app.py
# bot.infinity_polling()
