"""Frame · one-hour bookings with a unique slot per studio and time."""
import secrets
from datetime import date, timedelta

from common import HOME, Screen, expired, money, short_day

NAME = "Frame"
ROOMS = {
    "sky": ("Sky", "Портрет · дневной свет", 8000),
    "ink": ("Ink", "Подкаст · два микрофона", 12000),
    "sand": ("Sand", "Каталог · тёплый фон", 9500),
}
HOURS = ("10", "12", "15", "17")
MINE = ("Мои брони", "mine")


def setup(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS bookings(
            id TEXT PRIMARY KEY, owner INTEGER NOT NULL, room TEXT NOT NULL,
            day TEXT NOT NULL, hour TEXT NOT NULL, UNIQUE(room, day, hour)
        )
    """)


def describe(room, day, hour):
    title, _, cost = ROOMS[room]
    return (f"{title} · {short_day(date.fromisoformat(day))} · {hour}:00–{int(hour)+1}:00"
            f"\n{money(cost)} · Алматы")


def handle(db, uid, data, today):
    parts = data.split(":")
    days = {d.isoformat(): short_day(d) for d in
            (today + timedelta(days=n) for n in range(1, 5))}
    if data == "home":
        return Screen("Frame  ·  Фотостудия\n\nЧто снимаем? Все сеансы длятся час. "
                      "Время Алматы (UTC+5). Демо.",
                      tuple((f"{label} · {money(cost)}", f"room:{room}")
                            for room, (_, label, cost) in ROOMS.items()) + (MINE,))
    if data == "mine":
        rows = db.execute("SELECT id,room,day,hour FROM bookings WHERE owner=? AND day>=? "
                          "ORDER BY day,hour", (uid, today.isoformat())).fetchall()
        cards = [f"#{key} · {describe(room, d, h)}" for key, room, d, h in rows]
        return Screen("\n\n".join(cards) or "У вас пока нет броней.",
                      tuple((f"Отменить #{r[0]}", f"ask:{r[0]}") for r in rows) + (HOME,))
    if len(parts) == 2 and parts[0] in ("ask", "remove"):
        key = parts[1]
        row = db.execute("SELECT room,day,hour FROM bookings WHERE owner=? AND id=?",
                         (uid, key)).fetchone()
        if not row:
            return expired()
        if parts[0] == "ask":
            return Screen(f"Отменить бронь?\n{describe(*row)}",
                          (("Да, отменить", f"remove:{key}"), ("Оставить", "mine")))
        with db:
            db.execute("DELETE FROM bookings WHERE owner=? AND id=?", (uid, key))
        return Screen("Бронь отменена. Время снова доступно.", (MINE, HOME))
    if len(parts) < 2 or parts[1] not in ROOMS:
        return expired()
    action, room, *args = parts
    if action == "room" and not args:
        title, desc, cost = ROOMS[room]
        return Screen(f"Зал {title} · {desc}\n{money(cost)} за час\n\nВыберите день.",
                      tuple((label, f"day:{room}:{d}") for d, label in days.items()) + (HOME,))
    if not args or args[0] not in days:
        return expired()
    day = args[0]
    if action == "day" and len(args) == 1:
        taken = {h for h, in db.execute("SELECT hour FROM bookings WHERE room=? AND day=?",
                                       (room, day))}
        slots = tuple((f"{h}:00", f"slot:{room}:{day}:{h}") for h in HOURS if h not in taken)
        prompt = "Свободное время" if slots else "Все часы заняты"
        return Screen(f"{ROOMS[room][0]} · {days[day]}\n{prompt}",
                      slots + (("Другая дата", f"room:{room}"), HOME))
    if len(args) != 2 or args[1] not in HOURS:
        return expired()
    hour = args[1]
    if action == "slot":
        return Screen(f"Проверьте бронь\n{describe(room, day, hour)}",
                      (("Подтвердить", f"book:{room}:{day}:{hour}"),
                       ("Другое время", f"day:{room}:{day}"), HOME))
    if action == "book":
        key = secrets.token_hex(4)
        with db:
            added = db.execute("INSERT INTO bookings VALUES (?,?,?,?,?) "
                               "ON CONFLICT(room,day,hour) DO NOTHING",
                               (key, uid, room, day, hour)).rowcount
        if not added:
            return Screen("Это время уже занято.", (("Свободные часы", f"day:{room}:{day}"), MINE))
        return Screen(f"✓ Демо-бронь #{key}\n{describe(room, day, hour)}", (MINE, HOME))
    return expired()


def admin(db, today):
    rows = db.execute("SELECT room,day,hour FROM bookings WHERE day>=? ORDER BY day,hour LIMIT 20",
                      (today.isoformat(),)).fetchall()
    return Screen("Frame · Ближайшие брони\n\n" +
                  ("\n\n".join(describe(*r) for r in rows) or "Расписание свободно."), (HOME,))
