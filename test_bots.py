import sqlite3
import unittest
from datetime import date, timedelta

import dublio
import qarvi
import frame
import orbit
import spark
from run import BOTS, dispatch, route

DAY = date(2030, 12, 31)


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        for bot in BOTS.values():
            bot.setup(self.db)

    def tap(self, bot, data="home", user=1, day=DAY):
        view = bot.handle(self.db, user, data, day)
        self.assertEqual(len(view.buttons), len(view.markup()["inline_keyboard"]))
        self.assertTrue(view.text and view.buttons)
        return view

    def choose(self, bot, *indexes):
        view = self.tap(bot)
        for i in indexes:
            view = self.tap(bot, view.buttons[i][1])
        return view

    def test_payment_retry_and_repeat(self):
        bill = self.choose(orbit, 0)
        declined = self.tap(orbit, bill.buttons[1][1])
        self.assertIn("Нет активной", self.tap(orbit, "lesson").text)
        for _ in range(2):
            self.tap(orbit, declined.buttons[0][1])
        self.assertEqual(orbit.access_until(self.db, 1), DAY + timedelta(days=30))
        self.assertIn("Урок 01", self.tap(orbit, "lesson").text)
        self.assertIn("Нет активной", self.tap(orbit, "lesson", day=DAY + timedelta(days=30)).text)

    def test_renewal_and_separate_users(self):
        bill = self.choose(orbit, 1)
        self.tap(orbit, bill.buttons[0][1], 2)
        self.assertEqual(orbit.access_until(self.db, 2), date.min)
        self.tap(orbit, bill.buttons[0][1])
        self.choose(orbit, 0, 0)
        self.assertEqual(orbit.access_until(self.db, 1), DAY + timedelta(days=120))

    def test_cancelled_invoice_stays_closed(self):
        bill = self.choose(orbit, 0)
        self.tap(orbit, bill.buttons[2][1])
        self.tap(orbit, bill.buttons[0][1])
        self.assertEqual(orbit.access_until(self.db, 1), date.min)

    def test_booking_conflict_and_cancel(self):
        review = self.choose(frame, 1, 0, 1)
        self.tap(frame, review.buttons[0][1])
        other = self.tap(frame, review.buttons[0][1], 2)
        self.assertIn("занято", other.text)
        self.assertNotIn("12:00", dict(self.choose(frame, 1, 0).buttons))
        cancel = self.tap(frame, "mine").buttons[0][1]
        confirm = self.tap(frame, cancel).buttons[0][1]
        self.tap(frame, confirm, 2)
        self.assertIn("Ink", self.tap(frame, "mine").text)
        self.tap(frame, confirm)
        self.assertIn("12:00", dict(self.choose(frame, 1, 0).buttons))
        self.assertIn("Демо-бронь", self.tap(frame, review.buttons[0][1], 2).text)
        self.tap(frame, confirm)
        self.assertIn("Ink", self.tap(frame, "mine", 2).text)

    def test_stale_slot(self):
        action = self.choose(frame, 0, 0, 1).buttons[0][1]
        self.assertIn("устарела", self.tap(frame, action, day=DAY + timedelta(days=1)).text)

    def test_trial_review_duplicates_and_withdrawal(self):
        review = self.choose(spark, 1, 0, 1)
        self.assertIn("Робототехника", review.text)
        self.assertIn("нет", self.tap(spark, "mine").text)
        apply = review.buttons[0][1]
        self.tap(spark, apply)
        self.assertIn("уже", self.tap(spark, apply).text)
        remove = self.tap(spark, "mine").buttons[0][1]
        self.tap(spark, remove, 2)
        self.assertIn("Робототехника", spark.admin(self.db, DAY).text)
        self.tap(spark, remove)
        self.assertIn("нет", self.tap(spark, "mine").text)

    def test_all_courses_and_studios(self):
        for room, (name, _, _) in frame.ROOMS.items():
            self.assertIn(name, self.tap(frame, f"room:{room}").text)
        for k, (_, name) in spark.COURSES.items():
            for campus in spark.CAMPUS:
                for window in spark.TIMES:
                    self.assertIn(name, self.tap(spark, f"time:{k}{campus}{window}").text)

    def test_untrusted_callback_values(self):
        for bot in BOTS.values():
            for data in ["", "age:", "plan:-1", "book:sky:2031-01-01:99", "apply:zzz", "pay:'"]:
                self.assertIn("устарела", self.tap(bot, data).text)

    def test_two_riders_share_one_order(self):
        # Skis, 170 cm, EU 40 and snowboard, 180 cm, EU 43. Two days.
        view = self.choose(qarvi, 0, 1, 0, 4, 4, 1, 6, 7, 1, 0)
        self.assertIn("Лыжи · 170 см · EU 40", view.text)
        self.assertIn("Сноуборд · 180 см · EU 43", view.text)
        self.assertIn("Итого 32 000 ₸", view.text)
        self.assertIn("нет", qarvi.admin(self.db, DAY).text)
        self.tap(qarvi, view.buttons[0][1])
        self.assertIn("32 000 ₸", qarvi.admin(self.db, DAY).text)

    def test_single_rider_and_back(self):
        step = self.choose(qarvi, 0, 1)
        previous = self.tap(qarvi, step.buttons[-1][1])
        self.assertIn("сколько человек", previous.text)
        review = self.choose(qarvi, 0, 0, 1, 9, 9, 2, 3)
        self.assertIn("27 000 ₸", review.text)
        self.assertIn("195 см · EU 45", review.text)
        self.assertIn("4 янв", review.text)

    def test_itemized_estimate_and_flat_trip_fee(self):
        review = self.choose(dublio, 0, 1, 2, 1, 1, 1, 0)
        self.assertIn("Выезд · 10 000 ₸", review.text)
        self.assertIn("Монтаж · 24 000 ₸", review.text)
        self.assertIn("Итого 80 000 ₸", review.text)
        self.assertIn("Итого 18 000 ₸", self.choose(dublio, 0, 0, 1, 0, 0, 0, 0).text)

    def test_request_ownership_and_duplicate(self):
        for bot, path in [(qarvi, "00000"), (dublio, "10111")]:
            save = f"save:{path}:2031-01-01"
            self.assertIn("Демо-заявка", self.tap(bot, save).text)
            self.assertIn("уже", self.tap(bot, save).text)
            drop = self.tap(bot, "mine").buttons[0][1]
            self.tap(bot, drop, 2)
            self.assertIn("Итого", self.tap(bot, "mine").text)
            self.tap(bot, drop)
            self.assertIn("нет", self.tap(bot, "mine").text)

    def test_invalid_quote_and_stale_buttons(self):
        for bot in (qarvi, dublio):
            for data in ("pick:9", "save:0:2031-01-01", "save:00000:2030-12-31",
                         "review:99999:2031-01-01", "pick:-123", "pick:0000000000"):
                self.assertIn("устарела", self.tap(bot, data).text)

    def test_admin_is_private(self):
        for bot in BOTS.values():
            self.assertIn("администратору", route(bot, self.db, 1, "/admin", "2").text)
            self.assertIn(bot.NAME, route(bot, self.db, 2, "/admin", "2").text)

    def test_telegram_transport_without_network(self):
        calls = []

        def mock(method, **payload):
            calls.append((method, payload))

        msg = {"chat": {"id": 22, "type": "private"}, "text": "/start"}
        for bot in BOTS.values():
            dispatch(bot, self.db, {"message": msg}, mock, None)
            button = calls[-1][1]["reply_markup"]["inline_keyboard"][0][0]
            query = {"message": msg, "id": "abc", "from": {"id": 22}, "data": button["callback_data"]}
            dispatch(bot, self.db, {"callback_query": query}, mock, None)
            self.assertEqual(calls[-2][0], "answerCallbackQuery")
            self.assertEqual(calls[-1][1]["chat_id"], 22)
        count = len(calls)
        msg["chat"]["type"] = "group"
        dispatch(spark, self.db, {"message": msg}, mock, None)
        self.assertEqual(len(calls), count)


if __name__ == "__main__":
    unittest.main()
