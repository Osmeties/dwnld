#!/usr/bin/env python3
"""
terabox_daily.py - baca link Terabox dari links.txt, lewati yang sudah pernah
diproses (cek ID share di SQLite), download, lalu kirim ke Telegram.

Setup:
  pip install terabox-downloader requests
  isi file .env (lihat .env.example), isi links.txt (satu link per baris)
  python terabox_daily.py
"""
import os
import re
import sqlite3
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
from TeraboxDL import TeraboxDL

BASE = Path(__file__).resolve().parent
LINKS_FILE = BASE / "links.txt"
DB_FILE = BASE / "processed.db"
DOWNLOAD_DIR = BASE / "downloads"
TG_MAX_BYTES = 50 * 1024 * 1024  # batas upload Bot API standar (~50 MB)
VIDEO_EXT = {".mp4", ".mov", ".m4v"}


def load_env():
    env_file = BASE / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def share_id(url):
    """Ambil ID share supaya link yang sama dari domain berbeda terdeteksi ganda.
    Contoh: terabox.com/s/1AbC..., 1024terabox.com/s/1AbC..., ...?surl=AbC..."""
    p = urlparse(url.strip())
    m = re.search(r"/s/([\w-]+)", p.path)
    if m:
        sid = m.group(1)
        return sid[1:] if sid.startswith("1") else sid  # samakan dengan format surl
    surl = parse_qs(p.query).get("surl")
    return surl[0] if surl else None


def db_connect():
    db = sqlite3.connect(DB_FILE)
    db.execute(
        "CREATE TABLE IF NOT EXISTS items ("
        "share_id TEXT PRIMARY KEY, url TEXT, status TEXT, note TEXT, ts INTEGER)"
    )
    return db


def get_status(db, sid):
    row = db.execute("SELECT status FROM items WHERE share_id=?", (sid,)).fetchone()
    return row[0] if row else None


def set_status(db, sid, url, status, note=""):
    db.execute(
        "INSERT OR REPLACE INTO items VALUES (?,?,?,?,?)",
        (sid, url, status, note, int(time.time())),
    )
    db.commit()


def send_to_telegram(path, caption):
    token, chat_id = os.environ["BOT_TOKEN"], os.environ["CHAT_ID"]
    is_video = path.suffix.lower() in VIDEO_EXT
    method, field = ("sendVideo", "video") if is_video else ("sendDocument", "document")
    data = {"chat_id": chat_id, "caption": caption[:1000]}
    if is_video:
        data["supports_streaming"] = "true"
    with open(path, "rb") as f:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/{method}",
            data=data,
            files={field: f},
            timeout=600,
        )
    r.raise_for_status()


def process(db, tb, url):
    sid = share_id(url)
    if not sid:
        print(f"[skip] bukan link share Terabox yang dikenali: {url}")
        return
    status = get_status(db, sid)
    if status in ("done", "too_big"):
        print(f"[dup ] sudah diproses ({status}): {sid}")
        return

    info = tb.get_file_info(url)
    if "error" in info:
        set_status(db, sid, url, "failed", info["error"])
        print(f"[fail] info: {info['error']}")
        return

    size = int(info.get("sizebytes") or 0)
    if size > TG_MAX_BYTES:
        set_status(db, sid, url, "too_big", f"{size} bytes")
        print(f"[big ] {info['file_name']} lebih dari 50 MB, dilewati")
        return

    print(f"[down] {info['file_name']}")
    DOWNLOAD_DIR.mkdir(exist_ok=True)
    result = tb.download(info, save_path=str(DOWNLOAD_DIR))
    if "error" in result:
        set_status(db, sid, url, "failed", result["error"])
        print(f"[fail] download: {result['error']}")
        return

    path = Path(result["file_path"])
    try:
        send_to_telegram(path, info["file_name"])
    except Exception as e:  # upload gagal -> boleh dicoba lagi besok
        set_status(db, sid, url, "failed", f"telegram: {e}")
        print(f"[fail] telegram: {e}")
        return

    set_status(db, sid, url, "done")
    path.unlink(missing_ok=True)  # hemat disk
    print(f"[ ok ] terkirim: {info['file_name']}")


def main():
    load_env()
    for key in ("TERABOX_COOKIE", "BOT_TOKEN", "CHAT_ID"):
        if not os.environ.get(key):
            sys.exit(f"Isi {key} di file .env dulu")
    if not LINKS_FILE.exists():
        sys.exit("links.txt belum ada")

    urls = [l.strip() for l in LINKS_FILE.read_text().splitlines() if l.strip()]
    db = db_connect()
    tb = TeraboxDL(os.environ["TERABOX_COOKIE"])

    seen = set()  # duplikat di dalam links.txt itu sendiri
    for url in urls:
        sid = share_id(url)
        if sid in seen:
            print(f"[dup ] ganda di links.txt: {sid}")
            continue
        seen.add(sid)
        try:
            process(db, tb, url)
        except Exception as e:
            print(f"[err ] {url}: {e}")
        time.sleep(2)


if __name__ == "__main__":
    main()
