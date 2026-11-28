from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import get_settings
from app.domain.models import Booking, BookingEvent, Branch, NotificationTemplate, Tenant, TenantLanding
from app.domain.services.dgis_catalog import enrich_locations_coords
from app.domain.services.dgis_embed import landing_locations_from_row

_TOKEN = re.compile(r"\{([a-z_]+)\}")


@dataclass
class BookingMessageContext:
    service: str
    staff: str
    address: str
    price: str
    tenant_name: str
    dgis_url: str
    start_at: datetime | None
    timezone: str
    staff_photo_url: str | None
    venue_cover_url: str | None
    cancel_message: str = ""
    client_name: str = ""


TOKEN_PREVIEW_CONTEXT = BookingMessageContext(
    service="Стрижка",
    staff="Анна",
    address="ул. Примерная, 5",
    price="1500 ₽",
    tenant_name="Beauty Studio",
    dgis_url="https://2gis.ru",
    start_at=datetime(2026, 3, 15, 14, 30, tzinfo=ZoneInfo("Europe/Moscow")),
    timezone="Europe/Moscow",
    staff_photo_url=None,
    venue_cover_url=None,
    cancel_message="Переносим запись на другое время — напишите в чат салона.",
    client_name="Эдвард",
)

DEFAULT_BODIES: dict[str, str] = {
    "booking_confirmed": (
        "✅ <b>Запись подтверждена!</b>\n\n"
        "📅 {datetime}\n"
        "✂️ {service}\n"
        "👤 Мастер: {staff}\n"
        "📍 {address}\n"
        "🗺 <a href=\"{dgis_url}\">Маршрут в 2ГИС</a>"
    ),
    "reminder_24h": (
        "⏰ <b>Напоминание о визите</b>\n\n"
        "Ждём вас {datetime}\n"
        "📍 {address}\n"
        "✂️ {service} · 👤 {staff}"
    ),
    "reminder_2h": (
        "⏰ <b>Скоро ваш визит!</b>\n\n"
        "{datetime}\n"
        "📍 {address}\n"
        "Не забудьте подтвердить запись кнопкой ниже 👇"
    ),
    "booking_cancelled": (
        "❌ <b>Запись отменена</b>\n\n"
        "📅 {datetime}\n"
        "✂️ {service}\n"
        "👤 Мастер: {staff}"
        "{cancel_message_block}"
    ),
    "bot_start_returning": (
        "👋 <b>Рады вас видеть, {client_name}!</b>\n\n"
        "Бот салона <b>{tenant_name}</b> — запись на услуги, «Мои записи» и напоминания о визите в Telegram.\n\n"
        "📍 {address}\n"
        "🗺 <a href=\"{dgis_url}\">Маршрут в 2ГИС</a>\n\n"
        "Нажмите «Открыть» или выберите действие в меню ниже 👇"
    ),
}


def render_template(body: str, ctx: BookingMessageContext) -> str:
    tz = ZoneInfo(ctx.timezone or "Europe/Moscow")
    local = ctx.start_at.astimezone(tz) if ctx.start_at else None
    cancel_msg = (ctx.cancel_message or "").strip()
    values = {
        "client_name": (ctx.client_name or "").strip() or "—",
        "service": ctx.service or "—",
        "staff": ctx.staff or "—",
        "address": ctx.address or "адрес уточните у салона",
        "price": ctx.price or "—",
        "tenant_name": ctx.tenant_name or "—",
        "dgis_url": ctx.dgis_url or "",
        "date": local.strftime("%d.%m.%Y") if local else "—",
        "time": local.strftime("%H:%M") if local else "—",
        "datetime": local.strftime("%d.%m.%Y в %H:%M") if local else "—",
        "cancel_message": cancel_msg,
        "cancel_message_block": f"\n\n💬 {cancel_msg}" if cancel_msg else "",
    }

    def repl(m: re.Match[str]) -> str:
        key = m.group(1)
        return values.get(key, m.group(0))

    return _TOKEN.sub(repl, body)


def staff_media_path(
    *,
    photo_url: str | None,
    photo_file_id: str | None,
    tenant_public_id: str,
    staff_member_id: UUID,
) -> str | None:
    """Same rules as web staff card: photo_url or Telegram file served from /media/tg/."""
    if photo_url and str(photo_url).strip():
        return str(photo_url).strip()
    if photo_file_id:
        return f"/media/tg/{tenant_public_id}/{staff_member_id}"
    return None


def abs_media_url(path: str | None) -> str | None:
    if not path:
        return None
    if path.startswith("http://") or path.startswith("https://"):
        return path
    settings = get_settings()
    base = (settings.public_web_url or settings.webhook_base_url or "").rstrip("/")
    if not base:
        return None
    return f"{base}{path}"


async def _cancel_client_message(session: AsyncSession, booking_id: UUID, tenant_id: UUID) -> str:
    row = await session.execute(
        select(BookingEvent.payload)
        .where(
            BookingEvent.tenant_id == tenant_id,
            BookingEvent.booking_id == booking_id,
            BookingEvent.event_type == "cancelled",
        )
        .order_by(BookingEvent.created_at.desc())
        .limit(1)
    )
    payload = row.scalar_one_or_none()
    if not payload or not isinstance(payload, dict):
        return ""
    msg = payload.get("message") or payload.get("client_message")
    return str(msg).strip() if msg else ""


async def build_booking_context(session: AsyncSession, booking_id: UUID) -> BookingMessageContext | None:
    booking = await session.get(Booking, booking_id)
    if booking is None:
        return None
    tenant = await session.get(Tenant, booking.tenant_id)
    branch = await session.get(Branch, booking.branch_id)
    rows = (
        await session.execute(
            text(
                """
                SELECT lower(bi.during) AS start_at,
                       s.name AS service_name,
                       sm.id AS staff_id,
                       sm.display_name AS staff_name,
                       sm.photo_url AS staff_photo,
                       sm.photo_file_id AS staff_photo_file_id,
                       bi.price_cents,
                       bi.is_active
                FROM booking_item bi
                JOIN service s ON s.id = bi.service_id
                JOIN staff_member sm ON sm.id = bi.staff_member_id
                WHERE bi.booking_id = :bid
                ORDER BY lower(bi.during)
                """
            ),
            {"bid": str(booking_id)},
        )
    ).mappings().all()
    active = [r for r in rows if r["is_active"]]
    chosen = active or list(rows)
    landing = await session.scalar(select(TenantLanding).where(TenantLanding.tenant_id == booking.tenant_id))
    dgis_url = landing.dgis_url if landing and landing.dgis_url else ""
    if not chosen:
        start_at = None
        service = "Услуга"
        staff = "Мастер"
        staff_photo: str | None = None
        price = ""
    else:
        start_at = chosen[0]["start_at"]
        service_names: list[str] = []
        staff_names: list[str] = []
        price_cents = 0
        for item in chosen:
            service_name = str(item["service_name"] or "").strip()
            if service_name and service_name not in service_names:
                service_names.append(service_name)
            staff_name = str(item["staff_name"] or "").strip()
            if staff_name and staff_name not in staff_names:
                staff_names.append(staff_name)
            if item["price_cents"] is not None:
                price_cents += int(item["price_cents"])
        service = ", ".join(service_names) or "Услуга"
        staff = ", ".join(staff_names) or "Мастер"
        price = f"{price_cents // 100} ₽" if price_cents else ""
        first = chosen[0]
        staff_photo = staff_media_path(
            photo_url=first["staff_photo"],
            photo_file_id=first["staff_photo_file_id"],
            tenant_public_id=tenant.public_id if tenant else "",
            staff_member_id=UUID(str(first["staff_id"])),
        )
    cancel_message = await _cancel_client_message(session, booking_id, booking.tenant_id)
    return BookingMessageContext(
        service=service,
        staff=staff,
        address=(branch.address if branch else None) or "",
        price=price,
        tenant_name=tenant.name if tenant else "",
        dgis_url=dgis_url,
        start_at=start_at,
        timezone=branch.timezone if branch else "Europe/Moscow",
        staff_photo_url=staff_photo,
        venue_cover_url=landing.cover_url if landing else None,
        cancel_message=cancel_message,
    )


async def build_client_start_context(
    session: AsyncSession, tenant_id: UUID, *, client_name: str
) -> BookingMessageContext:
    tenant = await session.get(Tenant, tenant_id)
    landing = await session.scalar(select(TenantLanding).where(TenantLanding.tenant_id == tenant_id))
    branch = await session.scalar(select(Branch).where(Branch.tenant_id == tenant_id).limit(1))
    dgis_url = landing.dgis_url if landing and landing.dgis_url else ""
    return BookingMessageContext(
        service="",
        staff="",
        address=(branch.address if branch else None) or "",
        price="",
        tenant_name=tenant.name if tenant else "",
        dgis_url=dgis_url,
        start_at=None,
        timezone=branch.timezone if branch else "Europe/Moscow",
        staff_photo_url=None,
        venue_cover_url=landing.cover_url if landing else None,
        client_name=client_name,
    )


async def get_template_body(session: AsyncSession, tenant_id: UUID, kind: str) -> tuple[str, str]:
    tpl = await session.scalar(
        select(NotificationTemplate).where(
            NotificationTemplate.tenant_id == tenant_id, NotificationTemplate.kind == kind
        )
    )
    if tpl and tpl.body.strip():
        return tpl.body, tpl.parse_mode or "HTML"
    return DEFAULT_BODIES.get(kind, "Уведомление."), "HTML"


def template_includes_dgis_location(photo_slots: list[Any]) -> bool:
    return any(
        slot == "dgis_location" or (isinstance(slot, dict) and slot.get("type") == "dgis_location")
        for slot in photo_slots
    )


async def resolve_dgis_location_for_tenant(
    session: AsyncSession, tenant_id: UUID
) -> tuple[float, float, str | None] | None:
    landing = await session.scalar(select(TenantLanding).where(TenantLanding.tenant_id == tenant_id))
    if landing is None:
        return None
    tenant = await session.get(Tenant, tenant_id)
    locs = list(landing_locations_from_row(landing))
    if locs:
        enriched = await enrich_locations_coords(locs)
        primary = enriched[0] if enriched else {}
        lat, lon = primary.get("map_lat"), primary.get("map_lon")
        if lat is not None and lon is not None:
            label = (primary.get("label") or "").strip()
            title = label or ((tenant.name if tenant else None) or "").strip() or None
            return float(lat), float(lon), title
    if landing.map_lat is not None and landing.map_lon is not None:
        title = ((tenant.name if tenant else None) or "").strip() or None
        return float(landing.map_lat), float(landing.map_lon), title
    return None


async def resolve_photo_urls(
    session: AsyncSession, tenant_id: UUID, kind: str, ctx: BookingMessageContext
) -> list[str]:
    tpl = await session.scalar(
        select(NotificationTemplate).where(
            NotificationTemplate.tenant_id == tenant_id, NotificationTemplate.kind == kind
        )
    )
    slots: list[Any] = list(tpl.photo_slots) if tpl and tpl.photo_slots else []
    urls: list[str] = []
    for slot in slots[:10]:
        if slot == "staff" or (isinstance(slot, dict) and slot.get("type") == "staff"):
            u = abs_media_url(ctx.staff_photo_url)
            if u:
                urls.append(u)
        elif slot == "venue_cover" or (isinstance(slot, dict) and slot.get("type") == "venue_cover"):
            u = abs_media_url(ctx.venue_cover_url)
            if u:
                urls.append(u)
        elif isinstance(slot, dict) and slot.get("type") == "custom" and slot.get("url"):
            u = abs_media_url(str(slot["url"]))
            if u:
                urls.append(u)
        elif isinstance(slot, str) and slot.startswith("/media/"):
            u = abs_media_url(slot)
            if u:
                urls.append(u)
    return urls


def _strip_empty_dgis_links(text: str, ctx: BookingMessageContext) -> str:
    if not ctx.dgis_url:
        text = re.sub(r'🗺[^\n]*\n?', "", text)
        text = re.sub(r'<a href="">[^<]*</a>\n?', "", text)
    return text


async def _location_pin_for_template(
    session: AsyncSession, tenant_id: UUID, photo_slots: list[Any]
) -> dict[str, float | str] | None:
    if not template_includes_dgis_location(photo_slots):
        return None
    pin = await resolve_dgis_location_for_tenant(session, tenant_id)
    if not pin:
        return None
    lat, lon, title = pin
    location_pin: dict[str, float | str] = {"latitude": lat, "longitude": lon}
    if title:
        location_pin["title"] = title[:64]
    return location_pin


async def render_bot_start_message(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    client_name: str,
    kind: str = "bot_start_returning",
) -> tuple[str, str, list[str], dict[str, float | str] | None]:
    ctx = await build_client_start_context(session, tenant_id, client_name=client_name)
    body, parse_mode = await get_template_body(session, tenant_id, kind)
    tpl = await session.scalar(
        select(NotificationTemplate).where(
            NotificationTemplate.tenant_id == tenant_id, NotificationTemplate.kind == kind
        )
    )
    text = _strip_empty_dgis_links(render_template(body, ctx), ctx)
    photos = await resolve_photo_urls(session, tenant_id, kind, ctx)
    slots = list(tpl.photo_slots or []) if tpl else []
    location_pin = await _location_pin_for_template(session, tenant_id, slots)
    return text, parse_mode, photos, location_pin


async def render_booking_notification(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    kind: str,
    booking_id: UUID,
) -> tuple[str, str, list[str], dict[str, float | str] | None] | None:
    ctx = await build_booking_context(session, booking_id)
    if ctx is None:
        return None
    body, parse_mode = await get_template_body(session, tenant_id, kind)
    tpl = await session.scalar(
        select(NotificationTemplate).where(
            NotificationTemplate.tenant_id == tenant_id, NotificationTemplate.kind == kind
        )
    )
    text = _strip_empty_dgis_links(render_template(body, ctx), ctx)
    photos = await resolve_photo_urls(session, tenant_id, kind, ctx)
    slots = list(tpl.photo_slots or []) if tpl else []
    location_pin = await _location_pin_for_template(session, tenant_id, slots)
    return text, parse_mode, photos, location_pin