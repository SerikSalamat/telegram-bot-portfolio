"""Orbit · simulated checkout and time-limited membership."""
import secrets
from datetime import date, timedelta

from common import HOME, Screen, expired, money

PLANS = {"30": 4900, "90": 11900}
NAME = "Orbit"


def setup(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS invoices (
            id TEXT PRIMARY KEY, owner INTEGER NOT NULL, days INTEGER NOT NULL,
            amount INTEGER NOT NULL, state TEXT NOT NULL, until_day TEXT
        );
        CREATE INDEX IF NOT EXISTS invoice_owner ON invoices(owner, state);
    """)


def access_until(db, uid):
    end, = db.execute(
        "SELECT max(until_day) FROM invoices WHERE owner=? AND state='paid'", (uid,)
    ).fetchone()
    return date.fromisoformat(end) if end else date.min


def handle(db, uid, data, today):
    action, _, key = data.partition(":")
    if action == "home":
        return Screen("Orbit  ·  Клуб монтажа\n\nВыберите срок доступа к урокам. "
                      "Оплата тестовая, деньги не списываются.",
                      tuple((f"{days} дней · {money(price)}", f"plan:{days}")
                            for days, price in PLANS.items()) + (("Мой доступ", "access"),))
    if action == "plan" and key in PLANS:
        key_id = secrets.token_hex(5)
        with db:
            db.execute("INSERT INTO invoices VALUES (?,?,?,?, 'open', NULL)",
                       (key_id, uid, int(key), PLANS[key]))
        return Screen(f"Тестовый счёт #{key_id}\nКлуб монтажа · {key} дней\n"
                      f"К оплате {money(PLANS[key])}\n\nВыберите результат платежа.",
                      (("Успешная оплата", f"pay:{key_id}"),
                       ("Отказ банка", f"fail:{key_id}"), ("Отменить счёт", f"cancel:{key_id}")))
    if action in ("pay", "cancel", "fail"):
        # Serialize the read plus extension, even across multiple workers.
        with db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT days,amount,state FROM invoices WHERE owner=? AND id=?",
                             (uid, key)).fetchone()
            if not row:
                return expired()
            days, amount, state = row
            if state != "open":
                return Screen("Этот счёт уже закрыт.", (("Мой доступ", "access"), HOME))
            if action == "fail":
                return Screen("Тестовый платёж отклонён. Доступ не изменился.",
                              (("Повторить оплату", f"pay:{key}"), ("Отменить счёт", f"cancel:{key}")))
            if action == "cancel":
                db.execute("UPDATE invoices SET state='cancelled' WHERE id=?", (key,))
                return Screen("Счёт отменён.", (HOME,))
            end = max(today, access_until(db, uid)) + timedelta(days=days)
            db.execute("UPDATE invoices SET state='paid',until_day=? WHERE id=?",
                       (end.isoformat(), key))
        return Screen(f"✓ Тестовый платёж прошёл\n{money(amount)} · счёт #{key}\n"
                      f"Доступ до {end:%d.%m.%Y}, 00:00 (UTC+5).\nСписаний нет.",
                      (("Открыть урок", "lesson"), ("Мой доступ", "access"), HOME))
    if action in ("lesson", "access"):
        end = access_until(db, uid)
        if end <= today:
            return Screen("Нет активной подписки.", (("Выбрать тариф", "home"),))
        if action == "lesson":
            return Screen("Урок 01  ·  Склейка по движению\n\n"
                          "Обрежьте первый кадр в середине жеста. Начните второй с той же фазы "
                          "движения. Посмотрите стык без звука и сдвиньте его на кадр для сравнения.",
                          (("Мой доступ", "access"), HOME))
        return Screen(f"Подписка активна до {end:%d.%m.%Y}, 00:00 (UTC+5).",
                      (("Открыть урок", "lesson"), ("Продлить", "home")))
    return expired()


def admin(db, today):
    count, total = db.execute(
        "SELECT count(*),coalesce(sum(amount),0) FROM invoices WHERE state='paid'"
    ).fetchone()
    return Screen(f"Orbit · Тестовые оплаты\nУспешных счетов — {count}\n"
                  f"Сумма в симуляторе — {money(total)}", (HOME,))
