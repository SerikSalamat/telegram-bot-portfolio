"""Dublio · podcast brief with a transparent, itemized estimate."""
import briefs
from briefs import setup
from common import money

NAME = "Dublio"
INTRO = "Соберите смету записи подкаста. Один час с одной камерой стоит 18 000 ₸. Дата предварительная."
PLACES = ("Студия", "Выезд по городу")
LENGTH = ("1 час", "2 часа", "3 часа")


def steps(answers):
    return [
        ("Где записываем?", ("Студия", "Выезд · +10 000 ₸")),
        ("Сколько человек в кадре, включая ведущего?", ("1", "2", "3", "4")),
        ("Сколько камер?", ("1 · включена", "2 · +5 000 ₸/ч", "3 · +10 000 ₸/ч")),
        ("Сколько времени займёт запись?", LENGTH),
        ("Нужен монтаж?", ("Только исходники", "Монтаж · +12 000 ₸/ч")),
    ]


def describe(answers, day):
    place, people, extra, length, edit = answers
    hours = length + 1
    fees = [("Запись", 18000 * hours), ("Доп. камеры", extra * 5000 * hours),
            ("Монтаж", edit * 12000 * hours), ("Выезд", place * 10000)]
    parts = [f"{PLACES[place]} · {day} · {LENGTH[length]}",
             f"В кадре — {people+1} · Камер — {extra+1}"]
    parts.extend(f"{name} · {money(cost)}" for name, cost in fees if cost)
    parts.append(f"Итого {money(sum(cost for _, cost in fees))}")
    return "\n".join(parts)


def handle(db, uid, data, today):
    return briefs.handle(db, uid, data, today, name=NAME, intro=INTRO, steps=steps, describe=describe)


def admin(db, today):
    return briefs.admin(db, NAME)
