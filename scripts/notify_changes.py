#!/usr/bin/env python3
"""Notify OneSignal subscribers when the schedule or the announcement block changes."""

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"

NOTICE = ("notice", r'<div class="notice"[^>]*>', r'<div class="notify-card"|<section class="schedule-board"')
SCHEDULE = ("schedule", r'<section class="schedule-board"[^>]*>', r'</section>')


def extract_block(text, start_pattern, end_pattern):
    start = re.search(start_pattern, text)
    if not start:
        return None
    end = re.search(end_pattern, text[start.end():])
    if not end:
        return None
    # Compare the contents, not the opening tag: adding an id or ARIA attribute
    # must not look like a change to pupils.
    block = text[start.end():start.end() + end.start()]
    return re.sub(r"\s+", " ", block).strip()


def read_previous_index():
    override = os.environ.get("PREVIOUS_INDEX_FILE")
    if override:
        return Path(override).read_text(encoding="utf-8")
    try:
        return subprocess.check_output(
            ["git", "show", "HEAD^:index.html"], cwd=ROOT, stderr=subprocess.DEVNULL
        ).decode("utf-8")
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def notification(kind, site_url):
    base = site_url.rstrip("/") + "/"
    if kind == "schedule":
        return {
            "title": "🗓 Расписание обновлено",
            "title_en": "🗓 Schedule updated",
            "message": "Есть изменения в расписании занятий. Откройте приложение, чтобы посмотреть новую версию.",
            "message_en": "The class schedule has changed. Open the app to see the latest version.",
            "click": base + "?notify=schedule#schedule"
        }
    return {
        "title": "📢 Новое объявление",
        "title_en": "📢 New announcement",
        "message": "Обновлена информация в верхнем блоке объявлений. Откройте приложение, чтобы прочитать.",
        "message_en": "The announcement at the top of the site has been updated. Open the app to read it.",
        "click": base + "?notify=notice#notice"
    }


def publish(app_id, api_key, payload):
    url = os.environ.get("ONESIGNAL_API_URL", "https://api.onesignal.com/notifications")
    body = {
        "app_id": app_id,
        "target_channel": "push",
        # This app's default segments do not include the legacy
        # "Subscribed Users" segment. With target_channel=push, Total Users
        # targets every user that has a push subscription.
        "included_segments": ["Total Users"],
        "headings": {"en": payload["title_en"], "ru": payload["title"]},
        "contents": {"en": payload["message_en"], "ru": payload["message"]},
        "url": payload["click"],
        "chrome_web_icon": "https://31-1ld.github.io/icon-192.png"
    }
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Authorization": "Key " + api_key,
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "gruppa-31-1ld-site-notifier/1.0"
        }
    )
    last_error = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                result = response.read().decode("utf-8", "replace").strip()
                print(f"Sent {payload['title']}: HTTP {response.status} {result[:300]}")
                return
        except Exception as error:
            last_error = error
            if attempt < 2:
                time.sleep(3 * (attempt + 1))
    raise last_error


def send_manual_notification():
    title = (os.environ.get("MANUAL_TITLE") or "").strip()
    message = (os.environ.get("MANUAL_MESSAGE") or "").strip()
    if not title and not message:
        return False
    if not title or not message:
        raise SystemExit("Both MANUAL_TITLE and MANUAL_MESSAGE are required for a manual notification")

    site_url = os.environ.get("SITE_URL", "https://31-1ld.github.io/")
    click = (os.environ.get("MANUAL_URL") or "").strip() or site_url
    if not click.lower().startswith(("https://", "http://")):
        raise SystemExit("MANUAL_URL must start with http:// or https://")

    app_id = os.environ.get("ONESIGNAL_APP_ID")
    api_key = os.environ.get("ONESIGNAL_API_KEY")
    if not app_id or not api_key:
        raise SystemExit("ONESIGNAL_APP_ID or ONESIGNAL_API_KEY is not configured")

    publish(app_id, api_key, {
        "title": title,
        "title_en": title,
        "message": message,
        "message_en": message,
        "click": click
    })
    return True


def main():
    if send_manual_notification():
        return

    current = INDEX.read_text(encoding="utf-8")
    previous = read_previous_index()
    if previous is None:
        print("No previous index.html revision available; nothing to compare.")
        return

    changed = []
    for kind, start_pattern, end_pattern in (NOTICE, SCHEDULE):
        old_block = extract_block(previous, start_pattern, end_pattern)
        new_block = extract_block(current, start_pattern, end_pattern)
        if old_block != new_block and (old_block is not None or new_block is not None):
            changed.append(kind)

    print("Changed notification areas:", changed or "none")
    if "--dry-run" in sys.argv:
        return

    if not changed:
        return

    app_id = os.environ.get("ONESIGNAL_APP_ID")
    api_key = os.environ.get("ONESIGNAL_API_KEY")
    site_url = os.environ.get("SITE_URL", "https://31-1ld.github.io/")
    if not app_id or not api_key:
        raise SystemExit("ONESIGNAL_APP_ID or ONESIGNAL_API_KEY is not configured")

    for kind in changed:
        publish(app_id, api_key, notification(kind, site_url))


if __name__ == "__main__":
    main()
