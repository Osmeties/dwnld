# Mirror Bot V1

Telegram private media mirror starter (Python + yt-dlp).

## Railway variables
- `BOT_TOKEN`: token from BotFather
- `OWNER_ID`: your numeric Telegram user ID (allowlist)
- `MAX_MB`: upload safety cap, default 49 MB

## Deploy
1. Upload these files to a GitHub repository.
2. Railway: New Project -> Deploy from GitHub repo.
3. Set Variables (`BOT_TOKEN`, `OWNER_ID`; optional `MAX_MB`).
4. Deploy and check logs.

## Use
Send `/start`, choose Mirror or Ytdlp, then send a supported public URL. `/cancel` cancels.\n
## Limitations
This starter uses standard Telegram Bot API uploads with a conservative 49 MB cap. The API ID/API HASH you created are not used yet. For large uploads, architecture needs a Local Bot API Server integration (documented upload limit up to 2000 MB); do not assume MTProto account uploads automatically guarantee 2 GB.
Temporary media is deleted after processing, even if an error occurs.
