"""FinoBot: فروش پرمیوم، استارز، گیفت و VPN در تلگرام"""
import os
import re
import math
import time
import sqlite3
import logging
from pathlib import Path
from logging.handlers import RotatingFileHandler
from datetime import datetime, timezone, timedelta

import httpx
from dotenv import load_dotenv
from telegram import (Update, ReplyKeyboardMarkup, KeyboardButton,
                      InlineKeyboardButton as Btn, InlineKeyboardMarkup as Markup)
from telegram.ext import (Application, CommandHandler, MessageHandler, CallbackQueryHandler,
                          TypeHandler, ApplicationHandlerStop, ContextTypes, filters)

# ══════════════════════ تنظیمات ══════════════════════
BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
if not ENV_PATH.exists():
    ENV_PATH = BASE_DIR.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=False)

TOKEN = (os.getenv("BOT_TOKEN") or "").strip()
try:
    ADMIN_ID = int((os.getenv("ADMIN_ID") or "0").strip())
except ValueError:
    ADMIN_ID = 0

CARD_NUMBER = re.sub(r"[\s-]", "", os.getenv("CARD_NUMBER", ""))
CARD_OWNER = (os.getenv("CARD_OWNER") or "").strip()
CHANNEL = (os.getenv("CHANNEL") or "").strip()
CHANNEL_URL = (os.getenv("CHANNEL_URL") or "").strip()
MAX_RECEIPT_BYTES = 10 * 1024 * 1024

logger = logging.getLogger("finobot")
logger.setLevel(logging.INFO)
if not logger.handlers:
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    file_handler = RotatingFileHandler(
        BASE_DIR / "finobot.log", maxBytes=1_000_000, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    logger.propagate = False

# ══════════════════════ قیمت‌ها ══════════════════════
PLANS = {"3": (14, "⭐"), "6": (18, "❤️"), "12": (32, "⚡")}          # تتر
PREMIUM_DAYS = {3: 90, 6: 180, 12: 365}

STAR_PACKS = {50: 0.95, 100: 1.9, 250: 4.75, 500: 9.5, 1000: 19}      # تتر
STAR_PRICE = 0.019
MIN_STARS, MAX_STARS = 50, 100_000

GIFTS = {  # نام: (قیمت به تتر، جمله‌ی مخصوص)
    "تدی 🧸": (0.255, "یه بغل نرم، از راه دور 🤗"),
    "قلب 💝": (0.255, "یه قلب کوچیک، که خیلی حرف داره ✨"),
    "جعبه کادو 🎁": (0.425, "نصف کیفش به باز کردنشه 🎊"),
    "گل 🌹": (0.425, "یه شاخه گل برای کسی که حالتو خوب می‌کنه 🌿"),
    "کیک تولد 🎂": (0.85, "شمع‌ها روشن! تولدش رو شیرین کن 🕯"),
    "دسته گل 💐": (0.85, "یه باغ کوچیک، مستقیم توی چتش 🌸"),
    "موشک 🚀": (0.85, "کمربندها رو ببندید، داریم می‌فرستیمش! 🌌"),
    "شامپاین 🍾": (0.85, "به سلامتی خبرای خوب 🎉"),
    "جام 🏆": (1.7, "برای قهرمان زندگیت 🥇"),
    "حلقه 💍": (1.7, "برای رفاقت و عشقی که می‌خوای بمونه 💫"),
    "الماس 💎": (1.7, "کمیاب و درخشان، مثل خودِ گیرنده‌ش 🌟"),
}

VPN_PACKS = [10, 20, 30, 50, 100]             # گیگ
VPN_PER_GB = 4_000                            # تومان
VPN_EXTRA = {1: 0, 2: 40_000, 3: 80_000}      # تومان
VPN_MIN, VPN_MAX = 10, 500

# ───── کانفیگ نت ملی (قیمت‌ها به هزار تومان) ─────
NET_GB = [1, 2, 3, 4, 5, 10, 25, 50]
NET_PERIODS = {1: "یک روزه", 7: "یک هفته‌ای", 30: "یک ماهه"}
NET_PRICES = {1:  dict(zip(NET_GB, [20, 40, 60, 80, 100, 200, 500, 1000])),
              7:  dict(zip(NET_GB, [30, 60, 90, 120, 150, 300, 750, 1500])),
              30: dict(zip(NET_GB, [40, 80, 120, 160, 200, 400, 1000, 2000]))}

ROUND_PREMIUM = 1_000_000     # رند به بالا: ۱۰۰ هزار تومان (به ریال)
ROUND_SMALL = 100_000         # استارز و گیفت: ۱۰ هزار تومان (به ریال)

# ══════════════════════ دکمه‌های منو ══════════════════════
VPN, BUY, STARS = "🛡 خرید VPN", "💎 خرید پرمیوم", "🌟 خرید استارز"
GIFT, ORDERS = "🎀 خرید گیفت", "📦 سفارش‌های من"
SUPPORT, PARTNER = "📞 ارتباط با پشتیبانی", "🤝 پنل همکاری"
ADMIN = "🛠 پنل مدیریت"
NET = "🔥 کانفیگ نت ملی"
MENU_BUTTONS = (NET, VPN, BUY, STARS, GIFT, ORDERS, SUPPORT, PARTNER, ADMIN)

# رنگ دکمه‌ها: "primary" آبی، "success" سبز، "danger" قرمز
MENU_COLORS = {NET: "danger"}

# ══════════════════════ متن‌ها ══════════════════════
PROMO_TEXT = "🤖 Need a Custom Telegram Bot?\\nI build Telegram bots tailored to your needs.\\nContact: @IliaAzad — https://t.me/IliaAzad"\nWELCOME = "سلام، خوش اومدی ❤️\\nچی لازم داری؟ از دکمه‌های پایین انتخاب کن 👇\\n\\n" + PROMO_TEXT
PRICE_ERROR = "الان نتونستم قیمت رو بگیرم 😕 چند دقیقه دیگه دوباره امتحان کن."
NET_INTRO = ("⚡️ نت بین‌الملل قطع شد؟ تو وصل بمون!\n\n"
             "این کانفیگ روی *نت ملی* هم وصل می‌شه 😎\n"
             "وقتی بقیه دارن هی دکمه‌ی اتصال رو می‌زنن، تو کارِت راه افتاده.\n\n"
             "چند وقته می‌خوایش؟ 👇")
ASK_CONFIG_NAME = ("حالا بگو اسم کانفیگت چی باشه؟ ✍️\n"
                   "انگلیسی بنویس، مثلاً: ali_phone")

STATUS = {"pending": "⏳ داریم بررسیش می‌کنیم",
          "approved": "✅ تأیید شده، در حال انجام",
          "done": "🎉 انجام شد",
          "rejected": "❌ تأیید نشد"}

REASONS = {"1": "عکس رسید واضح یا معتبر نیست",
           "2": "مبلغ واریزی با مبلغ سفارش یکی نیست",
           "3": "پول به حساب ما نرسیده"}

# ══════════════════════ دیتابیس ══════════════════════
DB_PATH = BASE_DIR / "finobot.db"
BACKUP_DIR = BASE_DIR / "backups"


def backup_database(keep=10):
    """Create a consistent SQLite backup before opening/migrating the database."""
    if not DB_PATH.exists() or DB_PATH.stat().st_size == 0:
        return None

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_path = BACKUP_DIR / f"finobot_{stamp}.sqlite3"
    source = sqlite3.connect(str(DB_PATH), timeout=30)
    target = sqlite3.connect(str(backup_path), timeout=30)
    try:
        source.backup(target)
        target.commit()
    except Exception:
        target.close()
        backup_path.unlink(missing_ok=True)
        raise
    finally:
        source.close()
        target.close()

    backups = sorted(BACKUP_DIR.glob("finobot_*.sqlite3"), reverse=True)
    for old_backup in backups[keep:]:
        old_backup.unlink(missing_ok=True)
    logger.info("Database backup created: %s", backup_path.name)
    return backup_path


try:
    backup_database()
except Exception:
    logger.exception("Database backup failed; startup will stop to protect existing data")
    raise

db = sqlite3.connect(str(DB_PATH), timeout=30)
db.row_factory = sqlite3.Row
db.execute("PRAGMA journal_mode=WAL")
db.execute("PRAGMA busy_timeout=5000")
db.executescript("""
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, joined REAL);
CREATE TABLE IF NOT EXISTS orders(
    id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, months INTEGER,
    amount INTEGER, account TEXT, file_id TEXT, file_type TEXT,
    status TEXT DEFAULT 'pending', created REAL, expires REAL);
CREATE TABLE IF NOT EXISTS blocked(user_id INTEGER PRIMARY KEY, created REAL);
CREATE TABLE IF NOT EXISTS vpn_tests(user_id INTEGER PRIMARY KEY, created REAL);
""")
# ستون‌هایی که بعداً اضافه شده‌اند (سفارش‌های قبلی حفظ می‌شوند)
existing = {c["name"] for c in db.execute("PRAGMA table_info(orders)")}
for column, kind in (("stars", "INTEGER DEFAULT 0"), ("gift", "TEXT"),
                     ("gb", "INTEGER DEFAULT 0"), ("cfg_name", "TEXT"),
                     ("net_days", "INTEGER DEFAULT 0")):
    if column not in existing:
        db.execute(f"ALTER TABLE orders ADD COLUMN {column} {kind}")
db.commit()


def get_order(order_id):
    return db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()


def is_blocked(user_id):
    return db.execute("SELECT 1 FROM blocked WHERE user_id=?", (user_id,)).fetchone() is not None


# ══════════════════════ ابزارها ══════════════════════
def jalali(gy, gm, gd):
    """تبدیل تاریخ میلادی به شمسی"""
    g_days = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    y2 = gy + 1 if gm > 2 else gy
    days = (355666 + 365 * gy + (y2 + 3) // 4 - (y2 + 99) // 100
            + (y2 + 399) // 400 + gd + g_days[gm - 1])
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        return jy, 1 + days // 31, 1 + days % 31
    return jy, 7 + (days - 186) // 30, 1 + (days - 186) % 30


def when(o):
    t = datetime.fromtimestamp(o["created"], timezone(timedelta(hours=3, minutes=30)))
    y, m, d = jalali(t.year, t.month, t.day)
    return f"{y}/{m:02}/{d:02} - {t:%H:%M}"


def code(o):
    """کد فاکتور، فقط برای مدیر"""
    letter = "N" if o["net_days"] else "V" if o["gb"] else "S" if o["stars"] else "G" if o["gift"] else "P"
    return f"{letter}-{o['id']}"


def product(o):
    if o["net_days"]:
        return f"کانفیگ نت ملی {o['gb']} گیگ، {NET_PERIODS[o['net_days']]}"
    if o["gb"]:
        return f"VPN {o['gb']} گیگ، {o['months']} ماهه"
    if o["gift"]:
        return f"گیفت {o['gift']}"
    if o["stars"]:
        return f"{o['stars']:,} استارز"
    return f"پرمیوم {o['months']} ماهه"


def target_label(o):
    return f"کانفیگ: {o['cfg_name']}" if o["cfg_name"] else f"برای: {o['account']}"


def to_rial(usdt, rate, step):
    exact = round(usdt * rate)
    return -(-exact // step) * step


def vpn_price(gb, months):
    return gb * VPN_PER_GB + VPN_EXTRA[months]      # تومان


# ══════════════════════ قیمت تتر ══════════════════════
cache = {"rate": None, "time": 0}


async def get_usdt_rial():
    if cache["rate"] and time.time() - cache["time"] < 60:
        return cache["rate"]
    async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
        r = await client.get("https://apiv2.nobitex.ir/market/stats",
                             params={"srcCurrency": "usdt", "dstCurrency": "rls"})
        r.raise_for_status()
        rate = float(r.json()["stats"]["usdt-rls"]["latest"])
    cache.update(rate=rate, time=time.time())
    return rate


async def rate_or_warn(message):
    try:
        return await get_usdt_rial()
    except Exception as error:
        logger.warning("Nobitex API error: %r", error)
        await message.reply_text(PRICE_ERROR)
        return None


# ══════════════════════ کیبوردها ══════════════════════
BACK_ROW = [Btn("↩️ بی‌خیال، برگرد", callback_data="cancel")]
CANCEL = Markup([BACK_ROW])


def menu(user_id):
    rows = [[NET], [VPN], [BUY, STARS], [GIFT, ORDERS], [SUPPORT, PARTNER]]
    if user_id == ADMIN_ID:
        rows.append([ADMIN])
    keys = [[KeyboardButton(text, style=MENU_COLORS.get(text)) for text in row] for row in rows]
    return ReplyKeyboardMarkup(keys, resize_keyboard=True)


def choices(rows):
    return Markup(rows + [BACK_ROW])


def review_buttons(order_id):
    return Markup([[Btn("🟢 تأیید", callback_data=f"ok:{order_id}", style="success"),
                    Btn("🔴 رد", callback_data=f"no:{order_id}", style="danger")]])


def reason_buttons(order_id):
    rows = [[Btn(text, callback_data=f"rj:{order_id}:{key}")] for key, text in REASONS.items()]
    rows.append([Btn("✍️ دلیل دیگه", callback_data=f"rj:{order_id}:0")])
    rows.append([Btn("🔙 برگشت", callback_data=f"back:{order_id}")])
    return Markup(rows)


def block_button(user_id):
    if is_blocked(user_id):
        return Btn("✅ رفع مسدودی", callback_data=f"unblock:{user_id}")
    return Btn("🚫 مسدود کردن کاربر", callback_data=f"block:{user_id}")


def chat_buttons(user_id):
    return Markup([[Btn("💬 پاسخ", callback_data=f"chat:{user_id}"),
                    Btn("🔚 پایان گفتگو", callback_data=f"end:{user_id}")],
                   [block_button(user_id)]])


def done_button(o):
    rows = [[Btn("🎉 انجام شد", callback_data=f"done:{o['id']}", style="success")]]
    if o["gb"]:
        rows.insert(0, [Btn("📤 ارسال کانفیگ", callback_data=f"cfg:{o['user_id']}")])
    return Markup(rows)


# ══════════════════════ مدیر ══════════════════════
async def notify(context, text):
    if ADMIN_ID:
        try:
            await context.bot.send_message(ADMIN_ID, text)
        except Exception as error:
            logger.warning("Admin notification failed: %r", error)


def admin_details(o):
    """همه‌ی اطلاعات سفارش، فقط برای مدیر"""
    user = db.execute("SELECT name FROM users WHERE id=?", (o["user_id"],)).fetchone()
    lines = [f"🧾 فاکتور {code(o)}",
             f"🕒 {when(o)}",
             f"👤 {user['name'] if user else '-'} (آیدی عددی: {o['user_id']})",
             f"🛍 {product(o)}"]
    if o["cfg_name"]:
        lines.append(f"🏷 اسم کانفیگ: {o['cfg_name']}")
    lines.append(f"📌 اکانت: {o['account']}")
    lines.append(f"💰 {o['amount']:,} ریال")
    return "\n".join(lines)


async def send_receipt_to_admin(context, order_id):
    o = get_order(order_id)
    caption = (f"ID: {o['user_id']}\n{admin_details(o)}\n\n"
               "⚠️ مبلغ رسید رو با حساب بانک چک کن.")
    send = context.bot.send_photo if o["file_type"] == "photo" else context.bot.send_document
    await send(ADMIN_ID, o["file_id"], caption=caption, reply_markup=review_buttons(order_id))


async def show_admin_panel(message):
    await message.reply_text("پنل مدیریت:", reply_markup=Markup([
        [Btn("📊 آمار", callback_data="adm:stats"),
         Btn("🔔 منتظر تأیید", callback_data="adm:pending")],
        [Btn("🚚 منتظر انجام", callback_data="adm:todo")],
        [Btn("📋 سفارش‌ها", callback_data="adm:orders"),
         Btn("👥 کاربرها", callback_data="adm:users")],
        [Btn("🚫 کاربرهای مسدود", callback_data="adm:blocked")]]))


async def admin_report(context, message, name):
    if name == "stats":
        users = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        count, total = db.execute("SELECT COUNT(*), COALESCE(SUM(amount),0) FROM orders "
                                  "WHERE status IN ('approved','done')").fetchone()
        await message.reply_text(
            f"👥 کاربرها: {users}\n✅ فروش موفق: {count}\n💰 جمع: {total:,} ریال")
    elif name == "pending":
        rows = db.execute("SELECT id FROM orders WHERE status='pending' LIMIT 10").fetchall()
        if not rows:
            await message.reply_text("سفارشی منتظر تأیید نیست.")
        for o in rows:
            await send_receipt_to_admin(context, o["id"])
    elif name == "todo":
        rows = db.execute("SELECT * FROM orders WHERE status='approved' LIMIT 10").fetchall()
        if not rows:
            await message.reply_text("سفارشی منتظر انجام نیست.")
        for o in rows:
            await message.reply_text(admin_details(o), reply_markup=done_button(o))
    elif name == "orders":
        rows = db.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 20").fetchall()
        lines = [f"{code(o)} | {product(o)} | {o['cfg_name'] or o['account']}\n"
                 f"{STATUS[o['status']]} | {when(o)}" for o in rows]
        await message.reply_text("\n\n".join(lines) or "هنوز سفارشی نیست.")
    elif name == "blocked":
        rows = db.execute("SELECT user_id FROM blocked ORDER BY created DESC LIMIT 20").fetchall()
        if not rows:
            await message.reply_text("کسی مسدود نیست.")
            return
        await message.reply_text("🚫 مسدودها (برای رفع مسدودی بزن):", reply_markup=Markup(
            [[Btn(f"✅ رفع مسدودی {r['user_id']}", callback_data=f"unblock:{r['user_id']}")]
             for r in rows]))
    elif name == "users":
        rows = db.execute("SELECT * FROM users ORDER BY joined DESC LIMIT 20").fetchall()
        await message.reply_text(
            "\n".join(f"{u['name']} | {u['id']}" for u in rows) or "هنوز کاربری نیست.")


# ══════════════════════ عضویت ══════════════════════
async def register(update, context):
    user = update.effective_user
    new = db.execute("INSERT OR IGNORE INTO users VALUES(?,?,?)",
                     (user.id, user.full_name, time.time())).rowcount
    db.commit()
    if new and user.id != ADMIN_ID:
        await notify(context, f"👋 کاربر جدید: {user.full_name}\nID: {user.id}")


async def is_member(context, user_id):
    try:
        m = await context.bot.get_chat_member(CHANNEL, user_id)
    except Exception as error:
        logger.warning("Channel membership check failed: %r", error)
        return False
    return (m.status in ("member", "administrator", "creator")
            or (m.status == "restricted" and m.is_member))


async def force_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """قبل از همه‌ی بخش‌ها اجرا می‌شود"""
    user, query = update.effective_user, update.callback_query
    if not user or not (query or update.message):
        return
    if user.id != ADMIN_ID and is_blocked(user.id):
        context.user_data.clear()
        if query:
            await query.answer("🚫 دسترسیت به ربات بسته شده.", show_alert=True)
        else:
            await update.message.reply_text("🚫 دسترسیت به ربات بسته شده.")
        raise ApplicationHandlerStop
    checking = bool(query) and query.data == "check_join"
    if user.id == ADMIN_ID or await is_member(context, user.id):
        if not checking:
            return
        await query.answer("مرسی که عضو شدی ✅")
        await register(update, context)
        await query.message.reply_text(WELCOME, reply_markup=menu(user.id))
    elif checking:
        await query.answer("هنوز عضو کانال نشدی ❗️", show_alert=True)
    else:
        if query:
            await query.answer()
        await update.effective_message.reply_text(
            "قبل از شروع، عضو کانالمون شو 🙏",
            reply_markup=Markup([[Btn("📢 عضویت در کانال", url=CHANNEL_URL, style="primary")],
                                 [Btn("✔️ عضو شدم", callback_data="check_join", style="success")]]))
    raise ApplicationHandlerStop


# ══════════════════════ صفحه‌های فروشگاه ══════════════════════
async def show_plans(message):
    rate = await rate_or_warn(message)
    if rate:
        rows = [[Btn(f"{emoji} {m} ماهه: {to_rial(usdt, rate, ROUND_PREMIUM):,} ریال",
                     callback_data=f"plan:{m}")] for m, (usdt, emoji) in PLANS.items()]
        await message.reply_text("پرمیوم چند ماهه می‌خوای؟", reply_markup=choices(rows))


async def show_stars(message):
    rate = await rate_or_warn(message)
    if rate:
        rows = [[Btn(f"🌟 {n:,} استارز: {to_rial(usdt, rate, ROUND_SMALL):,} ریال",
                     callback_data=f"stars:{n}")] for n, usdt in STAR_PACKS.items()]
        rows.append([Btn("✏️ یه تعداد دیگه", callback_data="stars:custom")])
        await message.reply_text("چند تا استارز لازم داری؟", reply_markup=choices(rows))


async def show_gifts(message):
    rate = await rate_or_warn(message)
    if rate:
        rows = [[Btn(f"{name}: {to_rial(usdt, rate, ROUND_SMALL):,} ریال",
                     callback_data=f"gift:{i}")]
                for i, (name, (usdt, _)) in enumerate(GIFTS.items())]
        await message.reply_text("کدوم گیفت رو بفرستیم؟ 🎀", reply_markup=choices(rows))


async def show_net_periods(message):
    rows = [[Btn(f"⏱ {label}", callback_data=f"nd:{days}")]
            for days, label in NET_PERIODS.items()]
    await message.reply_text(NET_INTRO, parse_mode="Markdown", reply_markup=choices(rows))


async def show_net_volumes(message, days):
    rows = [[Btn(f"📶 {g} گیگ: {NET_PRICES[days][g] * 1000:,} تومان",
                 callback_data=f"nv:{days}:{g}")] for g in NET_GB]
    await message.reply_text(f"کانفیگ {NET_PERIODS[days]}، چند گیگ؟",
                             reply_markup=choices(rows))


async def ask_config_name(message, context, **pending):
    """بعد از انتخاب قیمت، اسم کانفیگ پرسیده می‌شود"""
    context.user_data.clear()
    context.user_data.update(state="cfg_name", pending=pending)
    await message.reply_text(ASK_CONFIG_NAME, reply_markup=CANCEL)


async def show_volumes(message):
    rows = [[Btn("🎁 اول تست کن (۱ گیگ)", callback_data="vpntest")]]
    rows += [[Btn(f"📶 {g} گیگ: {vpn_price(g, 1):,} تومان", callback_data=f"vpn:{g}")]
             for g in VPN_PACKS]
    rows.append([Btn("✏️ یه حجم دیگه", callback_data="vpn:custom")])
    await message.reply_text("چند گیگ می‌خوای؟ (قیمت‌ها برای یک ماهه)",
                             reply_markup=choices(rows))


async def show_durations(message, gb):
    rows = [[Btn(f"🗓 {m} ماهه: {vpn_price(gb, m):,} تومان", callback_data=f"vm:{gb}:{m}")]
            for m in VPN_EXTRA]
    await message.reply_text(f"{gb} گیگ، برای چند ماه؟", reply_markup=choices(rows))


# ══════════════════════ سفارش ══════════════════════
async def ask_payment(message, context, user, usdt=0, months=0, stars=0, gift=None, gb=0, net_days=0):
    cfg_name = context.user_data.get("cfg_name") if gb else None
    if net_days:
        amount = NET_PRICES[net_days][gb] * 1000 * 10        # ریال
    elif gb:
        amount = vpn_price(gb, months) * 10          # ریال
    else:
        rate = await rate_or_warn(message)
        if not rate:
            return
        amount = to_rial(usdt, rate, ROUND_SMALL if stars or gift else ROUND_PREMIUM)

    context.user_data.clear()
    context.user_data.update(months=months, stars=stars, gift=gift, gb=gb,
                             cfg_name=cfg_name, net_days=net_days, amount=amount)
    item = product(context.user_data)
    name_line = f"\nاسم کانفیگ: {cfg_name}" if cfg_name else ""
    await message.reply_text(
        f"انتخاب خوبیه 👌\n\n"
        f"🛍 {item}{name_line}\n"
        f"💰 <code>{amount}</code> ریال ({amount // 10:,} تومان)\n\n"
        f"💳 این شماره کارت:\n<code>{CARD_NUMBER}</code>\n"
        f"به نام {CARD_OWNER}\n\n"
        "فقط حواست باشه دقیقاً همین مبلغ رو بزنی، وگرنه سفارش تأیید نمی‌شه.\n"
        "واریز کردی، دکمه‌ی پایین رو بزن و رسید رو بفرست.",
        parse_mode="HTML",
        reply_markup=choices([[Btn("🧾 ارسال رسید", callback_data="receipt", style="success")]]))
    await notify(context, f"👀 {user.full_name} انتخاب کرد: {item} ({amount:,} ریال)")


async def place_order(message, context, user, account):
    d = context.user_data
    order_id = db.execute(
        "INSERT INTO orders(user_id, months, stars, gift, gb, cfg_name, net_days, amount, account, "
        "file_id, file_type, created) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (user.id, d["months"], d["stars"], d["gift"], d["gb"], d["cfg_name"], d["net_days"], d["amount"],
         account, d["file_id"], d["file_type"], time.time())).lastrowid
    db.commit()
    context.user_data.clear()
    order = get_order(order_id)
    await message.reply_text(
        f"سفارشت ثبت شد ✅\n🧾 کد پیگیری: {code(order)}\n🕒 {when(order)}\n"
        "رسید رو چک می‌کنیم و همین‌جا بهت خبر می‌دیم.",
        reply_markup=menu(user.id))
    try:
        await send_receipt_to_admin(context, order_id)
    except Exception as error:
        logger.exception("Receipt for order %s could not be sent to admin", order_id)


async def request_vpn_test(context, message, user):
    name = context.user_data.get("cfg_name")
    context.user_data.clear()
    new = db.execute("INSERT OR IGNORE INTO vpn_tests VALUES(?,?)",
                     (user.id, time.time())).rowcount
    db.commit()
    if not new:
        await message.reply_text("تو قبلاً اکانت تست گرفتی 🙂")
        return
    details = f"ID: {user.id}\n🎁 درخواست اکانت تست ۱ گیگ\n👤 {user.full_name}"
    if name:
        details += f"\n🏷 اسم کانفیگ: {name}"
    try:
        await context.bot.send_message(ADMIN_ID, details, reply_markup=Markup(
            [[Btn("📤 ارسال کانفیگ", callback_data=f"testcfg:{user.id}")],
             [block_button(user.id)]]))
    except Exception as error:
        logger.exception("VPN test request failed")
        db.execute("DELETE FROM vpn_tests WHERE user_id=?", (user.id,))
        db.commit()
        await message.reply_text("الان نشد ثبتش کنم 😕 یه کم دیگه دوباره امتحان کن.")
        return
    await message.reply_text("درخواست تستت رسید ✅ کانفیگ رو همین‌جا برات می‌فرستیم.")


async def show_my_orders(message, user_id):
    rows = db.execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 10",
                      (user_id,)).fetchall()
    if not rows:
        await message.reply_text("هنوز چیزی سفارش ندادی 🙂")
        return
    lines = [f"🛍 {product(o)}\n{target_label(o)}\n{STATUS[o['status']]}" for o in rows]

    premium = db.execute("SELECT account, MAX(expires) AS e FROM orders WHERE user_id=? "
                         "AND gb=0 AND expires>? GROUP BY account",
                         (user_id, time.time())).fetchall()
    for p in premium:
        days = math.ceil((p["e"] - time.time()) / 86400)
        lines.append(f"🗓 پرمیوم {p['account']}: {days} روز مونده")

    vpns = db.execute("SELECT * FROM orders WHERE user_id=? AND gb>0 AND expires>?",
                      (user_id, time.time())).fetchall()
    for v in vpns:
        days = math.ceil((v["expires"] - time.time()) / 86400)
        name = v["cfg_name"] or f"{v['gb']} گیگ"
        lines.append(f"🛡 کانفیگ {name}: {days} روز مونده")
    await message.reply_text("\n\n".join(lines))


async def approve_order(context, message, order_id):
    updated = db.execute(
        "UPDATE orders SET status='approved' WHERE id=? AND status='pending'",
        (order_id,))
    db.commit()
    if updated.rowcount != 1:
        await message.reply_text("این سفارش قبلاً بررسی شده یا وجود نداره.")
        return
    o = get_order(order_id)
    await message.reply_text(f"✅ تأیید شد. انجامش بده و بعد دکمه رو بزن.\n\n{admin_details(o)}",
                             reply_markup=done_button(o))
    extra = ("کانفیگت همین‌جا برات ارسال می‌شه." if o["gb"]
             else f"تا چند ساعت دیگه برای {o['account']} انجامش می‌دیم.")
    await context.bot.send_message(o["user_id"], f"پرداختت تأیید شد ✅\n{extra}")


async def complete_order(context, message, order_id):
    o = get_order(order_id)
    if not o or o["status"] != "approved":
        await message.reply_text("این سفارش قبلاً انجام شده یا هنوز تأیید نشده.")
        return False
    if o["gb"]:
        days, last = o["net_days"] or o["months"] * 30, 0
    else:
        days = PREMIUM_DAYS.get(o["months"])
        last = db.execute("SELECT MAX(expires) FROM orders WHERE account=? "
                          "AND status='done' AND gb=0", (o["account"],)).fetchone()[0]
    expires = max(time.time(), last or 0) + days * 86400 if days else None
    updated = db.execute(
        "UPDATE orders SET status='done', expires=? WHERE id=? AND status='approved'",
        (expires, order_id))
    db.commit()
    if updated.rowcount != 1:
        await message.reply_text("این سفارش هم‌زمان بررسی شده؛ وضعیتش رو دوباره چک کن.")
        return False
    await context.bot.send_message(
        o["user_id"], f"سفارشت با موفقیت انجام شد 🎉\n{product(o)}\nمرسی که به ما اعتماد کردی ❤️")
    await message.reply_text(f"خبر انجام سفارش {code(o)} برای مشتری رفت.")
    return True


async def reject_order(context, order_id, reason):
    updated = db.execute(
        "UPDATE orders SET status='rejected' WHERE id=? AND status='pending'",
        (order_id,))
    db.commit()
    if updated.rowcount != 1:
        return "این سفارش قبلاً بررسی شده یا وجود نداره."
    o = get_order(order_id)
    await context.bot.send_message(
        o["user_id"],
        f"متأسفانه سفارشت تأیید نشد 😕\nدلیلش: {reason}\n\n"
        "اگه فکر می‌کنی اشتباهی شده، از «ارتباط با پشتیبانی» بهمون پیام بده.")
    return f"❌ سفارش {code(o)} رد شد و دلیلش برای مشتری رفت."


# ══════════════════════ دستورها ══════════════════════
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await register(update, context)
    await update.message.reply_text(WELCOME, reply_markup=menu(update.effective_user.id))


async def my_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(str(update.effective_user.id))


# ══════════════════════ دکمه‌های شیشه‌ای ══════════════════════
async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user, message = query.from_user, query.message
    action, _, value = query.data.partition(":")

    if action == "cancel":
        context.user_data.clear()
        await message.reply_text("باشه، برگشتیم به منو 🙂", reply_markup=menu(user.id))
    elif action == "plan":
        await ask_payment(message, context, user, PLANS[value][0], months=int(value))
    elif action == "stars" and value == "custom":
        context.user_data.clear()
        context.user_data["state"] = "stars"
        await message.reply_text(f"چند تا؟ عددش رو بنویس (حداقل {MIN_STARS})",
                                 reply_markup=CANCEL)
    elif action == "stars":
        await ask_payment(message, context, user, STAR_PACKS[int(value)], stars=int(value))
    elif action == "gift":
        name, (usdt, sentence) = list(GIFTS.items())[int(value)]
        await message.reply_text(sentence)
        await ask_payment(message, context, user, usdt, gift=name)
    elif action == "vpntest":
        await ask_config_name(message, context, test=True)
    elif action == "vpn" and value == "custom":
        context.user_data.clear()
        context.user_data["state"] = "gb"
        await message.reply_text(f"چند گیگ؟ یه عدد از {VPN_MIN} تا {VPN_MAX} بنویس",
                                 reply_markup=CANCEL)
    elif action == "vpn":
        await show_durations(message, int(value))
    elif action == "vm":
        gb, months = map(int, value.split(":"))
        await ask_config_name(message, context, gb=gb, months=months)
    elif action == "nd":
        await show_net_volumes(message, int(value))
    elif action == "nv":
        days, gb = map(int, value.split(":"))
        await ask_config_name(message, context, gb=gb, net_days=days)
    elif action == "receipt":
        if "amount" not in context.user_data:
            await message.reply_text("یه بار دیگه محصولت رو انتخاب کن 🙏")
            return
        context.user_data["state"] = "receipt"
        await message.reply_text("عکس رسید رو همین‌جا بفرست 📸", reply_markup=CANCEL)

    # ───── از این‌جا به بعد فقط مدیر ─────
    elif user.id != ADMIN_ID:
        return
    elif action == "adm":
        await admin_report(context, message, value)
    elif action == "ok":
        await query.edit_message_reply_markup(None)
        await approve_order(context, message, int(value))
    elif action == "no":
        await query.edit_message_reply_markup(reason_buttons(value))
    elif action == "back":
        await query.edit_message_reply_markup(review_buttons(value))
    elif action == "rj":
        order_id, key = value.split(":")
        await query.edit_message_reply_markup(None)
        context.user_data.clear()
        if key == "0":
            context.user_data.update(state="reason", order_id=int(order_id))
            await message.reply_text("دلیل رد رو بنویس:", reply_markup=CANCEL)
        else:
            await message.reply_text(await reject_order(context, int(order_id), REASONS[key]))
    elif action == "done":
        if await complete_order(context, message, int(value)):
            await query.edit_message_reply_markup(None)
    elif action in ("block", "unblock"):
        target = int(value)
        if target == ADMIN_ID:
            return
        if action == "block":
            db.execute("INSERT OR IGNORE INTO blocked VALUES(?,?)", (target, time.time()))
            context.application.user_data[target].clear()
            if context.user_data.get("target") == target:
                context.user_data.clear()
            result = f"🚫 کاربر {target} مسدود شد."
        else:
            db.execute("DELETE FROM blocked WHERE user_id=?", (target,))
            result = f"✅ کاربر {target} از مسدودی درومد."
        db.commit()
        rows = [[block_button(target) if b.callback_data == f"{action}:{target}" else b
                 for b in row] for row in message.reply_markup.inline_keyboard]
        await query.edit_message_reply_markup(Markup(rows))
        await message.reply_text(result)
    elif action in ("chat", "cfg", "testcfg"):
        silent = action != "chat"            # ارسال کانفیگ
        context.user_data.clear()
        context.user_data.update(state="chat", target=int(value), silent=silent,
                                 test=action == "testcfg")
        await message.reply_text(
            "کانفیگ رو بفرست. فقط خودش برای مشتری می‌ره." if silent
            else "گفتگو باز شد. هر چی بفرستی می‌ره برای مشتری.",
            reply_markup=Markup([[Btn("🔚 پایان گفتگو", callback_data=f"end:{value}")]]))
    elif action == "end":
        silent = context.user_data.get("silent")
        context.user_data.clear()
        if silent:
            await message.reply_text("ارسال کانفیگ بسته شد.")
            return
        customer = context.application.user_data[int(value)]
        if customer.get("state") == "support":
            customer.clear()
        await context.bot.send_message(int(value), "گفتگو با پشتیبانی تموم شد 🙏")
        await message.reply_text("گفتگو بسته شد.")


# ══════════════════════ پیام‌ها ══════════════════════
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message, user = update.message, update.effective_user
    text = (message.text or "").strip()
    is_admin = user.id == ADMIN_ID
    await register(update, context)

    # مدیر روی پیام مشتری Reply زده
    if is_admin and message.reply_to_message:
        original = message.reply_to_message.text or message.reply_to_message.caption or ""
        found = re.match(r"ID: (\d+)", original)
        if found:
            target = int(found.group(1))
            await context.bot.send_message(target, "📨 پیام پشتیبانی:")
            await message.copy(target)
            await message.reply_text("ارسال شد ✅")
            return

    if text in MENU_BUTTONS:
        context.user_data.clear()
        if text == NET:
            await show_net_periods(message)
        elif text == VPN:
            await show_volumes(message)
        elif text == BUY:
            await show_plans(message)
        elif text == STARS:
            await show_stars(message)
        elif text == GIFT:
            await show_gifts(message)
        elif text == ORDERS:
            await show_my_orders(message, user.id)
        elif text == SUPPORT:
            context.user_data["state"] = "support"
            await message.reply_text("بگو ببینم چی شده؟ پیامت رو بنویس 👇", reply_markup=CANCEL)
        elif text == PARTNER:
            await message.reply_text("🤝 برای ساخت ربات تلگرامی اختصاصی یا همکاری، با سازنده FinoBot در ارتباط باش:\\n@IliaAzad\\nhttps://t.me/IliaAzad")
        elif text == ADMIN and is_admin:
            await show_admin_panel(message)
        return

    state = context.user_data.get("state")

    if is_admin and state == "reason" and text:
        order_id = context.user_data["order_id"]
        context.user_data.clear()
        await message.reply_text(await reject_order(context, order_id, text))

    elif is_admin and state == "chat":
        target, silent = context.user_data["target"], context.user_data.get("silent")
        if not silent:
            await context.bot.send_message(target, "📨 پیام پشتیبانی:")
        elif context.user_data.pop("test", False):
            await context.bot.send_message(
                target, "اینم اکانت تستت 🎉\n۱ گیگ داری؛ کانفیگ پایین رو کپی کن و امتحانش کن 👇")
        await message.copy(target)
        customer = context.application.user_data[target]
        if not silent and not customer.get("state"):
            customer["state"] = "support"
        await message.reply_text("ارسال شد ✅")

    elif state == "support":
        header = f"ID: {user.id}\n📩 پیام پشتیبانی از: {user.full_name}"
        if text:
            header += f"\n\n{text}"
        if ADMIN_ID:
            await context.bot.send_message(ADMIN_ID, header, reply_markup=chat_buttons(user.id))
            if not message.text:
                await message.copy(ADMIN_ID)
        await message.reply_text("رسید دستمون، زود جواب می‌دیم 🙌", reply_markup=CANCEL)

    elif state == "cfg_name":
        if not re.fullmatch(r"[A-Za-z0-9_-]{3,20}", text):
            await message.reply_text("اسم باید انگلیسی و بین ۳ تا ۲۰ حرف باشه، بدون فاصله 🙂",
                                     reply_markup=CANCEL)
            return
        pending = context.user_data["pending"]
        context.user_data.clear()
        context.user_data["cfg_name"] = text
        if pending.get("test"):
            await request_vpn_test(context, message, user)
        else:
            await ask_payment(message, context, user, **pending)

    elif state in ("stars", "gb"):
        try:
            number = int(text.replace(",", ""))
        except ValueError:
            await message.reply_text("فقط عدد بنویس 🙂", reply_markup=CANCEL)
            return
        if state == "gb":
            if not VPN_MIN <= number <= VPN_MAX:
                await message.reply_text(f"از {VPN_MIN} تا {VPN_MAX} گیگ می‌تونی بگیری.",
                                         reply_markup=CANCEL)
                return
            context.user_data.pop("state")
            await show_durations(message, number)
        elif number < MIN_STARS:
            await message.reply_text(f"کمتر از {MIN_STARS} تا نمی‌شه 🙏", reply_markup=CANCEL)
        elif number > MAX_STARS:
            await message.reply_text("برای این تعداد یه پیام به پشتیبانی بده.",
                                     reply_markup=CANCEL)
        else:
            await ask_payment(message, context, user, number * STAR_PRICE, stars=number)

    elif state == "receipt":
        if message.photo:
            photo = message.photo[-1]
            if photo.file_size and photo.file_size > MAX_RECEIPT_BYTES:
                await message.reply_text("حجم رسید باید کمتر از ۱۰ مگابایت باشه.", reply_markup=CANCEL)
                return
            context.user_data.update(file_id=photo.file_id, file_type="photo")
        elif message.document:
            document = message.document
            allowed_mime_types = {"application/pdf", "image/jpeg", "image/png", "image/webp"}
            if document.file_size and document.file_size > MAX_RECEIPT_BYTES:
                await message.reply_text("حجم رسید باید کمتر از ۱۰ مگابایت باشه.", reply_markup=CANCEL)
                return
            if (document.mime_type or "").lower() not in allowed_mime_types:
                await message.reply_text("فقط تصویر یا فایل PDF برای رسید قابل قبوله.", reply_markup=CANCEL)
                return
            context.user_data.update(file_id=document.file_id, file_type="document")
        else:
            await message.reply_text("عکس یا فایل PDF رسید رو بفرست 📸", reply_markup=CANCEL)
            return
        if context.user_data["gb"]:          # برای VPN آیدی لازم نیست
            account = f"@{user.username}" if user.username else str(user.id)
            await place_order(message, context, user, account)
            return
        context.user_data["state"] = "account"
        await message.reply_text("گرفتمش 👌\nبرای کدوم آیدی انجامش بدیم؟ (مثلاً @username)",
                                 reply_markup=CANCEL)

    elif state == "account":
        account = text.lstrip("@").lower()
        if not re.fullmatch(r"[a-z0-9_]{4,32}", account):
            await message.reply_text("این آیدی درست به نظر نمیاد. انگلیسی بفرستش، مثل @username",
                                     reply_markup=CANCEL)
            return
        await place_order(message, context, user, "@" + account)

    else:
        await message.reply_text("متوجه نشدم 🙂 از دکمه‌های پایین انتخاب کن.",
                                 reply_markup=menu(user.id))


async def on_error(update, context: ContextTypes.DEFAULT_TYPE):
    error = context.error
    if error:
        logger.error(
            "Unhandled Telegram update error",
            exc_info=(type(error), error, error.__traceback__))
    else:
        logger.error("Unhandled Telegram update error without exception details")


def validate_settings():
    """Fail fast when production settings are missing or malformed."""
    problems = []
    if not TOKEN:
        problems.append("BOT_TOKEN is missing")
    if ADMIN_ID <= 0:
        problems.append("ADMIN_ID must be a positive numeric Telegram user ID")
    if not re.fullmatch(r"\d{16}", CARD_NUMBER):
        problems.append("CARD_NUMBER must contain exactly 16 digits")
    if not CARD_OWNER:
        problems.append("CARD_OWNER is missing")
    if not CHANNEL:
        problems.append("CHANNEL is missing")
    if not CHANNEL_URL.startswith(("https://t.me/", "http://t.me/")):
        problems.append("CHANNEL_URL must be a Telegram channel URL")
    if problems:
        raise SystemExit("FinoBot configuration error:\n- " + "\n- ".join(problems)
                         + "\nCheck the .env file next to bot.py or in the repository root.")


# ══════════════════════ اجرا ══════════════════════
def main():
    validate_settings()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(TypeHandler(Update, force_join), group=-1)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("id", my_id))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.UpdateType.MESSAGE & ~filters.COMMAND, handle_message))
    app.add_error_handler(on_error)
    logger.info("FinoBot is starting")
    logger.info("Admin ID: %s", ADMIN_ID)
    app.run_polling()


if __name__ == "__main__":
    main()
