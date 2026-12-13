"""Shared request wizard. Callback data holds choices, never prices or contact info."""
import secrets
from datetime import timedelta

from common import HOME, Screen, expired, short_day

MINE = ("Моя заявка", "mine")


def setup(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS briefs(
            id TEXT PRIMARY KEY, project TEXT NOT NULL, owner INTEGER NOT NULL,
            day TEXT NOT NULL, details TEXT NOT NULL, UNIQUE(project,owner)
        )
    """)


def handle(db, uid, data, today, *, name, intro, steps, describe):
    """Rebuild a validated path of answers before quoting or storing a request."""
    if data == "home":
        return Screen(f"{name} · Демо\n\n{intro}", (("Начать расчёт", "pick:"), MINE))
    if data == "mine":
        row = db.execute("SELECT id, details FROM briefs WHERE project=? AND owner=?",
                         (name, uid)).fetchone()
        if not row:
            return Screen("Активных заявок нет.", (HOME,))
        return Screen(f"Заявка #{row[0]}\n{row[1]}",
                      (("Отозвать заявку", f"drop:{row[0]}"), HOME))

    action, sep, payload = data.partition(":")
    if not sep:
        return expired()
    if action == "drop":
        with db:
            n = db.execute("DELETE FROM briefs WHERE project=? AND owner=? AND id=?",
                           (name, uid, payload)).rowcount
        return Screen("Заявка отозвана.", (HOME,)) if n else expired()
    if action not in ("pick", "review", "save"):
        return expired()

    path, _, day = payload.partition(":")
    if any(c not in "0123456789" for c in path):
        return expired()
    answers = []
    for c in path:
        fields = steps(answers)
        index = len(answers)
        if index >= len(fields) or int(c) >= len(fields[index][1]):
            return expired()
        answers.append(int(c))
    fields = steps(answers)
    back = ("Назад", "pick:" + path[:-1]) if path else HOME

    if action == "pick" and not day:
        if len(answers) < len(fields):
            question, choices = fields[len(answers)]
            buttons = tuple((label, f"pick:{path}{i}") for i, label in enumerate(choices))
            return Screen(question, buttons + (back,))
        options = [today + timedelta(days=i) for i in range(1, 5)]
        return Screen("Выберите желаемую дату.",
                      tuple((short_day(d), f"review:{path}:{d}") for d in options) + (back,))

    if len(answers) != len(fields) or action not in ("review", "save"):
        return expired()
    days = {d.isoformat(): short_day(d) for d in
            (today + timedelta(days=i) for i in range(1, 5))}
    if day not in days:
        return expired()
    details = describe(answers, days[day])
    if action == "review":
        return Screen("Проверьте расчёт\n" + details,
                      (("Оставить демо-заявку", "save:" + payload),
                       ("Изменить дату", "pick:" + path), ("Пересчитать", "pick:"), HOME))

    ticket = secrets.token_hex(4)
    with db:
        inserted = db.execute("INSERT INTO briefs VALUES (?,?,?,?,?) "
                              "ON CONFLICT(project,owner) DO NOTHING",
                              (ticket, name, uid, day, details)).rowcount
    if not inserted:
        return Screen("Заявка уже есть. Для замены отзовите её в меню.", (MINE, HOME))
    return Screen(f"✓ Демо-заявка #{ticket}\n{details}\nОжидает подтверждения.", (MINE, HOME))


def admin(db, name):
    rows = db.execute("SELECT id, details FROM briefs WHERE project=? ORDER BY day LIMIT 10",
                      (name,)).fetchall()
    cards = [f"#{key}\n{details}" for key, details in rows]
    return Screen(f"{name} · Заявки по дате\n\n" +
                  ("\n\n".join(cards) or "Заявок пока нет."), (HOME,))
