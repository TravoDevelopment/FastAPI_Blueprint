"""Seed demo destinations and facilities for local frontend/QA work.

Place discovery depends on LLM/web-search keys and upstream rate limits, so someone without a
working `LLM_API_KEY` (or who keeps hitting 429s) can run this instead and get a usable dataset.

This file is standalone: it only needs `sqlalchemy` and `asyncpg` plus a reachable, already
migrated `data_acquisition` schema (the 27 categories are seed data from the Alembic migration).

Idempotent: rows are upserted by their natural keys, so re-running refreshes the demo data
without creating duplicates.

Usage:

    pip install sqlalchemy asyncpg
    export DB_PASSWORD=...                      # plus DB_HOST/DB_PORT/DB_NAME/DB_USERNAME if not defaults
    python seed_demo_places.py

or pass `DATABASE_URL` directly (postgresql+asyncpg://user:password@host:port/dbname), and
`DB_SCHEMA` to target a schema other than `data_acquisition`.
"""

from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass, field
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine


def _database_url() -> str:
    explicit = os.getenv("DATABASE_URL")
    if explicit:
        return explicit
    password = os.getenv("DB_PASSWORD")
    if not password:
        raise SystemExit("Set DB_PASSWORD or DATABASE_URL before running the seeder.")
    host = os.getenv("DB_HOST", "127.0.0.1")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME", "app")
    username = os.getenv("DB_USERNAME", "app")
    return f"postgresql+asyncpg://{username}:{password}@{host}:{port}/{name}"


SCHEMA = os.getenv("DB_SCHEMA", "data_acquisition")


@dataclass(frozen=True)
class FacilitySeed:
    name: str
    latitude: float
    longitude: float
    categories: tuple[str, ...]
    summary: str
    details: dict[str, object] = field(default_factory=dict)
    distance_meters: float = 400.0
    distance_type: str = "haversine"
    source_urls: tuple[str, ...] = ()


@dataclass(frozen=True)
class DestinationSeed:
    name: str
    gn_identifier: str
    latitude: float
    longitude: float
    categories: tuple[str, ...]
    overview: str
    facts: dict[str, str] = field(default_factory=dict)
    image_urls: tuple[str, ...] = ()
    youtube_urls: tuple[str, ...] = ()
    source_urls: tuple[str, ...] = ()
    facilities: tuple[FacilitySeed, ...] = ()


def _image(slug: str) -> str:
    return f"https://picsum.photos/seed/{slug}/1200/800"


DESTINATIONS: tuple[DestinationSeed, ...] = (
    DestinationSeed(
        name="Sigiriya Rock Fortress",
        gn_identifier="2206050",
        latitude=7.9570,
        longitude=80.7603,
        categories=("HISTORICAL_MONUMENT", "CULTURAL_HERITAGE"),
        overview=(
            "Sigiriya is a 5th-century rock fortress rising 200 m above the plain, famous for its "
            "water gardens, mirror wall and frescoes."
        ),
        facts={
            "history": "Built by King Kashyapa I (477-495 CE) as a fortified palace complex; later a Buddhist monastery.",
            "significance": "UNESCO World Heritage Site and one of Sri Lanka's most visited monuments.",
            "visitor_experience": "Climb ~1,200 steps through frescoes and the lion paws to the summit plateau.",
            "tips_and_essentials": "Start at opening time, carry water, avoid midday heat, and keep monkeys at a distance.",
            "practical_information": "Entry ticket at the visitor centre; guides available; 3-4 hours recommended.",
            "highlights_and_experiences": "Water gardens, Sigiriya frescoes, mirror wall, summit palace ruins, sunset views.",
        },
        image_urls=(_image("sigiriya"), _image("sigiriya-frescoes")),
        source_urls=("https://en.wikipedia.org/wiki/Sigiriya",),
        facilities=(
            FacilitySeed(
                "Sigiriya Visitor Centre",
                7.9572,
                80.7595,
                ("VISITOR_INFORMATION",),
                "Ticket counter, site map and audio guides at the main entrance.",
                {"openingHours": "07:00-17:30", "contact": "+94 66 225 0000"},
                120,
                source_urls=("https://www.sigiriyafortress.lk/",),
            ),
            FacilitySeed(
                "Sigiriya Main Car Park",
                7.9560,
                80.7598,
                ("PARKING_FACILITIES",),
                "Paved car and coach parking next to the entrance.",
                {"capacity": "80 vehicles", "openingHours": "06:30-18:30"},
                180,
            ),
            FacilitySeed(
                "Sigiriya Food Court",
                7.9585,
                80.7615,
                ("FOOD_BEVERAGE_FACILITIES",),
                "Local rice-and-curry stalls and drinks near the ticket gate.",
                {"openingHours": "07:00-18:00"},
                220,
            ),
            FacilitySeed(
                "Sigiriya Heritage Hotel",
                7.9610,
                80.7630,
                ("ACCOMMODATION_FACILITIES",),
                "Garden hotel with views of the rock.",
                {"rooms": 42, "contact": "+94 66 228 6000"},
                520,
            ),
        ),
    ),
    DestinationSeed(
        name="Pidurangala Rock",
        gn_identifier="2206020",
        latitude=7.9735,
        longitude=80.7612,
        categories=("MOUNTAIN_SCENIC", "HIKING_TREKKING", "NATURE_EXPLORATION"),
        overview=(
            "A boulder-strewn summit opposite Sigiriya with the classic sunset view of the fortress "
            "and a short, steep hike through forest and a cave temple."
        ),
        facts={
            "history": "Home to a Buddhist cave temple and monastery used during the Sigiriya period.",
            "significance": "Best public viewpoint of Sigiriya; quieter alternative to the fortress climb.",
            "visitor_experience": "30-45 minute hike from the temple car park; scrambling over rocks at the top.",
            "tips_and_essentials": "Wear grippy shoes, carry a torch for the cave, and cover knees/shoulders for the temple.",
            "practical_information": "Small entrance fee at the temple; no shops after the car park.",
            "highlights_and_experiences": "Sunrise and sunset views, reclining Buddha cave, boulder scramble.",
        },
        image_urls=(_image("pidurangala"),),
        source_urls=("https://en.wikipedia.org/wiki/Pidurangala_Vihara",),
        facilities=(
            FacilitySeed(
                "Pidurangala Temple",
                7.9718,
                80.7598,
                ("RELIGIOUS_SITE",),
                "Cave temple at the start of the summit trail.",
                {"openingHours": "06:00-18:00"},
                250,
            ),
            FacilitySeed(
                "Pidurangala Car Park",
                7.9725,
                80.7605,
                ("PARKING_FACILITIES",),
                "Small gravel car park at the temple entrance.",
                {"capacity": "25 vehicles"},
                90,
            ),
            FacilitySeed(
                "Pidurangala Viewpoint Cafe",
                7.9740,
                80.7618,
                ("FOOD_BEVERAGE_FACILITIES",),
                "Drinks and short eats beside the trailhead.",
                {"openingHours": "06:30-18:30"},
                150,
            ),
        ),
    ),
    DestinationSeed(
        name="Temple of the Sacred Tooth Relic",
        gn_identifier="2133090",
        latitude=7.2936,
        longitude=80.6413,
        categories=("RELIGIOUS_SITE", "CULTURAL_HERITAGE"),
        overview=(
            "The Temple of the Tooth (Sri Dalada Maligawa) in Kandy houses a relic of the Buddha's "
            "tooth and anchors the annual Esala Perahera procession."
        ),
        facts={
            "history": "Royal temple of the Kandy kingdom, built in the 16th century and rebuilt after 1998 bombing.",
            "significance": "UNESCO World Heritage Site and the most important Buddhist shrine in Sri Lanka.",
            "visitor_experience": "Quiet courtyards, drumming ceremonies three times a day, and a museum.",
            "tips_and_essentials": "Remove shoes and hats, wear white or modest clothing, and keep shoulders covered.",
            "practical_information": "Open dawn to dusk with ceremony breaks; ticket office at the east gate.",
            "highlights_and_experiences": "Relic chamber, Kandy Lake walk, evening Thevava ceremony, museum.",
        },
        image_urls=(_image("kandy-temple"),),
        source_urls=("https://en.wikipedia.org/wiki/Temple_of_the_Tooth",),
        facilities=(
            FacilitySeed(
                "Kandy Lake Hotel",
                7.2920,
                80.6350,
                ("ACCOMMODATION_FACILITIES",),
                "Lakeside hotel a short walk from the temple.",
                {"rooms": 60},
                650,
            ),
            FacilitySeed(
                "Kandy City Centre Parking",
                7.2930,
                80.6385,
                ("PARKING_FACILITIES",),
                "Multi-storey parking behind the temple precinct.",
                {"capacity": "150 vehicles", "openingHours": "07:00-22:00"},
                320,
            ),
            FacilitySeed(
                "Kandy Street Food",
                7.2880,
                80.6320,
                ("FOOD_BEVERAGE_FACILITIES",),
                "Kottu, hoppers and tea stalls around the market.",
                {"openingHours": "10:00-23:00"},
                780,
            ),
            FacilitySeed(
                "Kandy ATM & Banking",
                7.2925,
                80.6390,
                ("ATM_BANKING",),
                "Cash machines beside the temple entrance road.",
                {"openingHours": "24 hours"},
                180,
            ),
        ),
    ),
    DestinationSeed(
        name="Ella Rock",
        gn_identifier="8136080",
        latitude=6.8570,
        longitude=81.0510,
        categories=("HIKING_TREKKING", "MOUNTAIN_SCENIC"),
        overview=(
            "A full-day hike from Ella village along tea estates and jungle tracks to a cliff-top "
            "viewpoint over the Ella Gap."
        ),
        facts={
            "history": "A local walking route through tea smallholdings, popular since the 1990s.",
            "significance": "One of the best sunrise hikes in the hill country.",
            "visitor_experience": "4-6 hours return; muddy sections after rain; railway track walk at the start.",
            "tips_and_essentials": "Start by 05:30, hire a guide for the forest section, and carry 2 L of water.",
            "practical_information": "No entrance fee; tuk-tuk to the trailhead from Ella town.",
            "highlights_and_experiences": "Tea estate trails, jungle canopy, cliff viewpoint, sunrise over the gap.",
        },
        image_urls=(_image("ella-rock"),),
        source_urls=("https://en.wikipedia.org/wiki/Ella,_Sri_Lanka",),
        facilities=(
            FacilitySeed(
                "Ella Railway Station",
                6.8752,
                81.0466,
                ("PUBLIC_TRANSPORT",),
                "Colonial-era station on the Kandy-Badulla line.",
                {"openingHours": "05:00-20:00"},
                2100,
            ),
            FacilitySeed(
                "Ella Mountain Guest House",
                6.8667,
                81.0500,
                ("ACCOMMODATION_FACILITIES",),
                "Guesthouse with a valley view on the edge of town.",
                {"rooms": 12},
                620,
            ),
            FacilitySeed(
                "Ella Cafe",
                6.8680,
                81.0480,
                ("FOOD_BEVERAGE_FACILITIES",),
                "Breakfast and coffee shop on the main road.",
                {"openingHours": "07:00-21:00"},
                700,
            ),
            FacilitySeed(
                "Ella First Aid Post",
                6.8672,
                81.0492,
                ("FIRST_AID_MEDICAL",),
                "Rural clinic with basic first aid and pharmacy.",
                {"openingHours": "08:00-18:00"},
                640,
            ),
        ),
    ),
    DestinationSeed(
        name="Galle Fort",
        gn_identifier="3139225",
        latitude=6.0269,
        longitude=80.2170,
        categories=("HISTORICAL_MONUMENT", "CULTURAL_HERITAGE", "URBAN_ATTRACTION"),
        overview=(
            "The walled old town of Galle, first built by the Portuguese and fortified by the Dutch, "
            "packed with ramparts, boutiques and cafes."
        ),
        facts={
            "history": "Portuguese fort (1588), expanded by the Dutch East India Company from 1649.",
            "significance": "UNESCO World Heritage Site; the largest European-built fortress in Asia.",
            "visitor_experience": "Walk the ramparts at sunset, explore lanes, museums and the lighthouse.",
            "tips_and_essentials": "Wear hats, carry water, and watch the surf on the western rampart.",
            "practical_information": "Free to enter the fort; paid entry for maritime museum and lighthouse.",
            "highlights_and_experiences": "Ramparts walk, Galle Lighthouse, Dutch Reformed Church, boutique shopping.",
        },
        image_urls=(_image("galle-fort"), _image("galle-lighthouse")),
        source_urls=("https://en.wikipedia.org/wiki/Galle_Fort",),
        facilities=(
            FacilitySeed(
                "Amangalla Hotel",
                6.0275,
                80.2175,
                ("ACCOMMODATION_FACILITIES",),
                "Restored Dutch colonial hotel inside the fort walls.",
                {"rooms": 31},
                160,
            ),
            FacilitySeed(
                "Galle Fort Cafe",
                6.0262,
                80.2165,
                ("FOOD_BEVERAGE_FACILITIES",),
                "Courtyard cafe serving breakfast and ice cream.",
                {"openingHours": "08:00-22:00"},
                130,
            ),
            FacilitySeed(
                "Galle Fort Car Park",
                6.0285,
                80.2185,
                ("PARKING_FACILITIES",),
                "Car park just outside the old gate.",
                {"capacity": "60 vehicles"},
                260,
            ),
            FacilitySeed(
                "Galle Fort Souvenir Shop",
                6.0268,
                80.2168,
                ("SOUVENIR_RETAIL",),
                "Masks, tea and postcards in a restored Dutch house.",
                {"openingHours": "09:00-19:00"},
                70,
            ),
        ),
    ),
    DestinationSeed(
        name="Isurumuniya Temple",
        gn_identifier="7115180",
        latitude=8.3350,
        longitude=80.3900,
        categories=("HISTORICAL_MONUMENT", "RELIGIOUS_SITE"),
        overview=(
            "A rock temple in Anuradhapura dating to the 3rd century BCE, known for its water "
            "pond, elephant carvings and the Isurumuniya Lovers relief."
        ),
        facts={
            "history": "Built by King Devanampiya Tissa; the Lovers carving dates to the 8th century.",
            "significance": "Part of the sacred city of Anuradhapura (UNESCO World Heritage Site).",
            "visitor_experience": "Short visit with carved rock faces, a tank and a small museum.",
            "tips_and_essentials": "Remove shoes at the temple, cover shoulders and knees, avoid feeding monkeys.",
            "practical_information": "Ticket valid for the wider Anuradhapura sacred city; 1 hour at this site.",
            "highlights_and_experiences": "Isurumuniya Lovers carving, rock elephant, pond, sunset at the tank.",
        },
        image_urls=(_image("isurumuniya"),),
        source_urls=("https://en.wikipedia.org/wiki/Isurumuniya",),
        facilities=(
            FacilitySeed(
                "Isurumuniya Car Park",
                8.3344,
                80.3895,
                ("PARKING_FACILITIES",),
                "Small car park opposite the temple entrance.",
                {"capacity": "30 vehicles"},
                80,
            ),
            FacilitySeed(
                "Anuradhapura Rest House",
                8.3358,
                80.3912,
                ("ACCOMMODATION_FACILITIES", "FOOD_BEVERAGE_FACILITIES"),
                "Guesthouse and restaurant near the sacred city.",
                {"rooms": 18, "openingHours": "07:00-22:00"},
                260,
            ),
            FacilitySeed(
                "Anuradhapura ATM",
                8.3348,
                80.3905,
                ("ATM_BANKING",),
                "ATM next to the temple ticket office.",
                {"openingHours": "24 hours"},
                120,
            ),
        ),
    ),
    DestinationSeed(
        name="Gregory Lake",
        gn_identifier="2312065",
        latitude=6.9560,
        longitude=80.7770,
        categories=("LAKE_RESERVOIR", "URBAN_ATTRACTION", "NATURE_EXPLORATION"),
        overview=(
            "A tree-lined reservoir in the centre of Nuwara Eliya with walking paths, pony rides "
            "and boating against the backdrop of tea-covered hills."
        ),
        facts={
            "history": "Built in 1873 under Governor William Gregory as a recreational lake.",
            "significance": "The social heart of Nuwara Eliya's old colonial town.",
            "visitor_experience": "Flat 2 km loop walk; paddle boats and family picnics on the bank.",
            "tips_and_essentials": "Bring a light jacket, the evenings get cold, and check boat-rental hours.",
            "practical_information": "Small entrance fee for the park area; parking along the western road.",
            "highlights_and_experiences": "Lake walk, boating, Victoria Park, Nuwara Eliya clubhouse.",
        },
        image_urls=(_image("gregory-lake"),),
        source_urls=("https://en.wikipedia.org/wiki/Gregory_Lake",),
        facilities=(
            FacilitySeed(
                "Gregory Lake Car Park",
                6.9552,
                80.7762,
                ("PARKING_FACILITIES",),
                "Roadside parking at the main lakeside gate.",
                {"capacity": "40 vehicles"},
                120,
            ),
            FacilitySeed(
                "Grand Hotel Nuwara Eliya",
                6.9575,
                80.7790,
                ("ACCOMMODATION_FACILITIES",),
                "Colonial hotel facing the lake gardens.",
                {"rooms": 75},
                380,
            ),
            FacilitySeed(
                "Gregory Lake Boating",
                6.9564,
                80.7778,
                ("VISITOR_INFORMATION",),
                "Boat rental and viewing deck on the eastern bank.",
                {"openingHours": "08:00-18:00", "capacity": "20 boats"},
                140,
            ),
            FacilitySeed(
                "Gregory Lake Public Restroom",
                6.9558,
                80.7768,
                ("PUBLIC_RESTROOM",),
                "Public toilets beside the walking path.",
                {"openingHours": "07:00-19:00"},
                110,
            ),
        ),
    ),
)


async def _category_ids(session: AsyncSession, codes: set[str]) -> dict[str, str]:
    rows = (
        await session.execute(
            text(f'SELECT code, id FROM "{SCHEMA}".categories WHERE code = ANY(:codes) AND is_active'),
            {"codes": sorted(codes)},
        )
    ).all()
    found = {code: str(category_id) for code, category_id in rows}
    missing = codes - found.keys()
    if missing:
        raise RuntimeError(
            f"category codes not found/active: {sorted(missing)}. "
            "Run `uv run task upgrade` so the category seed migration is applied."
        )
    return found


async def _upsert_destination(session: AsyncSession, destination: DestinationSeed) -> str:
    description = {"overview": destination.overview, **destination.facts}
    row = (
        await session.execute(
            text(
                f'INSERT INTO "{SCHEMA}".destinations '
                "(id, name, name_key, gn_identifier, latitude, longitude, description, status, "
                " youtube_urls, image_urls, created_at, updated_at, version) "
                "VALUES (:id, :name, :name_key, :gn, :lat, :lon, CAST(:description AS jsonb), 'approved', "
                " CAST(:youtube AS jsonb), CAST(:images AS jsonb), now(), now(), 1) "
                "ON CONFLICT (name_key, gn_identifier) DO UPDATE SET "
                " name = EXCLUDED.name, latitude = EXCLUDED.latitude, longitude = EXCLUDED.longitude, "
                " description = EXCLUDED.description, status = 'approved', "
                " youtube_urls = EXCLUDED.youtube_urls, image_urls = EXCLUDED.image_urls, updated_at = now() "
                "RETURNING id"
            ),
            {
                "id": uuid4(),
                "name": destination.name,
                "name_key": destination.name.casefold(),
                "gn": destination.gn_identifier,
                "lat": destination.latitude,
                "lon": destination.longitude,
                "description": json.dumps(description),
                "youtube": json.dumps(list(destination.youtube_urls)),
                "images": json.dumps(list(destination.image_urls)),
            },
        )
    ).scalar_one()
    return str(row)


async def _upsert_facility(session: AsyncSession, facility: FacilitySeed) -> str:
    details = {"summary": facility.summary, **facility.details}
    row = (
        await session.execute(
            text(
                f'INSERT INTO "{SCHEMA}".facilities '
                "(id, name, name_key, latitude, longitude, details, status, created_at, updated_at, version) "
                "VALUES (:id, :name, :name_key, :lat, :lon, CAST(:details AS jsonb), 'approved', now(), now(), 1) "
                "ON CONFLICT (name_key, latitude, longitude) DO UPDATE SET "
                " name = EXCLUDED.name, details = EXCLUDED.details, status = 'approved', updated_at = now() "
                "RETURNING id"
            ),
            {
                "id": uuid4(),
                "name": facility.name,
                "name_key": facility.name.casefold(),
                "lat": facility.latitude,
                "lon": facility.longitude,
                "details": json.dumps(details),
            },
        )
    ).scalar_one()
    return str(row)


async def _link_destination_category(session: AsyncSession, destination_id: str, category_id: str) -> None:
    await session.execute(
        text(
            f'INSERT INTO "{SCHEMA}".destination_categories (destination_id, category_id) '
            "VALUES (:destination, :category) ON CONFLICT DO NOTHING"
        ),
        {"destination": destination_id, "category": category_id},
    )


async def _link_facility_category(session: AsyncSession, facility_id: str, category_id: str) -> None:
    await session.execute(
        text(
            f'INSERT INTO "{SCHEMA}".facility_categories (facility_id, category_id) '
            "VALUES (:facility, :category) ON CONFLICT DO NOTHING"
        ),
        {"facility": facility_id, "category": category_id},
    )


async def _link_destination_facility(
    session: AsyncSession, destination_id: str, facility: FacilitySeed, facility_id: str
) -> None:
    await session.execute(
        text(
            f'INSERT INTO "{SCHEMA}".destination_facilities '
            "(destination_id, facility_id, distance_meters, distance_type) "
            "VALUES (:destination, :facility, :distance, :distance_type) "
            "ON CONFLICT (destination_id, facility_id) DO UPDATE SET "
            " distance_meters = EXCLUDED.distance_meters, distance_type = EXCLUDED.distance_type"
        ),
        {
            "destination": destination_id,
            "facility": facility_id,
            "distance": facility.distance_meters,
            "distance_type": facility.distance_type,
        },
    )


async def _upsert_source_reference(
    session: AsyncSession, *, url: str, destination_id: str | None = None, facility_id: str | None = None
) -> None:
    await session.execute(
        text(
            f'INSERT INTO "{SCHEMA}".source_references '
            "(id, url, destination_id, facility_id, collected_at, verification_status, created_at, updated_at, version) "
            "VALUES (:id, :url, :destination, :facility, now(), 'unverified', now(), now(), 1) "
            "ON CONFLICT DO NOTHING"
        ),
        {
            "id": uuid4(),
            "url": url,
            "destination": destination_id,
            "facility": facility_id,
        },
    )


async def _seed(session: AsyncSession) -> tuple[int, int, int]:
    codes = {code for destination in DESTINATIONS for code in destination.categories}
    codes |= {
        code for destination in DESTINATIONS for facility in destination.facilities for code in facility.categories
    }
    category_ids = await _category_ids(session, codes)

    destination_count = 0
    facility_count = 0
    link_count = 0
    for destination in DESTINATIONS:
        destination_id = await _upsert_destination(session, destination)
        destination_count += 1

        for code in destination.categories:
            await _link_destination_category(session, destination_id, category_ids[code])
        for url in destination.source_urls:
            await _upsert_source_reference(session, url=url, destination_id=destination_id)

        for facility in destination.facilities:
            facility_id = await _upsert_facility(session, facility)
            facility_count += 1

            for code in facility.categories:
                await _link_facility_category(session, facility_id, category_ids[code])
            for url in facility.source_urls:
                await _upsert_source_reference(session, url=url, facility_id=facility_id)

            await _link_destination_facility(session, destination_id, facility, facility_id)
            link_count += 1

    return destination_count, facility_count, link_count


async def main() -> None:
    engine = create_async_engine(
        _database_url(),
        connect_args={"server_settings": {"search_path": SCHEMA, "timezone": "UTC"}},
    )
    try:
        async with AsyncSession(engine) as session:
            async with session.begin():
                destinations, facilities, links = await _seed(session)

            totals = (
                await session.execute(
                    text(
                        f"SELECT "
                        f'(SELECT count(*) FROM "{SCHEMA}".destinations), '
                        f'(SELECT count(*) FROM "{SCHEMA}".facilities), '
                        f'(SELECT count(*) FROM "{SCHEMA}".destination_facilities)'
                    )
                )
            ).one()

        print(
            f"Seeded {destinations} destinations, {facilities} facilities, {links} links "
            f"(database now has {totals[0]} destinations, {totals[1]} facilities, {totals[2]} links)."
        )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
