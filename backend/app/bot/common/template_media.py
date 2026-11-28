from __future__ import annotations

from aiogram import Bot
from aiogram.types import InputMediaPhoto


async def send_template_media_extras(
    bot: Bot,
    chat_id: int,
    *,
    photo_urls: list[str],
    location_pin: dict[str, float | str] | None,
) -> None:
    """Photos and optional map pin after the main template text (no reply keyboard)."""
    if photo_urls:
        if len(photo_urls) == 1:
            await bot.send_photo(chat_id, photo_urls[0])
        else:
            media = [InputMediaPhoto(media=url) for url in photo_urls[:10]]
            await bot.send_media_group(chat_id, media)
    if location_pin:
        lat = float(location_pin["latitude"])
        lon = float(location_pin["longitude"])
        title = location_pin.get("title")
        if title:
            await bot.send_venue(
                chat_id,
                latitude=lat,
                longitude=lon,
                title=str(title)[:64],
                address="2ГИС",
            )
        else:
            await bot.send_location(chat_id, latitude=lat, longitude=lon)