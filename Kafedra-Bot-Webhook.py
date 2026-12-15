
import os
import telebot
from flask import Flask, request

TOKEN = os.getenv("BOT_TOKEN", "")
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")  # masalan: https://kafedra-bot.onrender.com
bot = telebot.TeleBot(TOKEN, threaded=False)
app = Flask(__name__)

users = {}
attendance = {}
ROLES = ["Admin", "Kafedra mudiri", "O'qituvchi", "Davomat oluvchi", "Qayta topshirish o'qituvchisi", "Talaba"]
GROUPS = [f"{i}-guruh" for i in range(1, 11)]
STUDENTS_DEMO = ["Akbarov A.", "Yakubova M.", "Rahimov S.", "Qodirova N."]

def main_menu():
    from telebot import types
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add("📋 Davomat kiritish", "📢 E'lonlar")
    kb.add("👥 Guruhlar", "🔁 Qayta topshirish")
    kb.add("🔄 Rolni o'zgartirish")
    return kb

@bot.message_handler(commands=['start'])
def start(m):
    from telebot import types
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    for r in ROLES:
        kb.add(r)
    bot.send_message(m.chat.id, "Assalomu alaykum! Tibbiy radiologiya kafedrasi botiga xush kelibsiz.\n\nRolingizni tanlang:", reply_markup=kb)
    users[m.chat.id] = {"step": "role"}

@bot.message_handler(func=lambda m: m.text in ROLES)
def set_role(m):
    users.setdefault(m.chat.id, {})["role"] = m.text
    users[m.chat.id]["step"] = "main"
    bot.send_message(m.chat.id, f"Rolingiz: {m.text}\n\nKerakli bo'limni tanlang:", reply_markup=main_menu())

@bot.message_handler(func=lambda m: m.text == "📋 Davomat kiritish")
def davomat_start(m):
    from telebot import types
    role = users.get(m.chat.id, {}).get("role", "")
    if role not in ["Davomat oluvchi", "O'qituvchi", "Admin", "Kafedra mudiri"]:
        bot.send_message(m.chat.id, "Bu bo'lim faqat davomat oluvchi / o'qituvchi / mudir uchun.")
        return
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    for g in GROUPS:
        kb.add(g)
    bot.send_message(m.chat.id, "Guruhni tanlang:", reply_markup=kb)
    users[m.chat.id]["step"] = "choose_group"

@bot.message_handler(func=lambda m: users.get(m.chat.id, {}).get("step") == "choose_group")
def choose_group(m):
    from telebot import types
    users[m.chat.id]["group"] = m.text
    users[m.chat.id]["step"] = "choose_date"
    bot.send_message(m.chat.id, f"Guruh: {m.text}\nSanani yozing (masalan: 15.12.2026):", reply_markup=types.ReplyKeyboardRemove())

@bot.message_handler(func=lambda m: users.get(m.chat.id, {}).get("step") == "choose_date")
def choose_date(m):
    users[m.chat.id]["date"] = m.text
    users[m.chat.id]["student_idx"] = 0
    users[m.chat.id]["step"] = "attendance"
    send_student(m.chat.id)

def send_student(chat_id):
    from telebot import types
    idx = users[chat_id].get("student_idx", 0)
    if idx >= len(STUDENTS_DEMO):
        bot.send_message(chat_id, "Davomat yakunlandi ✅", reply_markup=main_menu())
        users[chat_id]["step"] = "main"
        show_table(chat_id)
        return
    fio = STUDENTS_DEMO[idx]
    kb = types.InlineKeyboardMarkup()
    kb.add(
        types.InlineKeyboardButton("✅ O'zlashtirdi", callback_data=f"att:oz:{idx}"),
        types.InlineKeyboardButton("❌ Kelmadi", callback_data=f"att:kelmadi:{idx}"),
    )
    bot.send_message(chat_id, f"{users[chat_id]['group']} | {users[chat_id]['date']}\n\n{idx+1}. {fio}", reply_markup=kb)

@bot.callback_query_handler(func=lambda c: c.data.startswith("att:"))
def att_cb(c):
    _, status, idx = c.data.split(":")
    idx = int(idx)
    chat_id = c.message.chat.id
    fio = STUDENTS_DEMO[idx]
    key = (users[chat_id]["group"], users[chat_id]["date"])
    attendance.setdefault(key, {})[fio] = "O'zlashtirdi" if status == "oz" else "Kelmadi"
    bot.answer_callback_query(c.id, "Saqlanadi ✅")
    bot.edit_message_text(f"✅ {fio} - {attendance[key][fio]}", chat_id, c.message.message_id)
    users[chat_id]["student_idx"] = idx + 1
    send_student(chat_id)

def show_table(chat_id):
    key = (users[chat_id]["group"], users[chat_id]["date"])
    rows = attendance.get(key, {})
    txt = f"📋 Davomat jadvali\n{key[0]} | {key[1]}\n\n"
    for fio, st in rows.items():
        txt += f"{fio} — {st}\n"
    bot.send_message(chat_id, txt)

@bot.message_handler(func=lambda m: m.text == "📢 E'lonlar")
def elon(m):
    bot.send_message(m.chat.id, "Hozircha yangi e'lon yo'q.\n\nE'lon yozish uchun (Admin/Mudir): /elon matn")

@bot.message_handler(commands=['elon'])
def elon_write(m):
    role = users.get(m.chat.id, {}).get("role", "")
    if role not in ["Admin", "Kafedra mudiri"]:
        bot.send_message(m.chat.id, "E'lonni faqat Admin / Mudir yoza oladi.")
        return
    text = m.text.replace("/elon", "").strip()
    if not text:
        bot.send_message(m.chat.id, "Namuna: /elon Ertaga soat 10:00 da yig'ilish")
        return
    bot.send_message(m.chat.id, f"📢 E'lon saqlandi:\n{text}")

@bot.message_handler(func=lambda m: m.text == "👥 Guruhlar")
def groups(m):
    bot.send_message(m.chat.id, "Guruhlar ro'yxati (demo):\n" + "\n".join(GROUPS))

@bot.message_handler(func=lambda m: m.text == "🔁 Qayta topshirish")
def retake(m):
    bot.send_message(m.chat.id, "🔁 Qayta topshirish:\nBaho 2 bo'lgan talabalar ro'yxati hozircha bo'sh.")

@bot.message_handler(func=lambda m: m.text == "🔄 Rolni o'zgartirish")
def change_role(m):
    start(m)

@bot.message_handler(func=lambda m: True)
def fallback(m):
    bot.send_message(m.chat.id, "Menyudan tanlang:", reply_markup=main_menu())

# --- Flask / Webhook ---
@app.route("/", methods=["GET"])
def index():
    return "Kafedra bot ishlayapti ✅", 200

@app.route("/webhook", methods=["POST"])
def webhook():
    if request.headers.get("content-type") == "application/json":
        json_str = request.get_data().decode("utf-8")
        update = telebot.types.Update.de_json(json_str)
        bot.process_new_updates([update])
        return "OK", 200
    return "Bad request", 400

@app.route("/setwebhook", methods=["GET"])
def set_webhook():
    if not WEBHOOK_URL:
        return "WEBHOOK_URL env yo'q", 400
    bot.remove_webhook()
    ok = bot.set_webhook(url=WEBHOOK_URL + "/webhook")
    return f"Webhook o'rnatildi: {ok} -> {WEBHOOK_URL}/webhook", 200

if __name__ == "__main__":
    port = int(os.getenv("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
