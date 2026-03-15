"""
🚀 BLAC HOSTING BOT - Free Telegram File Hosting Bot
Host on Render.com for FREE
"""

import os
import sys
import subprocess
import threading
import logging
from pathlib import Path
from datetime import datetime

import psutil
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, filters, ContextTypes
)

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ─── Config (set these in Render Environment Variables) ───────────────────────
BOT_TOKEN  = os.environ.get("BOT_TOKEN", "")
OWNER_ID   = int(os.environ.get("OWNER_ID", "0"))
PORT       = int(os.environ.get("PORT", "8080"))
MAX_FILES  = int(os.environ.get("MAX_FILES", "5"))
BOT_NAME   = os.environ.get("BOT_NAME", "🏮 BLAC HOSTING")

FILES_DIR = Path("/tmp/bot_files")
FILES_DIR.mkdir(parents=True, exist_ok=True)

# ─── State ────────────────────────────────────────────────────────────────────
user_data: dict  = {}   # { user_id: { files: [], role: str } }
processes: dict  = {}   # { "uid_filename": { process, status, logs, started } }

# ─── Flask keep-alive server ──────────────────────────────────────────────────
flask_app = Flask(__name__)

@flask_app.route("/")
def home():
    return f"<h2>{BOT_NAME} is running! 🚀</h2>", 200

@flask_app.route("/health")
def health():
    return {"status": "ok", "bot": BOT_NAME, "time": datetime.now().isoformat()}, 200

def run_flask():
    flask_app.run(host="0.0.0.0", port=PORT, use_reloader=False)

# ─── Helpers ──────────────────────────────────────────────────────────────────
def get_user(uid: int) -> dict:
    if uid not in user_data:
        user_data[uid] = {
            "files": [],
            "role": "owner" if uid == OWNER_ID else "user",
        }
    return user_data[uid]

def is_owner(uid: int) -> bool:
    return uid == OWNER_ID or get_user(uid)["role"] == "owner"

def proc_key(uid: int, name: str) -> str:
    return f"{uid}_{name}"

def fmt_size(path: str) -> str:
    try:
        b = os.path.getsize(path)
        if b < 1024:        return f"{b} B"
        elif b < 1048576:   return f"{b/1024:.1f} KB"
        else:               return f"{b/1048576:.1f} MB"
    except:
        return "? KB"

def file_status(uid: int, name: str) -> str:
    key = proc_key(uid, name)
    if key in processes and processes[key]["status"] == "running":
        return "🟢 Running"
    return "🔴 Stopped"

# ─── Keyboards ────────────────────────────────────────────────────────────────
def main_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📣 Channel", callback_data="channel"),
         InlineKeyboardButton("📤 Upload",  callback_data="upload")],
        [InlineKeyboardButton("📁 Files",   callback_data="files"),
         InlineKeyboardButton("⚡ Speed",   callback_data="speed")],
        [InlineKeyboardButton("📊 Stats",   callback_data="stats"),
         InlineKeyboardButton("🤖 Clone",   callback_data="clone")],
        [InlineKeyboardButton("📞 Contact", callback_data="contact")],
    ])

def back_kb(dest="back"):
    return InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data=dest)]])

# ─── /start ───────────────────────────────────────────────────────────────────
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid   = update.effective_user.id
    user  = get_user(uid)
    role  = "🏮 OWNER" if is_owner(uid) else "👤 User"
    count = len(user["files"])
    await update.message.reply_text(
        f"🔑 {BOT_NAME}\n"
        f"👋 {role}\n\n"
        f"📁 {count}/{MAX_FILES} files\n"
        f"👤 Role: {role}\n\n"
        f"🚀 Upload any file to start",
        reply_markup=main_kb(),
    )

# ─── File upload handler ──────────────────────────────────────────────────────
async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid  = update.effective_user.id
    user = get_user(uid)
    doc  = update.message.document

    if not doc:
        await update.message.reply_text("❌ Please send a file.")
        return

    if len(user["files"]) >= MAX_FILES:
        await update.message.reply_text(
            f"❌ File limit reached ({MAX_FILES}/{MAX_FILES})\n"
            "Delete a file first via 📁 Files."
        )
        return

    filename = doc.file_name
    user_dir = FILES_DIR / str(uid)
    user_dir.mkdir(parents=True, exist_ok=True)
    filepath = str(user_dir / filename)

    tg_file = await context.bot.get_file(doc.file_id)
    await tg_file.download_to_drive(filepath)

    # Overwrite if same name, else add
    user["files"] = [f for f in user["files"] if f["name"] != filename]
    user["files"].append({"name": filename, "path": filepath, "uploaded": datetime.now().isoformat()})

    await update.message.reply_text(
        f"✅ Uploaded: {filename}\n"
        f"📁 {len(user['files'])}/{MAX_FILES} files used\n\n"
        f"Go to 📁 Files to run it!",
        reply_markup=main_kb(),
    )

# ─── Callback router ──────────────────────────────────────────────────────────
async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q   = update.callback_query
    uid = q.from_user.id
    d   = q.data
    await q.answer()

    if   d == "back":            await _back(q, uid)
    elif d == "files":           await _files(q, uid)
    elif d == "upload":          await _upload(q)
    elif d == "speed":           await _speed(q)
    elif d == "stats":           await _stats(q, uid)
    elif d == "clone":           await _clone(q)
    elif d == "channel":         await _channel(q)
    elif d == "contact":         await _contact(q)
    elif d.startswith("file_"):  await _file_ctrl(q, uid, d[5:])
    elif d.startswith("run_"):   await _run(q, uid, d[4:])
    elif d.startswith("stop_"):  await _stop(q, uid, d[5:])
    elif d.startswith("rst_"):   await _restart(q, uid, d[4:])
    elif d.startswith("logs_"):  await _logs(q, uid, d[5:])
    elif d.startswith("del_"):   await _delete(q, uid, d[4:])

# ─── Sections ─────────────────────────────────────────────────────────────────
async def _back(q, uid):
    user  = get_user(uid)
    role  = "🏮 OWNER" if is_owner(uid) else "👤 User"
    count = len(user["files"])
    await q.edit_message_text(
        f"🔑 {BOT_NAME}\n"
        f"👋 {role}\n\n"
        f"📁 {count}/{MAX_FILES} files\n"
        f"👤 Role: {role}\n\n"
        f"🚀 Upload any file to start",
        reply_markup=main_kb(),
    )

async def _upload(q):
    await q.edit_message_text(
        "📤 Upload a File\n\n"
        "Send me any file in this chat:\n"
        "• Python scripts (.py)\n"
        "• Shell scripts  (.sh)\n"
        "• Node.js files  (.js)\n"
        "• Any other file\n\n"
        "⚠️ Note: Render free tier resets files on restart.\n"
        "Re-upload after each deploy if needed.",
        reply_markup=back_kb(),
    )

async def _files(q, uid):
    user  = get_user(uid)
    files = user["files"]
    if not files:
        await q.edit_message_text(
            "📁 Your Files (0)\n\nNo files uploaded yet.\nSend a file to upload it.",
            reply_markup=back_kb(),
        )
        return

    lines = [f"📁 Your Files ({len(files)})\n"]
    kb    = []
    for i, f in enumerate(files, 1):
        key  = proc_key(uid, f["name"])
        dot  = "🟢" if (key in processes and processes[key]["status"] == "running") else "⚪"
        lines.append(f"{i}. {dot} 🚀 {f['name']}")
        kb.append([InlineKeyboardButton(f"🚀 {f['name']}", callback_data=f"file_{f['name']}")])

    kb.append([InlineKeyboardButton("🔙 Back", callback_data="back")])
    await q.edit_message_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(kb))

async def _file_ctrl(q, uid, name):
    user = get_user(uid)
    fi   = next((f for f in user["files"] if f["name"] == name), None)
    if not fi:
        await q.edit_message_text("❌ File not found.", reply_markup=back_kb("files"))
        return

    status = file_status(uid, name)
    size   = fmt_size(fi["path"])
    key    = proc_key(uid, name)
    running = key in processes and processes[key]["status"] == "running"

    ctrl = (
        [InlineKeyboardButton("🔴 Stop",    callback_data=f"stop_{name}"),
         InlineKeyboardButton("🔄 Restart", callback_data=f"rst_{name}")]
        if running else
        [InlineKeyboardButton("▶️ Run",     callback_data=f"run_{name}"),
         InlineKeyboardButton("🔄 Restart", callback_data=f"rst_{name}")]
    )
    kb = [
        ctrl,
        [InlineKeyboardButton("📋 Logs",   callback_data=f"logs_{name}")],
        [InlineKeyboardButton("🗑️ Delete", callback_data=f"del_{name}"),
         InlineKeyboardButton("🔙 Back",   callback_data="files")],
    ]
    await q.edit_message_text(
        f"🔧 File Control\n\n"
        f"📄 Name:   {name}\n"
        f"📁 Type:   executable\n"
        f"📊 Size:   {size}\n"
        f"🔄 Status: {status}\n"
        f"👤 Owner:  {uid}",
        reply_markup=InlineKeyboardMarkup(kb),
    )

async def _run(q, uid, name):
    user = get_user(uid)
    fi   = next((f for f in user["files"] if f["name"] == name), None)
    if not fi:
        await q.answer("❌ File not found", show_alert=True)
        return

    key = proc_key(uid, name)
    # Kill existing
    if key in processes:
        try: processes[key]["process"].terminate()
        except: pass

    path = fi["path"]
    logs: list = []
    try:
        if   name.endswith(".py"): cmd = [sys.executable, path]
        elif name.endswith(".sh"): cmd = ["bash", path]
        elif name.endswith(".js"): cmd = ["node", path]
        else:                       cmd = [path]

        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, bufsize=1
        )
        processes[key] = {
            "process": proc, "status": "running",
            "logs": logs, "started": datetime.now().isoformat()
        }

        def _read():
            for line in proc.stdout:
                logs.append(line.rstrip())
                if len(logs) > 200: logs.pop(0)
            proc.wait()
            if key in processes:
                processes[key]["status"] = "stopped"

        threading.Thread(target=_read, daemon=True).start()
        await q.answer("✅ Started!")
    except Exception as e:
        await q.answer(f"❌ {str(e)[:60]}", show_alert=True)

    await _file_ctrl(q, uid, name)

async def _stop(q, uid, name):
    key = proc_key(uid, name)
    if key in processes and processes[key]["status"] == "running":
        try:
            processes[key]["process"].terminate()
            processes[key]["status"] = "stopped"
            await q.answer("🔴 Stopped!")
        except Exception as e:
            await q.answer(f"❌ {str(e)[:60]}", show_alert=True)
    else:
        await q.answer("⚠️ Not running", show_alert=True)
    await _file_ctrl(q, uid, name)

async def _restart(q, uid, name):
    key = proc_key(uid, name)
    if key in processes:
        try: processes[key]["process"].terminate()
        except: pass
        processes[key]["status"] = "stopped"
    await _run(q, uid, name)

async def _logs(q, uid, name):
    key  = proc_key(uid, name)
    logs = processes.get(key, {}).get("logs", [])
    kb   = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄 Refresh", callback_data=f"logs_{name}"),
         InlineKeyboardButton("🔙 Back",    callback_data=f"file_{name}")]
    ])
    if not logs:
        await q.edit_message_text(f"📋 Logs: {name}\n\nNo output yet.", reply_markup=kb)
        return
    text = f"📋 Logs: {name}\n\n" + "\n".join(logs[-30:])
    if len(text) > 4000: text = "...truncated...\n" + text[-3800:]
    await q.edit_message_text(text, reply_markup=kb)

async def _delete(q, uid, name):
    user = get_user(uid)
    key  = proc_key(uid, name)
    if key in processes:
        try: processes[key]["process"].terminate()
        except: pass
        del processes[key]
    fi = next((f for f in user["files"] if f["name"] == name), None)
    if fi:
        try: os.remove(fi["path"])
        except: pass
        user["files"] = [f for f in user["files"] if f["name"] != name]
    await q.answer("🗑️ Deleted!")
    await _files(q, uid)

async def _speed(q):
    await q.edit_message_text("⚡ Speed Test\n\nRunning… please wait.", reply_markup=back_kb())
    try:
        import speedtest as st_mod
        st = st_mod.Speedtest()
        st.get_best_server()
        dl = st.download() / 1_000_000
        ul = st.upload()   / 1_000_000
        pg = st.results.ping
        text = (
            f"⚡ Speed Test Results\n\n"
            f"📥 Download: {dl:.2f} Mbps\n"
            f"📤 Upload:   {ul:.2f} Mbps\n"
            f"🏓 Ping:     {pg:.0f} ms"
        )
    except ModuleNotFoundError:
        text = "⚡ Speed Test\n\n❌ speedtest-cli not installed.\nAdd it to requirements.txt."
    except Exception as e:
        text = f"⚡ Speed Test\n\n❌ Error: {e}"
    await q.edit_message_text(text, reply_markup=back_kb())

async def _stats(q, uid):
    cpu  = psutil.cpu_percent(interval=0.5)
    ram  = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    user = get_user(uid)
    running = sum(
        1 for k, v in processes.items()
        if k.startswith(f"{uid}_") and v["status"] == "running"
    )
    await q.edit_message_text(
        f"📊 System Stats\n\n"
        f"💻 CPU:    {cpu}%\n"
        f"🧠 RAM:    {ram.percent}%  ({ram.used//1048576} MB / {ram.total//1048576} MB)\n"
        f"💾 Disk:   {disk.percent}% used\n\n"
        f"📁 Files:   {len(user['files'])}/{MAX_FILES}\n"
        f"▶️  Running: {running} process(es)",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🔄 Refresh", callback_data="stats"),
             InlineKeyboardButton("🔙 Back",    callback_data="back")]
        ]),
    )

async def _clone(q):
    await q.edit_message_text(
        "🤖 Clone Bot\n\n"
        "Steps:\n"
        "1️⃣ Create bot with @BotFather\n"
        "2️⃣ Copy your token\n"
        "3️⃣ Deploy on Render with:\n"
        "   • BOT_TOKEN = your token\n"
        "   • OWNER_ID  = your Telegram ID\n\n"
        "Features:\n"
        "• 🔒 Full file hosting\n"
        "• 🚀 Code execution\n"
        "• 👑 You become owner\n"
        "• 📦 All features included",
        reply_markup=back_kb(),
    )

async def _channel(q):
    ch = os.environ.get("CHANNEL_LINK", "")
    text = (
        f"📣 Channel\n\n{ch}" if ch
        else "📣 Channel\n\nNo channel set.\nAdd CHANNEL_LINK in Render env vars."
    )
    await q.edit_message_text(text, reply_markup=back_kb())

async def _contact(q):
    contact = os.environ.get("CONTACT_INFO", "@YourUsername")
    await q.edit_message_text(
        f"📞 Contact\n\nFor support:\n{contact}",
        reply_markup=back_kb(),
    )

# ─── Admin: /broadcast ────────────────────────────────────────────────────────
async def cmd_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_owner(uid):
        await update.message.reply_text("❌ Owner only.")
        return
    msg = " ".join(context.args)
    if not msg:
        await update.message.reply_text("Usage: /broadcast <message>")
        return
    count = 0
    for target_uid in list(user_data.keys()):
        try:
            await context.bot.send_message(target_uid, f"📢 Broadcast:\n\n{msg}")
            count += 1
        except:
            pass
    await update.message.reply_text(f"✅ Sent to {count} user(s).")

# ─── Admin: /users ────────────────────────────────────────────────────────────
async def cmd_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("❌ Owner only.")
        return
    lines = [f"👥 Total users: {len(user_data)}\n"]
    for uid, data in user_data.items():
        lines.append(f"• {uid} | {data['role']} | {len(data['files'])} files")
    await update.message.reply_text("\n".join(lines) or "No users yet.")

# ─── Error handler ────────────────────────────────────────────────────────────
async def error_handler(update, context):
    logger.error("Exception:", exc_info=context.error)

# ─── Main ─────────────────────────────────────────────────────────────────────
def main():
    if not BOT_TOKEN:
        logger.error("❌ BOT_TOKEN is not set. Set it in Render environment variables.")
        sys.exit(1)
    if OWNER_ID == 0:
        logger.warning("⚠️  OWNER_ID not set. Set it in Render environment variables.")

    # Start Flask keep-alive
    threading.Thread(target=run_flask, daemon=True).start()
    logger.info(f"✅ Flask keep-alive started on port {PORT}")

    # Build bot
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start",      cmd_start))
    app.add_handler(CommandHandler("broadcast",  cmd_broadcast))
    app.add_handler(CommandHandler("users",      cmd_users))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_file))
    app.add_error_handler(error_handler)

    logger.info(f"🚀 {BOT_NAME} is polling…")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
