import json
from typing import Any

from openai import OpenAI

from .car_jokes import build_car_joke_prompt, get_car_joke_context
from .config import OPENAI_API_KEY, OPENAI_MODEL, STATIC_FOOTER
from .legacy_post_generation import (
    apply_legacy_fallbacks_and_filters,
    build_legacy_openai_prompt,
    build_legacy_post_body,
)
from .pricing import format_eur, format_km

client = OpenAI(api_key=OPENAI_API_KEY)


def _request_json(prompt: str) -> dict[str, Any]:
    response = client.responses.create(
        model=OPENAI_MODEL,
        input=prompt,
        text={"format": {"type": "json_object"}},
    )

    raw = (response.output_text or "").strip()
    if not raw:
        status = getattr(response, "status", "unknown")
        incomplete_reason = getattr(getattr(response, "incomplete_details", None), "reason", None)
        raise ValueError(
            f"OpenAI върна празен отговор (status={status}, reason={incomplete_reason or 'unknown'})."
        )

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        raise ValueError("OpenAI не върна валиден JSON.")

    if not isinstance(data, dict):
        raise ValueError("OpenAI върна JSON с неочакван формат.")
    return data


def apply_fallbacks_and_filters(data, car_context):
    del car_context
    return apply_legacy_fallbacks_and_filters(data)


def generate_facebook_data_with_openai(car_context):
    final_price = format_eur(car_context["final_price_eur"])
    mileage = format_km(car_context["mileage"])
    prompt = build_legacy_openai_prompt(car_context, final_price=final_price, mileage=mileage)
    data = _request_json(prompt)
    vehicle_data = apply_fallbacks_and_filters(data, car_context)
    if not vehicle_data["title"]:
        raise ValueError("OpenAI не върна име на автомобила.")
    joke = vehicle_data.get("joke")
    vehicle_data["joke"] = joke.strip() if isinstance(joke, str) else ""
    return vehicle_data


def generate_car_joke_with_openai(
    title: str,
    joke_context: dict[str, Any] | None = None,
    vehicle_details: dict[str, Any] | None = None,
) -> str:
    context = joke_context or get_car_joke_context()
    data = _request_json(build_car_joke_prompt(title, context, vehicle_details))
    joke = data.get("joke")
    if not isinstance(joke, str) or not joke.strip():
        raise ValueError("OpenAI не върна шега за автомобила.")
    return joke.strip()


def build_facebook_post(car_context, data):
    final_price = format_eur(car_context["final_price_eur"])
    mileage = format_km(car_context["mileage"])
    post_body = build_legacy_post_body(car_context, data, final_price=final_price, mileage=mileage)

    final_post = post_body.rstrip()
    while final_post.endswith("━━━━━━━━━━━━━━━━━━━"):
        final_post = final_post[:-19].rstrip()

    return final_post + "\n" + STATIC_FOOTER
