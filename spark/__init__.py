"""Spark · guided trial lesson request. No names or phone numbers."""
import secrets

from common import HOME, Screen, expired

NAME = "Spark"
COURSES = {"a": ("7–9 лет", "Scratch"), "b": ("10–12 лет", "Робототехника"),
           "c": ("13–16 лет", "Python")}
CAMPUS = {"n": "Центр", "s": "Юг", "o": "Онлайн"}
TIMES = {"w": "Будни после 16:00", "e": "Выходные до 13:00"}
MINE = ("Моя заявка", "mine")


def setup(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS trials(
            id TEXT PRIMARY KEY, owner INTEGER UNIQUE NOT NULL, course TEXT NOT NULL,
            campus TEXT NOT NULL, window TEXT NOT NULL, created TEXT NOT NULL
        )
    """)


def describe(course, campus, window):
    age, title = COURSES[course]
    return f"{title} · {age}\n{CAMPUS[campus]} · {TIMES[window]}"


def handle(db, uid, data, today):
    if data == "home":
        return Screen("Spark  ·  Пробный урок\n\nВыберите возрастную группу для примера. "
                      "Демо без личных данных.",
                      tuple((age, f"age:{k}") for k, (age, _) in COURSES.items()) + (MINE,))
    if data == "mine":
        row = db.execute("SELECT id,course,campus,window FROM trials WHERE owner=?", (uid,)).fetchone()
        if not row:
            return Screen("Активных заявок нет.", (HOME,))
        return Screen(f"Заявка #{row[0]} · ждёт подтверждения\n{describe(*row[1:])}",
                      (("Отозвать заявку", f"delete:{row[0]}"), HOME))
    action, _, key = data.partition(":")
    if action == "delete":
        with db:
            count = db.execute("DELETE FROM trials WHERE id=? AND owner=?", (key, uid)).rowcount
        return Screen("Заявка отозвана.", (HOME,)) if count else expired()
    if not key or key[0] not in COURSES:
        return expired()
    course = key[0]
    if action == "age" and len(key) == 1:
        return Screen(f"Рекомендуем курс «{COURSES[course][1]}».\nГде удобнее учиться?",
                      tuple((v, f"campus:{course}{k}") for k, v in CAMPUS.items()) + (HOME,))
    if len(key) < 2 or key[1] not in CAMPUS:
        return expired()
    if action == "campus" and len(key) == 2:
        return Screen("Когда вам удобно прийти на занятие?",
                      tuple((v, f"time:{key}{k}") for k, v in TIMES.items()) + (HOME,))
    if len(key) != 3 or key[2] not in TIMES:
        return expired()
    summary = describe(*key)
    if action == "time":
        return Screen(f"Проверьте заявку\n{summary}\n\nТочное время согласует администратор.",
                      (("Оставить демо-заявку", f"apply:{key}"), ("Изменить", "home")))
    if action == "apply":
        ticket = secrets.token_hex(4)
        with db:
            count = db.execute("INSERT INTO trials VALUES (?,?,?,?,?,?) ON CONFLICT(owner) DO NOTHING",
                               (ticket, uid, *key, today.isoformat())).rowcount
        if not count:
            return Screen("У вас уже есть заявка. Чтобы заменить её, отзовите предыдущую.", (MINE, HOME))
        return Screen(f"✓ Демо-заявка #{ticket}\n{summary}\nОжидает подтверждения.", (MINE, HOME))
    return expired()


def admin(db, today):
    rows = db.execute("SELECT id,course,campus,window FROM trials ORDER BY rowid DESC LIMIT 20")
    cards = [f"#{key} · {describe(*fields)}" for key, *fields in rows]
    return Screen("Spark · Новые заявки\n\n" + ("\n\n".join(cards) or "Заявок пока нет."), (HOME,))
