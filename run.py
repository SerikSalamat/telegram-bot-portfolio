"""Run any demo locally or as a private Telegram chat."""
import argparse
import json
import os
import sqlite3
import time
from contextlib import closing
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import dublio
import frame
import orbit
import qarvi
import spark
from common import HOME, Screen, local_day

BOTS = {bot.NAME.lower(): bot for bot in (orbit, frame, spark, qarvi, dublio)}


def route(bot, db, uid, action, admin_id=None):
    if action == "/admin":
        if str(uid) != admin_id:
            return Screen("Раздел доступен администратору.", (HOME,))
        return bot.admin(db, local_day())
    return bot.handle(db, uid, action, local_day())


def console(bot, db):
    action = "home"
    while True:
        view = route(bot, db, 1, action, "1")
        print("\n" + view.text)
        for index, (label, _) in enumerate(view.buttons, 1):
            print(f"  {index}. {label}")
        try:
            choice = input("Номер кнопки  ·  /admin  ·  /start  ·  q > ").strip()
        except EOFError:
            return
        if choice == "q":
            return
        if choice.isdecimal() and len(choice) < 4 and 1 <= int(choice) <= len(view.buttons):
            action = view.buttons[int(choice)-1][1]
        elif choice == "/admin":
            action = choice
        else:
            action = "home"


def telegram_api(token, method, **body):
    req = Request(f"https://api.telegram.org/bot{token}/{method}",
                  data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=40) as reply:
        response = json.load(reply)
    if not response["ok"]:
        raise RuntimeError("Telegram rejected this request")
    return response["result"]


def dispatch(bot, db, event, call, admin_id):
    query = event.get("callback_query")
    message = (query or event).get("message", {})
    chat = message.get("chat", {})
    if chat.get("type") != "private":
        return
    uid = chat["id"]
    if query:
        if query.get("from", {}).get("id") != uid:
            return
        action = query.get("data", "")
        try:
            call("answerCallbackQuery", callback_query_id=query["id"])
        except (OSError, RuntimeError):
            pass  # an old callback can expire before the polling cycle ends
    else:
        action = "/admin" if message.get("text", "").strip() == "/admin" else "home"
    view = route(bot, db, uid, action, admin_id)
    call("sendMessage", chat_id=uid, text=view.text, reply_markup=view.markup())


def poll(bot, db, token):
    def call(method, **body):
        return telegram_api(token, method, **body)

    offset = 0
    print(f"{bot.NAME} · Telegram · ДЕМО")
    while True:
        try:
            events = call("getUpdates", offset=offset, timeout=25,
                          allowed_updates=["message", "callback_query"])
            for event in events:
                offset = event["update_id"] + 1
                dispatch(bot, db, event, call, os.getenv("ADMIN_ID"))
        except HTTPError as exc:
            if exc.code in (401, 404, 409):
                raise SystemExit("Проверьте токен, webhook и другие процессы бота.") from None
            print("Telegram временно недоступен. HTTP", exc.code)
            time.sleep(5)
        except (OSError, ValueError, RuntimeError):
            print("Ошибка связи с Telegram. Повтор через 5 секунд.")
            time.sleep(5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bot", choices=BOTS)
    parser.add_argument("--telegram", action="store_true", help="Use a separate BOT_TOKEN per process")
    args = parser.parse_args()
    bot = BOTS[args.bot]
    token = os.getenv("BOT_TOKEN")
    if args.telegram and not token:
        parser.error("Для Telegram задайте BOT_TOKEN в окружении.")
    mode = "telegram" if args.telegram else "local"
    with closing(sqlite3.connect(f"{args.bot}-{mode}.sqlite3")) as db:
        bot.setup(db)
        if args.telegram:
            poll(bot, db, token)
        else:
            console(bot, db)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nБот остановлен.")
