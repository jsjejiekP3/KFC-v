import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import requests
import time
import threading

# ---------- কনফিগারেশন ----------
TOKEN = "8699795750:AAF5_PNKzHF_GEGUK5W1E51wuHHfKG-WNPQ"
ADMIN_ID = 8961596390  # শুধু প্রয়োজনে রাখা হলো, কিন্তু কমান্ড নেই

bot = telebot.TeleBot(TOKEN)
user_accounts = {}

# ---------- প্রিমিয়াম ইমোজি (প্রথম বট থেকে নেওয়া) ----------
PEM = {
    "ok": "✅",
    "no": "❌",
    "warn": "⚠️",
    "mail": "📧",
    "inbox": "📭",
    "refresh": "🔄",
    "gen": "➕",
    "browser": "🌐"
}

# ---------- মেইল.টিএম অ্যাকাউন্ট তৈরি (রিট্রাই সহ) ----------
def create_mail_tm_account(user_id):
    session = requests.Session()
    for _ in range(3):
        try:
            domains_res = session.get("https://api.mail.tm/domains", timeout=10)
            if domains_res.status_code != 200:
                continue
            domains = domains_res.json().get('hydra:member', [])
            if not domains:
                continue
            domain = domains[0]['domain']
            username = f"user{user_id}{int(time.time() * 1000)}"
            email = f"{username}@{domain}"
            password = f"Pass{user_id}123!@#"

            acc_res = session.post("https://api.mail.tm/accounts",
                                   json={"address": email, "password": password}, timeout=10)
            if acc_res.status_code not in [200, 201]:
                continue

            token_res = session.post("https://api.mail.tm/token",
                                     json={"address": email, "password": password}, timeout=10)
            if token_res.status_code == 200:
                token = token_res.json().get("token")
                user_accounts[user_id] = {"email": email, "token": token, "last_msg_id": None}
                return email
        except Exception:
            time.sleep(1)
            continue
    return None

# ---------- ইনলাইন কীবোর্ড (দুটি বাটন) ----------
def get_main_markup():
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton(f"{PEM['gen']} Generate New / Delete", callback_data="generate"),
        InlineKeyboardButton(f"{PEM['refresh']} Refresh", callback_data="refresh")
    )
    return markup

# ---------- /start কমান্ড ----------
@bot.message_handler(commands=['start'])
def start(message):
    welcome_text = (
        f"{PEM['mail']} <b>স্বাগতম!</b>\n\n"
        f"আপনার অস্থায়ী মেইল বট সচল আছে।\n"
        f"নিচের বাটন ব্যবহার করে নতুন মেইল তৈরি করুন অথবা ইনবক্স রিফ্রেশ করুন।\n\n"
        f"{PEM['warn']} <i>পুরনো মেইল স্বয়ংক্রিয়ভাবে ডিলিট হবে নতুন তৈরি করার সময়।</i>"
    )
    bot.send_message(message.chat.id, welcome_text, parse_mode="HTML", reply_markup=get_main_markup())

# ---------- কলব্যাক হ্যান্ডলার ----------
@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    if call.data == "generate":
        # নতুন ইমেইল তৈরি
        email = create_mail_tm_account(call.from_user.id)
        if not email:
            bot.answer_callback_query(call.id, "⚠️ সার্ভারে চাপ, আবার চেষ্টা করুন।", show_alert=True)
            return

        # পুরনো অ্যাকাউন্ট রিপ্লেস হয়ে গেছে
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton(f"{PEM['browser']} Open in Browser", url="https://mail.tm/"))
        response_text = (
            f"{PEM['ok']} <b>নতুন অস্থায়ী মেইল তৈরি হয়েছে</b>\n\n"
            f"<code>{email}</code>\n\n"
            f"{PEM['inbox']} <i>ইনবক্স চেক করতে 'Refresh' বাটন ব্যবহার করুন।</i>"
        )
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=response_text,
            parse_mode="HTML",
            reply_markup=markup
        )
        bot.answer_callback_query(call.id, "✅ নতুন মেইল তৈরি হয়েছে!")

    elif call.data == "refresh":
        user_id = call.from_user.id
        if user_id not in user_accounts:
            bot.answer_callback_query(call.id, "⚠️ প্রথমে 'Generate New' বাটন থেকে মেইল তৈরি করুন।", show_alert=True)
            return

        try:
            headers = {"Authorization": f"Bearer {user_accounts[user_id]['token']}"}
            res = requests.get("https://api.mail.tm/messages", headers=headers, timeout=10).json()
            msgs = res.get("hydra:member", [])

            if not msgs:
                bot.answer_callback_query(call.id, "📭 ইনবক্স খালি, এখনো কোনো মেসেজ আসেনি।")
                # মেসেজ আপডেট না করেই শুধু নোটিফিকেশন
                return

            # সর্বশেষ মেসেজ দেখানো
            msg = msgs[0]
            msg_id = msg['id']
            detail_res = requests.get(f"https://api.mail.tm/messages/{msg_id}", headers=headers, timeout=10).json()
            sender = detail_res.get('from', {}).get('address', 'Unknown')
            subject = detail_res.get('subject', 'No Subject')
            text_body = detail_res.get('text', detail_res.get('intro', 'No Content'))

            # ওটিপি এক্সট্র্যাক্ট করার চেষ্টা (যদি থাকে)
            otp = None
            import re
            match = re.search(r'\b(\d{4,8})\b', text_body)
            if match:
                otp = match.group(1)

            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton(f"{PEM['browser']} Open in Browser", url="https://mail.tm/"))

            msg_text = (
                f"{PEM['mail']} <b>নতুন মেসেজ</b>\n\n"
                f"📤 <b>From:</b> {sender}\n"
                f"📌 <b>Subject:</b> {subject}\n"
                f"{'🔑 <b>OTP:</b> ' + otp if otp else ''}\n\n"
                f"<i>{text_body[:500]}{'...' if len(text_body)>500 else ''}</i>"
            )
            bot.edit_message_text(
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                text=msg_text,
                parse_mode="HTML",
                reply_markup=markup
            )
            bot.answer_callback_query(call.id, "✅ ইনবক্স রিফ্রেশ করা হয়েছে!")

        except Exception as e:
            bot.answer_callback_query(call.id, "⚠️ ইনবক্স চেক করতে সমস্যা হয়েছে, আবার চেষ্টা করুন।", show_alert=True)

# ---------- অটো চেকার (ব্যাকগ্রাউন্ড থ্রেড) ----------
def auto_checker():
    while True:
        try:
            for user_id, data in list(user_accounts.items()):
                try:
                    headers = {"Authorization": f"Bearer {data['token']}"}
                    res = requests.get("https://api.mail.tm/messages", headers=headers, timeout=10).json()
                    msgs = res.get("hydra:member", [])
                    if msgs and msgs[0]['id'] != data.get('last_msg_id'):
                        user_accounts[user_id]['last_msg_id'] = msgs[0]['id']
                        msg = msgs[0]
                        msg_id = msg['id']
                        detail_res = requests.get(f"https://api.mail.tm/messages/{msg_id}", headers=headers, timeout=10).json()
                        sender = detail_res.get('from', {}).get('address', 'Unknown')
                        subject = detail_res.get('subject', 'No Subject')
                        text_body = detail_res.get('text', detail_res.get('intro', 'No Content'))

                        # ওটিপি এক্সট্র্যাক্ট
                        import re
                        otp = None
                        match = re.search(r'\b(\d{4,8})\b', text_body)
                        if match:
                            otp = match.group(1)

                        markup = InlineKeyboardMarkup()
                        markup.add(InlineKeyboardButton(f"{PEM['browser']} Open in Browser", url="https://mail.tm/"))

                        auto_msg = (
                            f"{PEM['mail']} <b>নতুন মেসেজ (অটো)</b>\n\n"
                            f"📤 <b>From:</b> {sender}\n"
                            f"📌 <b>Subject:</b> {subject}\n"
                            f"{'🔑 <b>OTP:</b> ' + otp if otp else ''}\n\n"
                            f"<i>{text_body[:500]}{'...' if len(text_body)>500 else ''}</i>"
                        )
                        bot.send_message(user_id, auto_msg, parse_mode="HTML", reply_markup=markup)
                except:
                    pass
        except:
            pass
        time.sleep(5)

threading.Thread(target=auto_checker, daemon=True).start()

# ---------- বট চালু ----------
print("🟢 Email Bot started with inline keyboard.")
bot.infinity_polling(skip_pending=True)