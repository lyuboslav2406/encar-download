import logging
import uuid
from typing import Any, Optional

from .car_jokes import get_car_joke_context
from .cleanup import cleanup_old_jobs
from .config import GENERATED_DIR
from .image_service import create_zip, download_images
from .openai_service import (
    build_facebook_post,
    generate_car_joke_with_openai,
    generate_facebook_data_with_openai,
)
from .pricing import (
    FRANKFURTER_SOURCE,
    calculate_final_price_eur,
    format_eur,
    format_km,
    get_eur_to_krw_rate_info,
    krw_to_eur_with_rate,
)
from .scraper import (
    download_html,
    extract_clean_car_text,
    extract_mileage,
    extract_price_krw,
    extract_year,
)
from .vintrade_parser import (
    VinTradeVehicle,
    build_vintrade_post,
    download_vintrade_images,
    fetch_vintrade_html,
    get_vintrade_vehicle_title,
    is_vintrade_url,
    parse_vintrade_html,
)
from .streamline_parser import (
    build_streamline_post,
    fetch_streamline_html,
    is_streamline_url,
    parse_streamline_html,
)

logger = logging.getLogger(__name__)


def _generate_car_joke(
    title: str,
    job_id: str,
    joke_context: dict[str, Any],
    vehicle_details: dict[str, Any] | None = None,
) -> tuple[str | None, str | None]:
    try:
        return generate_car_joke_with_openai(title, joke_context, vehicle_details), None
    except Exception:
        logger.exception("Car joke generation failed for job %s", job_id)
        return None, "Неуспешно генериране на шега. Проверете логовете на сървъра."


def process_encar(url: str, job_id: Optional[str] = None):
    if is_streamline_url(url):
        return process_streamline(url, job_id=job_id)
    if is_vintrade_url(url):
        return process_vintrade(url, job_id=job_id)

    cleanup_old_jobs(max_age_hours=24, max_jobs=30)
    job_id = job_id or str(uuid.uuid4())
    job_dir = GENERATED_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    html = download_html(url)
    (job_dir / "detail_page.html").write_text(html, encoding="utf-8")

    price_krw = extract_price_krw(html)
    car_year = extract_year(html)
    mileage = extract_mileage(html)
    joke_context = get_car_joke_context()

    krw_per_eur, exchange_rate_date = get_eur_to_krw_rate_info()
    base_price_eur = krw_to_eur_with_rate(price_krw, krw_per_eur)
    final_price_eur, extra_cost = calculate_final_price_eur(base_price_eur, car_year)

    clean_car_text = extract_clean_car_text(html)

    car_context = {
        "url": url,
        "year": car_year,
        "mileage": mileage,
        "price_krw": price_krw,
        "base_price_eur": round(base_price_eur),
        "extra_cost_eur": extra_cost,
        "final_price_eur": final_price_eur,
        "formatted_base_price_eur": format_eur(round(base_price_eur)),
        "formatted_final_price_eur": format_eur(final_price_eur),
        "formatted_mileage": format_km(mileage),
        "raw_car_text": clean_car_text,
        "joke_context": joke_context,
    }
    exchange_rate = {
        "source": FRANKFURTER_SOURCE,
        "date": exchange_rate_date,
        "base_currency": "EUR",
        "quote_currency": "KRW",
        "krw_per_eur": krw_per_eur,
    }

    generation_error = None
    try:
        vehicle_data = generate_facebook_data_with_openai(car_context)
        facebook_post = build_facebook_post(car_context, vehicle_data)
    except Exception:
        logger.exception("Encar description generation failed for job %s", job_id)
        # If generation fails, continue and still attempt to download images
        vehicle_data = {}
        facebook_post = ""
        generation_error = "Неуспешно генериране на описание. Проверете логовете на сървъра."

    car_joke = vehicle_data.get("joke")
    joke_error = None
    if not isinstance(car_joke, str) or not car_joke.strip():
        car_joke, joke_error = _generate_car_joke(
            vehicle_data.get("title") or "автомобил",
            job_id,
            joke_context,
            {
                "make": vehicle_data.get("make"),
                "model": vehicle_data.get("model"),
                "year": car_year,
            },
        )

    image_files = download_images(html, job_dir)
    zip_path = job_dir / "encar_images.zip"
    create_zip(image_files, zip_path)

    price_summary = f"""━━━━━━━━━━━━━━━━━━━
Година: {car_year}
Пробег: {format_km(mileage)} km
Цена в Encar: {price_krw:,} KRW
Цена в Encar, превалутирана в евро: {format_eur(round(base_price_eur))} €
Добавена доставка/комисионна: {format_eur(extra_cost)} €
Крайна цена до България: {format_eur(final_price_eur)} €
━━━━━━━━━━━━━━━━━━━""".replace(",", " ")

    return {
        "job_id": job_id,
        "vehicle_title": f"{vehicle_data['title']} — {car_year}" if vehicle_data.get("title") else None,
        "price_summary": price_summary,
        "exchange_rate": exchange_rate,
        "facebook_post": facebook_post,
        "generation_error": generation_error,
        "car_joke": car_joke,
        "joke_error": joke_error,
        "zip_url": f"/download/{job_id}",
        "photos_url": f"/photos/{job_id}",
        "images_count": len(image_files)
    }


def process_vintrade(url: str, job_id: Optional[str] = None):
    """Generate the existing job/result format from a VinTrade listing."""
    cleanup_old_jobs(max_age_hours=24, max_jobs=30)
    job_id = job_id or str(uuid.uuid4())
    job_dir = GENERATED_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    html = fetch_vintrade_html(url)
    (job_dir / "detail_page.html").write_text(html, encoding="utf-8")
    vehicle: VinTradeVehicle = parse_vintrade_html(html, url)
    facebook_post, price_summary = build_vintrade_post(vehicle)
    car_joke, joke_error = _generate_car_joke(
        vehicle.title or "автомобил",
        job_id,
        get_car_joke_context(),
        {
            "year": vehicle.year,
            "make": vehicle.specifications.get("Make"),
            "model": vehicle.specifications.get("Model"),
            "specifications": vehicle.specifications,
        },
    )

    image_files = download_vintrade_images(vehicle.image_urls, job_dir)
    zip_path = job_dir / "encar_images.zip"
    create_zip(image_files, zip_path)

    return {
        "job_id": job_id,
        "source": "vintrade",
        "vehicle_title": get_vintrade_vehicle_title(vehicle),
        "price_summary": price_summary,
        "exchange_rate": None,
        "facebook_post": facebook_post,
        "car_joke": car_joke,
        "joke_error": joke_error,
        "zip_url": f"/download/{job_id}",
        "photos_url": f"/photos/{job_id}",
        "images_count": len(image_files),
    }


def process_streamline(url: str, job_id: Optional[str] = None):
    """Generate the existing job/result format from a StreamLine listing."""
    from .streamline_parser import download_streamline_images

    cleanup_old_jobs(max_age_hours=24, max_jobs=30)
    job_id = job_id or str(uuid.uuid4())
    job_dir = GENERATED_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    html = fetch_streamline_html(url)
    (job_dir / "detail_page.html").write_text(html, encoding="utf-8")
    vehicle = parse_streamline_html(html, url)
    facebook_post, price_summary = build_streamline_post(vehicle)
    car_joke, joke_error = _generate_car_joke(
        vehicle.title or "автомобил",
        job_id,
        get_car_joke_context(),
        {
            "make": vehicle.make,
            "model": vehicle.model,
            "year": vehicle.year,
            "specifications": vehicle.specifications,
        },
    )

    image_files = download_streamline_images(vehicle.image_urls, job_dir)
    zip_path = job_dir / "encar_images.zip"
    create_zip(image_files, zip_path)

    title = vehicle.title
    if vehicle.year:
        title = f"{title} — {vehicle.year}" if title else str(vehicle.year)
    return {
        "job_id": job_id,
        "source": "streamline",
        "vehicle_title": title or None,
        "price_summary": price_summary,
        "exchange_rate": None,
        "facebook_post": facebook_post,
        "car_joke": car_joke,
        "joke_error": joke_error,
        "zip_url": f"/download/{job_id}",
        "photos_url": f"/photos/{job_id}",
        "images_count": len(image_files),
    }


def process_price_summary(url: str):
    if is_streamline_url(url):
        vehicle = parse_streamline_html(fetch_streamline_html(url), url)
        _, price_summary = build_streamline_post(vehicle)
        return {"price_summary": price_summary, "exchange_rate": None, "source": "streamline"}
    if is_vintrade_url(url):
        vehicle = parse_vintrade_html(fetch_vintrade_html(url), url)
        _, price_summary = build_vintrade_post(vehicle)
        return {"price_summary": price_summary, "exchange_rate": None, "source": "vintrade"}

    html = download_html(url)

    price_krw = extract_price_krw(html)
    car_year = extract_year(html)
    mileage = extract_mileage(html)

    krw_per_eur, exchange_rate_date = get_eur_to_krw_rate_info()
    base_price_eur = krw_to_eur_with_rate(price_krw, krw_per_eur)
    final_price_eur, extra_cost = calculate_final_price_eur(base_price_eur, car_year)

    price_summary = f"""Година: {car_year}
Пробег: {format_km(mileage)} km
Цена в Encar: {price_krw:,} KRW
Цена в Encar превалутирана в евро: {format_eur(round(base_price_eur))} €
Добавена доставка/комисионна: {format_eur(extra_cost)} €
Крайна цена до България: {format_eur(final_price_eur)} €""".replace(",", " ")

    return {
        "price_summary": price_summary,
        "exchange_rate": {
            "source": FRANKFURTER_SOURCE,
            "date": exchange_rate_date,
            "base_currency": "EUR",
            "quote_currency": "KRW",
            "krw_per_eur": krw_per_eur,
        },
    }
