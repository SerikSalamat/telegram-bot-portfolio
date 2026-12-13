"""Small output model shared by the offline console and Telegram."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

KZ = timezone(timedelta(hours=5))
Button = tuple[str, str]
HOME = ("В меню", "home")


@dataclass(frozen=True)
class Screen:
    text: str
    buttons: tuple[Button, ...] = ()

    def markup(self):
        rows = []
        for label, data in self.buttons:
            if not 1 <= len(data.encode()) <= 64:
                raise ValueError("Invalid callback length")
            rows.append([{"text": label, "callback_data": data}])
        return {"inline_keyboard": rows}


def local_day():
    return datetime.now(KZ).date()


def short_day(day):
    months = "янв фев мар апр мая июн июл авг сен окт ноя дек".split()
    return f"{day.day} {months[day.month - 1]}"


def money(value):
    return f"{value:,} ₸".replace(",", " ")


def expired():
    return Screen("Эта кнопка устарела. Выберите действие заново.", (HOME,))
