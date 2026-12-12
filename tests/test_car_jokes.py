import unittest
from datetime import date

from app.car_jokes import (
    JOKE_LEAD_TIME_DAYS,
    build_car_joke_prompt,
    get_car_joke_context,
)


class CarJokeContextTests(unittest.TestCase):
    def test_includes_occasions_within_fifteen_days_across_year_boundary(self):
        context = get_car_joke_context(date(2026, 12, 17))
        new_year = next(
            occasion for occasion in context["upcoming_occasions"]
            if occasion["name"] == "Нова година"
        )

        self.assertEqual(JOKE_LEAD_TIME_DAYS, 15)
        self.assertEqual(new_year["days_until"], 15)
        next_day_context = get_car_joke_context(date(2026, 12, 16))
        self.assertNotIn(
            "Нова година",
            [occasion["name"] for occasion in next_day_context["upcoming_occasions"]],
        )

    def test_includes_christmas_and_new_year_when_both_are_near(self):
        context = get_car_joke_context(date(2026, 12, 10))

        self.assertEqual(
            context["upcoming_occasions"],
            [
                {"name": "Бъдни вечер", "days_until": 14},
                {"name": "Коледа", "days_until": 15},
            ],
        )

    def test_joke_prompt_keeps_holidays_optional(self):
        context = get_car_joke_context(date(2026, 2, 1))
        prompt = build_car_joke_prompt(
            "Ford Bronco",
            context,
            {
                "make": "Ford",
                "model": "Bronco",
                "year": 2024,
                "specifications": {"Drive": "4x4", "VIN": "private-vin"},
            },
        )

        self.assertIn("Свети Валентин след 13 дни", prompt)
        self.assertIn("не празничен поздрав", prompt)
        self.assertIn("Само ако наистина пасва", prompt)
        self.assertIn('"make": "Ford"', prompt)
        self.assertIn('"model": "Bronco"', prompt)
        self.assertIn('"Drive": "4x4"', prompt)
        self.assertNotIn("private-vin", prompt)


if __name__ == "__main__":
    unittest.main()
