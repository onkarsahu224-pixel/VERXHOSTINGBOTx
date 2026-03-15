# 🚀 BLAC HOSTING BOT

A Telegram file hosting & code execution bot — host it FREE on Render.com.

---

## ✨ Features

| Feature | Description |
|---|---|
| 📁 File Hosting | Upload up to 5 files per user |
| ▶️ Code Execution | Run `.py`, `.sh`, `.js` files live |
| 📋 Live Logs | View real-time output of running scripts |
| 🔴 Stop / 🔄 Restart | Full process control |
| 🗑️ Delete | Remove files and kill processes |
| 📊 Stats | CPU, RAM, Disk usage |
| ⚡ Speed Test | Internet speed of the server |
| 🤖 Clone | Instructions to deploy your own copy |
| 📢 Broadcast | Owner-only mass message to all users |
| 👥 Users List | Owner-only user management |

---

## 🛠️ Setup (5 minutes)

### Step 1 — Create your Telegram Bot
1. Open Telegram → search **@BotFather**
2. Send `/newbot` and follow the steps
3. Copy the **BOT_TOKEN** it gives you

### Step 2 — Get your Telegram User ID
1. Search **@userinfobot** on Telegram
2. Send `/start` — it shows your **ID** (e.g. `7879101503`)

### Step 3 — Deploy on Render (FREE)
1. Go to [render.com](https://render.com) and sign up (free)
2. Click **New → Web Service**
3. Choose **"Deploy from existing code"** or connect your GitHub repo
   - If using GitHub: fork/upload these files to a repo, then connect it
   - If uploading directly: use Render's manual deploy
4. Set **Build Command**: `pip install -r requirements.txt`
5. Set **Start Command**: `python main.py`

### Step 4 — Set Environment Variables in Render
Go to your service → **Environment** tab and add:

| Key | Value |
|---|---|
| `BOT_TOKEN` | Your token from BotFather |
| `OWNER_ID` | Your Telegram user ID (numbers only) |
| `BOT_NAME` | `🏮 BLAC HOSTING` (or anything you want) |
| `MAX_FILES` | `5` (files per user) |
| `CONTACT_INFO` | `@YourUsername` |
| `CHANNEL_LINK` | Your channel link (optional) |

### Step 5 — Start the Bot
Click **Deploy** on Render. Once it shows **Live**, open your bot on Telegram and send `/start`.

---

## 📱 Bot Commands

| Command | Description |
|---|---|
| `/start` | Show main menu |
| `/broadcast <msg>` | 📢 Owner only — send message to all users |
| `/users` | 👥 Owner only — list all users |

---

## ⚠️ Important Notes

- **Render Free Tier** resets the filesystem on each restart. Re-upload scripts after redeploy.
- The bot uses **polling** mode — perfect for Render free tier.
- Flask runs on the same process to keep Render's web service alive.
- Processes are stored in memory — they stop if the server restarts.

---

## 📁 File Structure

```
hosting-bot/
├── main.py           ← The bot (all-in-one)
├── requirements.txt  ← Python dependencies
├── render.yaml       ← Render deploy config
└── README.md         ← This file
```

---

## 🔧 Customization

Edit these lines in `main.py` to customize:
- `MAX_FILES` — change max files per user (default: 5)
- `BOT_NAME` — change the bot display name
- Add more file types in `_run()` function

---

## 💡 Tips

- Use `/broadcast` to notify users of bot updates
- Check `📊 Stats` to monitor server resource usage
- The `⚡ Speed` feature requires `speedtest-cli` (already in requirements.txt)
