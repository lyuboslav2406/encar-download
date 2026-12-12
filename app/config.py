import logging
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DEFAULT_OPENAI_MODEL = "gpt-6.1-terra"
DEPRECATED_OPENAI_MODELS = {
    "gpt-5-mini": DEFAULT_OPENAI_MODEL,
    "gpt-5-mini-2025-08-07": DEFAULT_OPENAI_MODEL,
}
logger = logging.getLogger(__name__)


def resolve_openai_model(model: str | None) -> str:
    configured_model = (model or DEFAULT_OPENAI_MODEL).strip()
    replacement = DEPRECATED_OPENAI_MODELS.get(configured_model)
    if replacement:
        logger.warning(
            "OPENAI_MODEL=%s is retired; using replacement %s",
            configured_model,
            replacement,
        )
        return replacement
    return configured_model


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
GENERATED_DIR = BASE_DIR / "generated"
GENERATED_DIR.mkdir(exist_ok=True)

MAX_IMAGES = 15
OPENAI_MODEL = resolve_openai_model(os.getenv("OPENAI_MODEL"))
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Referer": "https://fem.encar.com/"
}

STATIC_FOOTER = """━━━━━━━━━━━━━━━━━━━
✅ Възможност за лизинг без първоначална вноска
✅ VIN проверка + пълен списък с екстри при интерес
✅ Доставка до 3 месеца – всичко организирано от нас
✅ Пълно съдействие до регистрация в България
━━━━━━━━━━━━━━━━━━━
📲 Следвайте ни във Facebook за още предложения
📞 Любо: 0877 56 77 52
📞 Михаил: 0878 588 266"""
