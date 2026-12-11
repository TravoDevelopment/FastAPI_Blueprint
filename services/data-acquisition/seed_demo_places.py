"""Seed demo places (Sigiriya, Kandy) + facilities with categories, linked destination->facility.

Idempotent: safe to re-run. Uses the existing link-table pattern:
  destinations --< destination_facilities >-- facilities --< facility_categories >-- categories(type='facility')
"""

import asyncio
import json
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import config

SCHEMA = config.DB_SCHEMA


async def _category_id(session: AsyncSession, code: str) -> str:
    row = (
        await session.execute(
            text(f'SELECT id FROM "{SCHEMA}".categories WHERE code = :code AND is_active'),
            {"code": code},
        )
    ).first()
    if row is None:
        raise RuntimeError(f"category code {code!r} not found/active")
    return str(row[0])


async def _upsert_destination(session: AsyncSession, *, name: str, gn: str, lat: float, lon: float, desc: str) -> str:
    existing = (
        await session.execute(
            text(f'SELECT id FROM "{SCHEMA}".destinations WHERE name_key = :k AND gn_identifier = :gn'),
            {"k": name.casefold(), "gn": gn},
        )
    ).first()
    if existing:
        return str(existing[0])
    new_id = uuid4()
    await session.execute(
        text(
            f'INSERT INTO "{SCHEMA}".destinations '
            "(id, name, name_key, gn_identifier, latitude, longitude, description, status, created_at, updated_at, version) "
            "VALUES (:id, :name, :k, :gn, :lat, :lon, CAST(:desc AS jsonb), 'approved', now(), now(), 1)"
        ),
        {"id": new_id, "name": name, "k": name.casefold(), "gn": gn, "lat": lat, "lon": lon, "desc": json.dumps({"overview": desc} if desc else {})},
    )
    return str(new_id)


async def _upsert_facility(session: AsyncSession, *, name: str, lat: float, lon: float) -> str:
    existing = (
        await session.execute(
            text(f'SELECT id FROM "{SCHEMA}".facilities WHERE name_key = :k AND latitude = :lat AND longitude = :lon'),
            {"k": name.casefold(), "lat": lat, "lon": lon},
        )
    ).first()
    if existing:
        return str(existing[0])
    new_id = uuid4()
    await session.execute(
        text(
            f'INSERT INTO "{SCHEMA}".facilities '
            "(id, name, name_key, latitude, longitude, details, status, created_at, updated_at, version) "
            "VALUES (:id, :name, :k, :lat, :lon, :details, 'approved', now(), now(), 1)"
        ),
        {"id": new_id, "name": name, "k": name.casefold(), "lat": lat, "lon": lon, "details": "{}"},
    )
    return str(new_id)


async def _link(session: AsyncSession, sql: str, params: dict) -> None:
    await session.execute(text(sql), params)


async def main() -> None:
    engine = create_async_engine(
        config.database_url,
        connect_args={"server_settings": {"search_path": SCHEMA, "timezone": "UTC"}},
    )
    async with AsyncSession(engine) as session:
        async with session.begin():
            accommodation = await _category_id(session, "ACCOMMODATION_FACILITIES")
            food = await _category_id(session, "FOOD_BEVERAGE_FACILITIES")
            historical = await _category_id(session, "HISTORICAL_MONUMENT")

            sigiriya = await _upsert_destination(
                session,
                name="Sigiriya",
                gn="GN-SIGIRIYA-001",
                lat=7.9570,
                lon=80.7603,
                desc="Ancient rock fortress (demo seed)",
            )
            kandy = await _upsert_destination(
                session,
                name="Kandy",
                gn="GN-KANDY-001",
                lat=7.2906,
                lon=80.6337,
                desc="Cultural capital, Temple of the Tooth (demo seed)",
            )

            # destination_categories (destination-type categories, like destinations manage theirs)
            for dest_id, cat_id in [(sigiriya, historical)]:
                await _link(
                    session,
                    f'INSERT INTO "{SCHEMA}".destination_categories (destination_id, category_id) '
                    "VALUES (:d, :c) ON CONFLICT DO NOTHING",
                    {"d": dest_id, "c": cat_id},
                )

            hotel_sigiriya = await _upsert_facility(session, name="Sigiriya Heritage Hotel", lat=7.9610, lon=80.7630)
            food_sigiriya = await _upsert_facility(session, name="Sigiriya Food Court", lat=7.9585, lon=80.7615)
            hotel_kandy = await _upsert_facility(session, name="Kandy Lake Hotel", lat=7.2920, lon=80.6350)
            food_kandy = await _upsert_facility(session, name="Kandy Street Food", lat=7.2880, lon=80.6320)

            # facility_categories (facility-type categories)
            for fac_id, cat_id in [
                (hotel_sigiriya, accommodation),
                (food_sigiriya, food),
                (hotel_kandy, accommodation),
                (food_kandy, food),
            ]:
                await _link(
                    session,
                    f'INSERT INTO "{SCHEMA}".facility_categories (facility_id, category_id) '
                    "VALUES (:f, :c) ON CONFLICT DO NOTHING",
                    {"f": fac_id, "c": cat_id},
                )

            # destination_facilities (destination -> facility links)
            for dest_id, fac_id in [
                (sigiriya, hotel_sigiriya),
                (sigiriya, food_sigiriya),
                (kandy, hotel_kandy),
                (kandy, food_kandy),
            ]:
                await _link(
                    session,
                    f'INSERT INTO "{SCHEMA}".destination_facilities '
                    "(destination_id, facility_id, distance_meters, distance_type) "
                    "VALUES (:d, :f, 500, 'haversine') ON CONFLICT DO NOTHING",
                    {"d": dest_id, "f": fac_id},
                )

        # Report the seeded snapshot
        rows = (
            await session.execute(
                text(
                    f'SELECT d.name, c.name FROM "{SCHEMA}".destinations d '
                    f'JOIN "{SCHEMA}".destination_facilities df ON df.destination_id = d.id '
                    f'JOIN "{SCHEMA}".facility_categories fc ON fc.facility_id = df.facility_id '
                    f'JOIN "{SCHEMA}".categories c ON c.id = fc.category_id '
                    f"WHERE c.type = 'facility' AND c.is_active ORDER BY d.name, c.name"
                )
            )
        ).all()
        print(f"\nSeeded snapshot pairs ({len(rows)} jobs expected):")
        for place, category in rows:
            print(f"  {place} x {category}")

    await engine.dispose()
    print("\nDone. Now create a parent execution and POST its scraping-jobs (no body).")


if __name__ == "__main__":
    asyncio.run(main())
