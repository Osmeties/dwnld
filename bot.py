import os
import re
import asyncio
import tempfile
import logging
from pathlib import Path

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import Application, MessageHandler, ContextTypes, filters
import yt_dlp

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mirrorbot")
TOKEN = os.environ.get("BOT_TOKEN", "").strip()
ALLOWED_USER_ID = os.environ.get("ALLOWED_USER_ID", "").strip()
MAX_FILE_MB = int(os.environ.get("MAX_FILE_MB", "48"))
URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)



def allowed(update: Update) -> bool:
    if not ALLOWED_USER_ID:
        return True
    return bool(update.effective_user and str(update.effective_user.id) == ALLOWED_USER_ID)



def download_url(url: str, folder: str) -> tuple[str, dict]:
    opts = {
        "outtmpl": os.path.join(folder, "%(title).120s-%(id)s.%(ext)s"),
        "format": "best[filesize<={0}M]/bestvideo[filesize<={0}M]+bestaudio[filesize<={0}M]/best[height<=720]".format(MAX_FILE_MB),
        "merge_output_format": "mp4",
        "max_filesize": MAX_FILE_MB * 1024 * 1024,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "retries": 2,
        "fragment_retries": 2,
        "socket_timeout": 20,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = ydl.prepare_filename(info)
        if info.get("requested_downloads"):
            path = info["requested_downloads"][0].get("filepath") or path
        if not os.path.exists(path):
            stem, _ = os.path.splitext(path)
            candidates = list(Path(folder).glob(stem + ".*"))
            if candidates:
                path = str(candidates[0])
        return path, info


async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    message = update.effective_message
    if not message or not message.text:
        return
    match = URL_RE.search(message.text.strip())
    if not match:
        await message.reply_text("Kirim link video atau media yang mau di-mirror.")
        return
    url = match.group(0).rstrip(".,!?)]")
    status = await message.reply_text("⏳ Link diterima. Sedang mengambil media...")
    await message.chat.send_action(ChatAction.TYPING)
    try:
        with tempfile.TemporaryDirectory(prefix="mirrorbot-") as tmp:
            path, info = await asyncio.to_thread(download_url, url, tmp)
            if not path or not os.path.isfile(path):
                raise RuntimeError("File hasil download tidak ditemukan")
            size = os.path.getsize(path)
            if size > MAX_FILE_MB * 1024 * 1024:
                raise RuntimeError(f"File terlalu besar (maksimum {MAX_FILE_MB} MB).")
            caption = (info.get("title") or "Media hasil download")[:900]
            await status.edit_text("✅ Download selesai. Mengirim media ke Telegram...")
            with open(path, "rb") as media:
                if Path(path).suffix.lower() in {".mp4", ".m4v", ".mov", ".webm"}:
                    await message.reply_video(video=media, caption=caption, supports_streaming=True, read_timeout=120, write_timeout=120)
                else:
                    await message.reply_document(document=media, caption=caption, read_timeout=120, write_timeout=120)
        await status.delete()
    except Exception as exc:
        logger.exception("Download/send failed")
        err = str(exc)
        if len(err) > 700:
            err = err[:700] + "…"
        await status.edit_text("❌ Gagal memproses link.\n\n" + err + "\n\nCoba link publik lain atau link yang lebih pendek.")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    await update.effective_message.reply_text(
        "👋 Mirror Bot siap!\n\nKirim link media publik (TikTok, Instagram, YouTube Shorts, X, Reddit, dan situs yang didukung yt-dlp).\n\nBatas file: " + str(MAX_FILE_MB) + " MB."
    )

async def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN belum diatur di environment Variables")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(MessageHandler(filters.COMMAND & filters.Regex(r"^/start(?:@\w+)?$"), start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link))
    logger.info("Mirror bot starting")
    await app.initialize()
    await app.start()
    await app.updater.start_polling(drop_pending_updates=True)
    await asyncio.Event().wait()

if __name__ == "__main__":
    asyncio.run(main())
