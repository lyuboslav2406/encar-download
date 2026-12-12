import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app import openai_service
from app.config import DEFAULT_OPENAI_MODEL, resolve_openai_model


class OpenAIServiceTests(unittest.TestCase):
    def setUp(self):
        self.car_context = {
            "final_price_eur": 25_000,
            "mileage": 50_000,
            "year": 2022,
            "raw_car_text": "2022 Audi Q4 e-tron",
        }

    def test_requests_json_and_returns_vehicle_data(self):
        payload = {
            "title": "Audi Q4 e-tron",
            "make": "Audi",
            "model": "Q4 e-tron",
            "fuel": "Електричество",
            "transmission": "Автоматик",
            "short_accent": "Електрически SUV",
            "strong_highlights": ["Електрическо задвижване"],
            "joke": "Тази кола минава неравностите като да са част от окачването.",
        }
        response = SimpleNamespace(output_text=json.dumps(payload, ensure_ascii=False))

        with patch.object(openai_service.client.responses, "create", return_value=response) as create:
            result = openai_service.generate_facebook_data_with_openai(self.car_context)

        self.assertEqual(result["title"], "Audi Q4 e-tron")
        self.assertEqual((result["make"], result["model"]), ("Audi", "Q4 e-tron"))
        self.assertIn("неравностите", result["joke"])
        self.assertEqual(
            create.call_args.kwargs["text"],
            {"format": {"type": "json_object"}},
        )

    def test_rejects_empty_response_and_missing_vehicle_title(self):
        responses = [
            SimpleNamespace(output_text="", status="incomplete", incomplete_details=None),
            SimpleNamespace(output_text='{"title": ""}'),
        ]

        for response in responses:
            with self.subTest(response=response):
                with patch.object(openai_service.client.responses, "create", return_value=response):
                    with self.assertRaises(ValueError):
                        openai_service.generate_facebook_data_with_openai(self.car_context)

    def test_replaces_retired_model_and_preserves_custom_model(self):
        with self.assertLogs("app.config", level="WARNING"):
            self.assertEqual(resolve_openai_model("gpt-5-mini"), DEFAULT_OPENAI_MODEL)
        self.assertEqual(resolve_openai_model("custom-model"), "custom-model")

    def test_generates_separate_car_joke_with_context(self):
        context = {
            "season": "зима",
            "upcoming_occasions": [{"name": "Коледа", "days_until": 5}],
        }
        response = SimpleNamespace(output_text='{"joke": "Коледно BMW търси сняг, за да тества зимните гуми."}')

        with patch.object(openai_service.client.responses, "create", return_value=response) as create:
            joke = openai_service.generate_car_joke_with_openai(
                "BMW 3 Series",
                context,
                {"make": "BMW", "model": "3 Series", "specifications": {"Drive": "RWD"}},
            )

        self.assertIn("BMW", joke)
        self.assertIn("Коледа след 5 дни", create.call_args.kwargs["input"])
        self.assertIn('"model": "3 Series"', create.call_args.kwargs["input"])
        self.assertEqual(
            create.call_args.kwargs["text"],
            {"format": {"type": "json_object"}},
        )


if __name__ == "__main__":
    unittest.main()
