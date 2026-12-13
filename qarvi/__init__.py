"""Qarvi · one rental request for one or two riders."""
import briefs
from briefs import setup
from common import money

NAME = "Qarvi"
INTRO = "Соберите комплект для одного или двоих. Цены за сутки. Наличие уточнит менеджер."
GEAR = (("Лыжи", 7000), ("Сноуборд", 9000))
HEIGHTS = tuple(range(150, 196, 5))
BOOTS = tuple(range(36, 46))
LENGTH = ("1 день", "2 дня", "3 дня")


def steps(answers):
    result = [("На сколько человек?", ("Один", "Двое"))]
    for i in range(1 + (answers[0] if answers else 0)):
        title = f"Участник {i+1} · "
        result.extend([
            (title + "снаряжение", tuple(f"{g} · {money(p)}/сутки" for g, p in GEAR)),
            (title + "примерный рост", tuple(f"{h} см" for h in HEIGHTS)),
            (title + "размер ботинок EU", tuple(str(b) for b in BOOTS)),
        ])
    return result + [("На сколько дней?", LENGTH)]


def describe(answers, day):
    lines, per_day = [], 0
    for i in range(1 + answers[0]):
        gear, height, boot = answers[1 + 3*i:4 + 3*i]
        label, cost = GEAR[gear]
        lines.append(f"{i+1}. {label} · {HEIGHTS[height]} см · EU {BOOTS[boot]}")
        per_day += cost
    length = answers[-1]
    lines.append(f"С {day} · {LENGTH[length]}")
    lines.append(f"{money(per_day)}/сутки · Итого {money(per_day * (length + 1))}")
    return "\n".join(lines)


def handle(db, uid, data, today):
    return briefs.handle(db, uid, data, today, name=NAME, intro=INTRO, steps=steps, describe=describe)


def admin(db, today):
    return briefs.admin(db, NAME)
