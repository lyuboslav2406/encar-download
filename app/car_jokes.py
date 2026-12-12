from datetime import date
import json
from typing import Any


JOKE_LEAD_TIME_DAYS = 15
_OCCASIONS = (
    (1, 1, "Нова година"),
    (2, 14, "Свети Валентин"),
    (3, 1, "Баба Марта"),
    (3, 3, "3 март"),
    (3, 8, "8 март"),
    (5, 6, "Гергьовден"),
    (5, 24, "24 май"),
    (6, 1, "Началото на лятото"),
    (9, 6, "Съединението"),
    (9, 22, "Денят на независимостта"),
    (12, 24, "Бъдни вечер"),
    (12, 25, "Коледа"),
)
_SAFE_SPECIFICATION_FIELDS = {
    "body style",
    "battery",
    "drive",
    "electric range",
    "engine",
    "fuel",
    "gearbox",
    "power",
    "powertrain",
    "trim",
    "бързо зареждане",
    "батерия",
    "гориво",
    "двигател",
    "електромотор",
    "задвижване",
    "каросерия",
    "мощност",
    "пробег на батерия",
    "скорости",
}


def _season(today: date) -> str:
    if today.month in {3, 4, 5}:
        return "пролет"
    if today.month in {6, 7, 8}:
        return "лято"
    if today.month in {9, 10, 11}:
        return "есен"
    return "зима"


def get_car_joke_context(today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    upcoming_occasions = []

    for year in (today.year, today.year + 1):
        for month, day, name in _OCCASIONS:
            occasion_date = date(year, month, day)
            days_until = (occasion_date - today).days
            if 0 <= days_until <= JOKE_LEAD_TIME_DAYS:
                upcoming_occasions.append({"name": name, "days_until": days_until})

    upcoming_occasions.sort(key=lambda occasion: occasion["days_until"])
    return {
        "season": _season(today),
        "upcoming_occasions": upcoming_occasions,
    }


def build_car_joke_instructions(context: dict[str, Any]) -> str:
    upcoming = context.get("upcoming_occasions") or []
    upcoming_text = (
        ", ".join(f"{item['name']} след {item['days_until']} дни" for item in upcoming)
        or "няма конкретен празник през следващите 15 дни"
    )
    return f"""
Създай една кратка, оригинална и забавна шега на български за конкретната кола или марка.
Тонът да е закачлив и добронамерен, с разпознаваеми автомобилни клишета или ситуации от българските пътища.
Може да използваш популярни безобидни клишета за марки и модели, но не представяй дефект като доказан факт и не унижавай хора или групи.
По подразбиране шегата да е обикновена автомобилна закачка, не празничен поздрав.
Само ако наистина пасва, можеш понякога да използваш сезон или предстоящ празник; не насилвай темата.
Сезон: {context.get("season", "неуточнен")}.
Предстоящи поводи (в следващите 15 дни): {upcoming_text}.
Върни само една шега от едно или две изречения в полето joke.
Не добавяй joke към facebook_post.
""".strip()


def build_car_joke_prompt(
    title: str,
    context: dict[str, Any],
    vehicle_details: dict[str, Any] | None = None,
) -> str:
    joke_instructions = build_car_joke_instructions(context)
    vehicle_details = vehicle_details or {}
    specifications = vehicle_details.get("specifications")
    safe_specifications = (
        {
            key: value
            for key, value in specifications.items()
            if key.casefold() in _SAFE_SPECIFICATION_FIELDS
        }
        if isinstance(specifications, dict)
        else None
    )
    safe_details = {
        key: value
        for key, value in vehicle_details.items()
        if key in {"make", "model", "year", "fuel_type", "transmission", "engine", "power", "drive", "body_style"}
        and value is not None
        and value != ""
    }
    if safe_specifications:
        safe_details["specifications"] = safe_specifications
    prompt_context = {
        "vehicle": {
            "title": title,
            **safe_details,
        },
        "timing": context,
    }
    context_json = json.dumps(prompt_context, ensure_ascii=False)
    return f"""
Върни само валиден JSON със структура {{"joke": "..."}}.

Точната обява и данни за автомобила са в контекста по-долу.
Използвай марката, модела, годината и наличните характеристики, за да прецениш дали колата е градска/малка,
голяма/семейна, ниска/спортна, SUV/кросоувър или действително подходяща за офроуд.
Не наричай SUV проходим офроудър само по външен вид; съобразявай се със задвижването и спецификациите.
Ако данните не стигат за сигурен извод, направи шегата за стила на модела, без да представяш догадка като факт.
Може да използваш леки, добронамерени клишета за „женска“ или „мъжка“ кола само като очевидна закачка,
не като твърдение кой трябва да я кара и никога с обиден тон.

Контекст:
{context_json}

{joke_instructions}
""".strip()
