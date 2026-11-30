TELEGRAM MULTI-PLATFORM MIRROR BOT (STARTER)


Files
- bot.py: Telegram link-receiver, downloads media using yt-dlp, sends to Telegram
- requirements.txt: Python dependencies
- railway.json: Railway start/build config
- Procfile: worker command


Railway setup
1. Upload these files to a new GitHub repository (root folder, not inside another folder).
2. Deploy repository to Railway.
3. Add Railway Variables:
   BOT_TOKEN = your Telegram bot token
   ALLOWED_USER_ID = your Telegram numeric user ID (recommended)
   MAX_FILE_MB = 48 (optional)
4. Deploy/redeploy.
5. Open bot in Telegram and send /start, then a public supported URL.


Security
- Do not share BOT_TOKEN.
- Set ALLOWED_USER_ID to your own Telegram user ID to restrict bot usage.

Notes
- Only public or otherwise authorized content. Some websites may block automated downloads.
- This starter is limited to files around 48 MB for compatibility with Telegram Bot API uploads.
- If video and audio streams require merging, FFmpeg may be needed; Railway image setup can be extended.
