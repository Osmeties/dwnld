import os, re, asyncio, tempfile, shutil
from pathlib import Path
from urllib.parse import urlparse
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

BOT_TOKEN = os.getenv('BOT_TOKEN', '').strip()
OWNER_ID = int(os.getenv('OWNER_ID', '0'))
MAX_MB = int(os.getenv('MAX_MB', '49'))
MAX_BYTES = MAX_MB * 1024 * 1024
MENU = ReplyKeyboardMarkup([
    [KeyboardButton('📥 Mirror'), KeyboardButton('🎬 Ytdlp')],
    [KeyboardButton('🧲 Torrent'), KeyboardButton('📤 Leech')],
    [KeyboardButton('🧰 Lainnya'), KeyboardButton('🤖 Bantuan AI')],
    [KeyboardButton('✖ Tutup')]], resize_keyboard=True)
URL_RE = re.compile(r'https?://\S+', re.I)
def allowed(update):
    return bool(OWNER_ID) and update.effective_user and update.effective_user.id == OWNER_ID
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        await update.message.reply_text('Bot ini privat.'); return
    context.user_data['mode'] = None
    await update.message.reply_text('🤖 MIRROR BOT V1\n\nPilih Mirror atau Ytdlp, lalu kirim link media.', reply_markup=MENU)
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update): return
    context.user_data['mode'] = None
    await update.message.reply_text('Dibatalkan.', reply_markup=MENU)
async def menu_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update): return
    text = (update.message.text or '').strip()
    if text in ('📥 Mirror', '🎬 Ytdlp'):
        context.user_data['mode'] = 'download'
        await update.message.reply_text('Kirim link media. /cancel untuk membatalkan.', reply_markup=MENU); return
    if text == '✖ Tutup':
        context.user_data['mode'] = None
        await update.message.reply_text('Menu ditutup. /start untuk membuka lagi.', reply_markup=MENU); return
    if text in ('🧲 Torrent', '📤 Leech', '🧰 Lainnya', '🤖 Bantuan AI'):
        await update.message.reply_text('Fitur ini belum tersedia di V1.', reply_markup=MENU); return
    match = URL_RE.search(text)
    if not match:
        await update.message.reply_text('Pilih Mirror/Ytdlp lalu kirim URL yang valid.'); return
    url = match.group(0).rstrip('.,)')
    if urlparse(url).scheme not in ('http','https'):
        await update.message.reply_text('URL tidak valid.'); return
    status = await update.message.reply_text('⏬ Memulai download…')
    tempdir = tempfile.mkdtemp(prefix='mirror_')
    try:
        template = os.path.join(tempdir, '%(title).100s-%(id)s.%(ext)s')
        cmd = ['yt-dlp','--no-playlist','--max-filesize',f'{MAX_MB}M','--no-warnings','-f','best[ext=mp4]/best','-o',template,url]
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        _, err = await proc.communicate()
        if proc.returncode != 0:
            await status.edit_text('❌ Download gagal. Link mungkin tidak didukung, privat, atau melewati batas ukuran.\n\n'+err.decode('utf-8','replace')[-700:]); return
        candidates = [p for p in Path(tempdir).iterdir() if p.is_file()]
        if not candidates:
            await status.edit_text('❌ File hasil download tidak ditemukan.'); return
        file = max(candidates, key=lambda p:p.stat().st_size)
        size = file.stat().st_size
        if size > MAX_BYTES:
            await status.edit_text(f'❌ File {size/1024/1024:.1f} MB melewati batas V1 ({MAX_MB} MB).'); return
        await status.edit_text(f'⬆️ Mengirim file ({size/1024/1024:.1f} MB)…')
        with open(file,'rb') as f:
            if file.suffix.lower() in ('.mp4','.m4v','.mov'):
                await update.effective_chat.send_video(video=f, caption='✅ Mirror selesai')
            else:
                await update.effective_chat.send_document(document=f, caption='✅ Mirror selesai')
        await status.delete()
    except Exception as e:
        await status.edit_text('❌ Error: '+str(e)[:700])
    finally:
        shutil.rmtree(tempdir, ignore_errors=True)
def main():
    if not BOT_TOKEN or not OWNER_ID: raise RuntimeError('Set BOT_TOKEN dan OWNER_ID di Railway Variables.')
    app=Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler('start',start)); app.add_handler(CommandHandler('cancel',cancel))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,menu_text))
    app.run_polling()
if __name__ == '__main__': main()
