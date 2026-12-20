#!/usr/bin/env python3
"""HoYoLAB Daily Auto Check-In (Genshin Impact, Honkai: Star Rail & Zenless Zone Zero)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import random
import socket
import sys
import time
import urllib.error
import urllib.request

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

GAMES = [
    {
        "name": "Genshin Impact",
        "url": "https://sg-hk4e-api.hoyolab.com/event/sol/sign?lang=en-us",
        "act_id": "e202102251931481",
        "origin": "https://act.hoyolab.com",
        "referer": "https://act.hoyolab.com/",
        "extra_headers": {},
    },
    {
        "name": "Honkai: Star Rail",
        "url": "https://sg-public-api.hoyolab.com/event/luna/os/sign?lang=en-us",
        "act_id": "e202303301540311",
        "origin": "https://act.hoyolab.com",
        "referer": "https://act.hoyolab.com/",
        "extra_headers": {},
    },
    {
        "name": "Zenless Zone Zero",
        "url": "https://sg-act-nap-api.hoyolab.com/event/luna/zzz/os/sign?lang=en-us",
        "act_id": "e202406031448091",
        "origin": "https://act.hoyolab.com",
        "referer": "https://act.hoyolab.com/",
        "extra_headers": {
            "x-rpc-signgame": "zzz",
        },
    },
]

REQUEST_TIMEOUT = 20
DEFAULT_MAX_RETRIES = 2
RETRY_MIN_SECONDS = 5 * 60   # 5 menit
RETRY_MAX_SECONDS = 10 * 60  # 10 menit


def log(level: str, message: str) -> None:
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"[{timestamp}] [{level}] {message}", flush=True)


def load_dotenv() -> None:
    """Load key=value pairs from .env if present (without overriding existing env vars)."""
    env_path = Path(os.environ.get("ENV_FILE", Path(__file__).resolve().parent / ".env"))
    if not env_path.is_file():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def send_webhook(webhook_url: str, message: str) -> None:
    if not webhook_url:
        return

    payload = json.dumps({"content": message, "text": message}).encode("utf-8")
    req = urllib.request.Request(
        webhook_url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "HoyoAutoCheckin/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            log("INFO", f"Webhook terkirim (HTTP {resp.status}).")
    except Exception as exc:
        log("ERROR", f"Gagal mengirim notifikasi webhook: {exc}")


def send_telegram(bot_token: str, chat_id: str, message: str) -> None:
    if not bot_token or not chat_id:
        return

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": message}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "HoyoAutoCheckin/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            log("INFO", f"Notifikasi Telegram terkirim (HTTP {resp.status}).")
    except Exception as exc:
        log("ERROR", f"Gagal mengirim notifikasi Telegram: {exc}")


def send_notifications(
    webhook_url: str,
    telegram_bot_token: str,
    telegram_chat_id: str,
    message: str,
) -> None:
    send_webhook(webhook_url, message)
    send_telegram(telegram_bot_token, telegram_chat_id, message)


def checkin_game(game: dict, cookie: str) -> tuple[bool, bool, str]:
    """Perform daily check-in for a single game.

    Returns:
        (success, cookie_expired, detail_message)
    """
    headers = {
        "Cookie": cookie,
        "Content-Type": "application/json; charset=utf-8",
        "Accept": "application/json, text/plain, */*",
        "User-Agent": USER_AGENT,
        "Origin": game["origin"],
        "Referer": game["referer"],
        **game["extra_headers"],
    }
    body = json.dumps({"act_id": game["act_id"]}).encode("utf-8")
    req = urllib.request.Request(
        game["url"],
        data=body,
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            raw = resp.read().decode("utf-8")
            data = json.loads(raw)
    except urllib.error.HTTPError as exc:
        return False, False, f"HTTP error {exc.code}: {exc.reason}"
    except urllib.error.URLError as exc:
        return False, False, f"Network error: {exc.reason}"
    except (TimeoutError, socket.timeout, json.JSONDecodeError) as exc:
        return False, False, f"Response error: {exc}"

    retcode = data.get("retcode")
    message = data.get("message", "Unknown response")

    if retcode == 0:
        gt_result = (data.get("data") or {}).get("gt_result") or {}
        if gt_result.get("is_risk"):
            return False, False, "Terdeteksi verifikasi captcha/risk control oleh HoYoLAB."
        return True, False, "Check-in berhasil."

    if retcode == -5003:
        return True, False, "Sudah check-in hari ini."

    if retcode == -100:
        return False, True, f"Cookie expired atau tidak valid (retcode={retcode}: {message})."

    return False, False, f"Gagal check-in (retcode={retcode}: {message})."


def main() -> int:
    load_dotenv()

    cookie = os.environ.get("HOYOLAB_COOKIE", "").strip()
    webhook_url = os.environ.get("WEBHOOK_URL", "").strip()
    telegram_bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    telegram_chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    notify_on_success = os.environ.get("NOTIFY_ON_SUCCESS", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )
    try:
        max_retries = max(0, int(os.environ.get("MAX_RETRIES", str(DEFAULT_MAX_RETRIES))))
    except ValueError:
        max_retries = DEFAULT_MAX_RETRIES

    if not cookie:
        msg = "Environment variable HOYOLAB_COOKIE belum diatur atau kosong."
        log("ERROR", msg)
        send_notifications(
            webhook_url,
            telegram_bot_token,
            telegram_chat_id,
            f"[HoYoLAB Check-In] ERROR: {msg}",
        )
        return 1

    delay = random.randint(5, 45)
    log("INFO", f"Menunggu jeda acak {delay} detik sebelum mulai...")
    time.sleep(delay)

    pending_games = list(GAMES)
    cookie_expired = False
    last_errors: dict[str, str] = {}
    success_details: dict[str, str] = {}

    for attempt in range(1, max_retries + 2):
        if attempt > 1:
            retry_delay = random.randint(RETRY_MIN_SECONDS, RETRY_MAX_SECONDS)
            minutes, seconds = divmod(retry_delay, 60)
            log(
                "WARN",
                f"Retry ke-{attempt - 1}/{max_retries} dalam {minutes} menit {seconds} detik "
                f"untuk: {', '.join(g['name'] for g in pending_games)}",
            )
            time.sleep(retry_delay)

        next_pending: list[dict] = []
        last_errors = {}

        for index, game in enumerate(pending_games):
            if index > 0:
                time.sleep(random.uniform(1.5, 3.5))

            name = game["name"]
            log("INFO", f"Memproses check-in untuk {name} (percobaan {attempt})...")
            ok, expired, detail = checkin_game(game, cookie)

            if ok:
                log("INFO", f"{name}: {detail}")
                success_details[name] = detail
            else:
                log("ERROR", f"{name}: {detail}")
                last_errors[name] = detail
                if expired:
                    cookie_expired = True
                else:
                    next_pending.append(game)

        if cookie_expired or not next_pending:
            pending_games = next_pending
            break

        pending_games = next_pending

    if cookie_expired or last_errors:
        alerts = [f"- {name}: {detail}" for name, detail in last_errors.items()]
        header = (
            "[HoYoLAB Check-In] Cookie expired/invalid! Segera perbarui HOYOLAB_COOKIE."
            if cookie_expired
            else "[HoYoLAB Check-In] Gagal check-in setelah beberapa kali percobaan."
        )
        send_notifications(
            webhook_url,
            telegram_bot_token,
            telegram_chat_id,
            "\n".join([header, *alerts]),
        )
        log("ERROR", "Selesai dengan error.")
        return 1

    log(
        "INFO",
        "Semua proses check-in (Genshin Impact, Honkai: Star Rail & Zenless Zone Zero) selesai tanpa error.",
    )
    if notify_on_success:
        summary = [f"- {name}: {detail}" for name, detail in success_details.items()]
        send_notifications(
            webhook_url,
            telegram_bot_token,
            telegram_chat_id,
            "\n".join(["[HoYoLAB Check-In] Selesai!", *summary]),
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
