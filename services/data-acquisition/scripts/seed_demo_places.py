"""Seed the existing demo destinations and facilities for local frontend/QA work.

Place discovery depends on LLM/web-search keys and upstream rate limits, so someone without a
working `LLM_API_KEY` (or who keeps hitting 429s) can run this instead and get the same rows that
already exist in a local `data_acquisition` database.

The dataset below mirrors the current demo rows exactly (same names, GN identifiers, coordinates,
descriptions, media, categories, statuses, links and source references). It does not invent new
places or facilities.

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
class SourceSeed:
    url: str
    verification_status: str = "unverified"


@dataclass(frozen=True)
class FacilitySeed:
    name: str
    latitude: float
    longitude: float
    categories: tuple[str, ...]
    details: dict[str, object]
    status: str = "pending"
    distance_meters: float = 400.0
    distance_type: str = "haversine"
    sources: tuple[SourceSeed, ...] = ()


@dataclass(frozen=True)
class DestinationSeed:
    name: str
    gn_identifier: str
    latitude: float
    longitude: float
    categories: tuple[str, ...]
    description: dict[str, str]
    status: str = "pending"
    image_urls: tuple[str, ...] = ()
    youtube_urls: tuple[str, ...] = ()
    sources: tuple[SourceSeed, ...] = ()
    facilities: tuple[FacilitySeed, ...] = field(default_factory=tuple)


DESTINATIONS: tuple[DestinationSeed, ...] = (
    DestinationSeed(
        name="Adam's Peak (Sri Pada)",
        gn_identifier="9112025",
        latitude=6.8096,
        longitude=80.4995,
        categories=(
            "CULTURAL_HERITAGE",
            "ECO_TOURISM",
            "HIKING_TREKKING",
            "MOUNTAIN_SCENIC",
            "NATURE_EXPLORATION",
            "RELIGIOUS_SITE",
        ),
        description={
            "history": "Ancient pilgrimage site for Buddhists, Hindus, Muslims, and Christians; "
            "documented since 4th century CE; modern trail infrastructure developed for "
            "annual pilgrimage season (December to May).",
            "overview": "Adam's Peak (Sri Pada) is a sacred conical mountain revered by multiple "
            "religions, famous for its summit footprint and sunrise pilgrimage; Type of "
            "Destination: Mountain Scenic, Religious Site; Core Identity: Sacred Peak of Sri "
            "Lanka.",
            "fun_facts": "The footprint is believed to be of Buddha, Shiva, Adam, or St. Thomas; the "
            "mountain casts a perfect triangular shadow at sunrise.",
            "significance": "National symbol of interfaith harmony; UNESCO tentative list; major "
            "pilgrimage destination attracting hundreds of thousands annually; "
            "biodiversity hotspot in surrounding Peak Wilderness Sanctuary.",
            "location_and_size": "Sri Lanka / Sabaragamuwa Province / Ratnapura District / Near "
            "Palabaddala village; Elevation 2,243 m, summit area small.",
            "visitor_experience": "Spiritual and physically demanding; steep stair climb of 5,000+ "
            "steps; cool misty atmosphere; diverse pilgrim crowds.",
            "tips_and_essentials": "Start climb at night for sunrise; wear warm layers and sturdy shoes; "
            "carry water and snacks; respect religious customs; avoid off-season "
            "due to leeches and rain.",
            "practical_information": "Access via Palabaddala or Nallathanniya trailheads; no entry fee "
            "but donations expected; pilgrimage season Dec-May; basic stalls on "
            "trail; guides recommended for first-timers.",
            "highlights_and_experiences": "Summit footprint shrine; sunrise view over cloud sea; night "
            "ascent during pilgrimage season; multiple trails including "
            "Palabaddala route.",
            "biodiversity_natural_features": "Montane cloud forest ecosystem; endemic species like Sri "
            "Lanka leopard, purple-faced langur; part of Peak "
            "Wilderness Sanctuary; seasonal pilgrimage impacts trail "
            "erosion.",
        },
        status="approved",
        image_urls=(
            "https://www.ceylonexpeditions.com/storage/760/sri-pada-adam-s-peak-sri-lanka.jpg",
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/a2/Sri_Pada.JPG/1280px-Sri_Pada.JPG?utm_source=en.wikipedia.org&utm_campaign=index&utm_content=thumbnail",
            "https://cdn.britannica.com/42/13642-050-1976C5E9/Adams-Peak-Sri-Lanka.jpg",
            "https://www.attractionsinsrilanka.com/wp-content/uploads/2020/07/Sripada-.jpg",
        ),
        youtube_urls=(
            "https://www.youtube.com/watch?v=4tAH9p1P0Jg",
            "https://www.youtube.com/watch?v=X32Ek1r9UkA",
            "https://www.youtube.com/watch?v=vl7f1mO7PLw",
        ),
        sources=(
            SourceSeed("https://trodly.com/sri-lanka/destination-6336/ratnapura", verification_status="pending"),
            SourceSeed(
                "https://www.facebook.com/groups/858531771724167/posts/2179562822954382", verification_status="pending"
            ),
            SourceSeed(
                "https://www.srilankaholidayvibes.com/destinations/sabaragamuwa/ratnapura/RATNAPURA",
                verification_status="pending",
            ),
        ),
    ),
    DestinationSeed(
        name="Ravana Ella Falls",
        gn_identifier="8136130",
        latitude=6.8667,
        longitude=81.05,
        categories=("ECO_TOURISM", "MOUNTAIN_SCENIC", "NATURE_EXPLORATION", "WATERFALL"),
        description={
            "history": "Associated with the epic Ramayana where King Ravana hid Princess Sita; developed "
            "as a tourist attraction in the 20th century with recent conservation efforts.",
            "overview": "Ravana Ella Falls is a 25-meter-high waterfall near Ella, tied to the Ramayana "
            "legend and set within the Ella Wildlife Sanctuary.",
            "fun_facts": "The waterfall's oval-shaped rock formation is said to resemble a cave where "
            "Sita was hidden; water flow varies dramatically between seasons.",
            "significance": "Cultural landmark linking Sri Lanka to Ramayana mythology; popular stop for "
            "tourists en route to Ella; part of Ella Wildlife Sanctuary.",
            "location_and_size": "Sri Lanka / Uva Province / Badulla District / Ella; approximately 25 "
            "meters high, located along the Ella-Wellawaya road.",
            "visitor_experience": "Serene and misty atmosphere; low physical demand for main view; "
            "moderate for accessing base; popular with families and pilgrims.",
            "tips_and_essentials": "Visit early morning to avoid crowds; wear non-slip shoes for wet "
            "rocks; carry raincoat during monsoon; respect religious "
            "significance.",
            "practical_information": "Accessible by road from Ella (2 km); no entry fee; open daily; "
            "limited parking; nearby tea shops; no ATMs at site.",
            "highlights_and_experiences": "Viewing the waterfall from the roadside or short walk; "
            "photography; swimming in the pool at base (caution advised).",
            "biodiversity_natural_features": "Tropical montane forest ecosystem; seasonal water flow "
            "peaks during monsoon; surrounding habitat for endemic "
            "birds and butterflies.",
        },
        status="approved",
        youtube_urls=(
            "https://www.youtube.com/watch?v=-iAHNjhY8Rg",
            "https://www.youtube.com/watch?v=ylAhD-njlRM",
            "https://www.youtube.com/watch?v=BSDwB0xgoQY",
        ),
        sources=(
            SourceSeed("https://ae.trip.com/moments/poi-ravana-ella-falls-18700685", verification_status="pending"),
            SourceSeed("https://srilankatravelpages.com/ella-sri-lanka", verification_status="pending"),
        ),
        facilities=(
            FacilitySeed(
                name="Ella Railway Station ATM",
                latitude=6.8667,
                longitude=81.05,
                categories=("ATM_BANKING",),
                details={"summary": "ATM installed at Ella Railway Station as part of station upgrade."},
                status="pending",
                distance_meters=0,
                distance_type="haversine",
                sources=(
                    SourceSeed("https://dream.railway.gov.lk/dreamdestination.pdf", verification_status="pending"),
                ),
            ),
            FacilitySeed(
                name="Ella Railway Station Bicycle Parking",
                latitude=6.8667,
                longitude=81.05,
                categories=("PARKING_FACILITIES",),
                details={"summary": "Provision of bicycle parking huts at Ella Railway Station."},
                status="pending",
                distance_meters=0,
                distance_type="haversine",
                sources=(
                    SourceSeed("https://dream.railway.gov.lk/dreamdestination.pdf", verification_status="pending"),
                ),
            ),
            FacilitySeed(
                name="Ella Railway Station Park & Ride Facility",
                latitude=6.8667,
                longitude=81.05,
                categories=("PARKING_FACILITIES",),
                details={"summary": "Establishment of a park & ride facility at Ella Railway Station."},
                status="pending",
                distance_meters=0,
                distance_type="haversine",
                sources=(
                    SourceSeed("https://dream.railway.gov.lk/dreamdestination.pdf", verification_status="pending"),
                ),
            ),
        ),
    ),
    DestinationSeed(
        name="Ravana Ella Temple and Cave",
        gn_identifier="8136130",
        latitude=6.8667,
        longitude=81.05,
        categories=(
            "CULTURAL_HERITAGE",
            "HIKING_TREKKING",
            "HISTORICAL_MONUMENT",
            "NATURE_EXPLORATION",
            "RELIGIOUS_SITE",
        ),
        description={
            "history": "Ancient cave believed to be used by King Ravana; Buddhist temple established "
            "later; archaeological excavations reveal prehistoric human occupation; modern "
            "pilgrimage site.",
            "overview": "Ravana Ella Temple and Cave is a Buddhist temple and archaeological site linked "
            "to the Ramayana, accessed via 600 stone steps.",
            "fun_facts": "The cave contains ancient petroglyphs; legend says Ravana used the cave as a "
            "hideout; the steps were built by devotees over centuries.",
            "significance": "Major religious and mythological site for Hindus and Buddhists; symbol of "
            "Sri Lanka's Ramayana heritage; archaeological importance for early human "
            "settlements.",
            "location_and_size": "Sri Lanka / Uva Province / Badulla District / Ella; cave situated "
            "above Ravana Falls, temple at base; steps climb approximately 200 "
            "meters elevation.",
            "visitor_experience": "Spiritual and adventurous; strenuous climb; cool, damp cave interior; "
            "sense of history; moderate crowds on weekends.",
            "tips_and_essentials": "Start early to avoid heat; carry torch for cave interior; remove "
            "shoes at temple; be prepared for steep, uneven steps; respect "
            "worshippers.",
            "practical_information": "Access from Ravana Falls parking; no entry fee; temple open "
            "daylight hours; wear modest clothing; bring water for climb; guide "
            "optional but informative.",
            "highlights_and_experiences": "Climbing 600 uneven stone steps to the cave; exploring the "
            "cave interior; worship at the temple; panoramic views of Ella "
            "valley.",
            "biodiversity_natural_features": "Montane forest surroundings; endemic flora; birdlife "
            "including Sri Lanka hanging parrot; seasonal water seepage "
            "in cave.",
        },
        status="pending",
        image_urls=(
            "https://cdn.lakpura.com/v/1600/c/f/9/5/5/ravana-cave-f955b092995d48f289165bbec44a4447.jpg",
            "https://nashaplaneta.net/asia/srilanka/images_ella/ella-ravana-cave2.jpg",
            "https://srilankatourravana.com/wp-content/uploads/2026/11/Inside-Ravana-Cave-in-Ella-Sri-Lanka.webp",
            "https://srilankatourravana.com/wp-content/uploads/2026/11/Ravana-Ella-Ancient-Temple-Near-Ravana-Cave.webp",
        ),
        youtube_urls=(
            "https://www.youtube.com/watch?v=uc_7EgT_bp4",
            "https://www.youtube.com/watch?v=yoZNQEPR9JU",
            "https://www.youtube.com/watch?v=T73yBSEVpSM",
        ),
        sources=(
            SourceSeed("https://srilankatravelpages.com/ella-sri-lanka", verification_status="pending"),
            SourceSeed(
                "https://www.alltrails.com/trail/sri-lanka/badulla/rawanna-ella-temple-and-rawana-ella-cave-loop",
                verification_status="pending",
            ),
        ),
    ),
    DestinationSeed(
        name="Ella Wildlife Sanctuary",
        gn_identifier="8136130",
        latitude=6.8667,
        longitude=81.05,
        categories=("ECO_TOURISM", "NATURE_EXPLORATION", "WILDLIFE_SAFARI"),
        description={
            "history": "Designated as a sanctuary in 1938; expanded to protect watershed and "
            "biodiversity; part of Central Highlands conservation efforts.",
            "overview": "Ella Wildlife Sanctuary protects montane forest habitats around Ella, "
            "encompassing waterfalls, caves, and diverse wildlife.",
            "fun_facts": "The sanctuary is part of the Peak Wilderness Sanctuary complex; it's one of "
            "the few places where montane forest meets tea plantations.",
            "significance": "Critical for conserving Sri Lanka's montane ecosystems; protects endemic "
            "species; important watershed for surrounding communities.",
            "location_and_size": "Sri Lanka / Uva Province / Badulla District; surrounds Ella town and "
            "Ravana Falls; area approximately 1,000 hectares; elevation 1,000-1,500 "
            "meters.",
            "visitor_experience": "Tranquil and wild; low visitor numbers; requires guided hikes for "
            "deeper access; cool, misty conditions; immersive nature experience.",
            "tips_and_essentials": "Obtain permits from Department of Wildlife Conservation; wear "
            "camouflage clothing; carry binoculars; avoid loud noises; leech "
            "protection essential.",
            "practical_information": "Access via trails from Ella or Ravana Falls; permits required for "
            "extended treks; recommended to hire local guide; limited "
            "facilities inside sanctuary.",
            "highlights_and_experiences": "Birdwatching; guided nature walks; chance to see wildlife "
            "near Ravana Falls; photography of forest landscapes.",
            "biodiversity_natural_features": "Montane cloud forest, grasslands, streams; flagship "
            "species: Sri Lanka leopard (rare), sambar deer, "
            "purple-faced langur, endemic birds; seasonal flowering.",
        },
        status="pending",
        youtube_urls=(
            "https://www.youtube.com/watch?v=INc9dZY6a-A",
            "https://www.youtube.com/watch?v=JzA_rzrC9gU",
            "https://www.youtube.com/watch?v=JjBXkB2MH7c",
        ),
        sources=(
            SourceSeed("https://ae.trip.com/moments/poi-ravana-ella-falls-18700685", verification_status="pending"),
        ),
    ),
    DestinationSeed(
        name="Ella Town",
        gn_identifier="8136130",
        latitude=6.8667,
        longitude=81.05,
        categories=("CULTURAL_HERITAGE", "ECO_TOURISM", "HIKING_TREKKING", "MOUNTAIN_SCENIC", "NATURE_EXPLORATION"),
        description={
            "history": "Developed during British colonial era as a tea plantation center; became a "
            "tourist destination in late 20th century; retains colonial-era architecture.",
            "overview": "Ella is a picturesque hill station in the central highlands, renowned for its "
            "cool climate, tea plantations, and hiking trails.",
            "fun_facts": "The train journey from Kandy to Ella is considered one of the world's most "
            "scenic; Ella's name derives from 'waterfall' in Sinhala.",
            "significance": "Iconic Sri Lankan hill country destination; gateway to major attractions "
            "like Nine Arches Bridge, Little Adam's Peak; cultural melting pot.",
            "location_and_size": "Sri Lanka / Uva Province / Badulla District; approximately 200 km east "
            "of Colombo; elevation 1,041 meters; small town spread along a ridge.",
            "visitor_experience": "Relaxed, cool, and misty; moderate hiking opportunities; vibrant "
            "backpacker scene; stunning sunrise/sunset views; walkable town "
            "center.",
            "tips_and_essentials": "Book train tickets in advance; pack layers for temperature changes; "
            "carry leech socks for hikes; respect local customs at religious "
            "sites.",
            "practical_information": "Reachable by train (scenic route) or road; range of "
            "accommodations; ATMs, Wi-Fi, restaurants available; tuk-tuks for "
            "local transport.",
            "highlights_and_experiences": "Hiking to Little Adam's Peak and Ella Rock; visiting Nine "
            "Arches Bridge; tea factory tours; waterfall visits; scenic "
            "train ride.",
            "biodiversity_natural_features": "Montane cloud forests, tea estates, grasslands; endemic "
            "species like Sri Lanka white-eye; part of Central "
            "Highlands UNESCO World Heritage region.",
        },
        status="pending",
        image_urls=(
            "https://c8.alamy.com/comp/2N6RX4D/ravana-falls-rawana-falls-rawana-ella-ravana-ella-wildlife-sanctuary-badulla-bandarawela-sri-lanka-asia-2N6RX4D.jpg",
            "https://cdn.lakpura.com/v/1600/c/d/6/b/3/rawana-ella-d6b3583f090937d7b3fa0ab49704db9e.jpg",
            "https://c8.alamy.com/comp/EFD721/ravanarawana-waterfalls-near-town-of-town-of-ella-in-badulla-districtuva-EFD721.jpg",
            "https://cdn.lakpura.com/v/1600/c/8/5/a/b/rawana-ella-85ab63dc4d89d9e5d701d9e61e80b142.jpg",
        ),
        youtube_urls=(
            "https://www.youtube.com/watch?v=4-aic534yag",
            "https://www.youtube.com/watch?v=g2Ly686feBo",
            "https://www.youtube.com/watch?v=qBIANL_JaN0",
        ),
        sources=(
            SourceSeed("https://srilankatravelpages.com/ella-sri-lanka", verification_status="pending"),
            SourceSeed(
                "https://www.tusktravel.com/blog/hill-stations-to-visit-in-sri-lanka", verification_status="pending"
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
            f"category codes not found/active: {sorted(missing)}. Run the migrations so the category seed data exists."
        )
    return found


async def _upsert_destination(session: AsyncSession, destination: DestinationSeed) -> str:
    row = (
        await session.execute(
            text(
                f'INSERT INTO "{SCHEMA}".destinations '
                "(id, name, name_key, gn_identifier, latitude, longitude, description, status, "
                " youtube_urls, image_urls, created_at, updated_at, version) "
                "VALUES (:id, :name, :name_key, :gn, :lat, :lon, CAST(:description AS jsonb), :status, "
                " CAST(:youtube AS jsonb), CAST(:images AS jsonb), now(), now(), 1) "
                "ON CONFLICT (name_key, gn_identifier) DO UPDATE SET "
                " name = EXCLUDED.name, latitude = EXCLUDED.latitude, longitude = EXCLUDED.longitude, "
                " description = EXCLUDED.description, status = EXCLUDED.status, "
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
                "description": json.dumps(destination.description),
                "status": destination.status,
                "youtube": json.dumps(list(destination.youtube_urls)),
                "images": json.dumps(list(destination.image_urls)),
            },
        )
    ).scalar_one()
    return str(row)


async def _upsert_facility(session: AsyncSession, facility: FacilitySeed) -> str:
    row = (
        await session.execute(
            text(
                f'INSERT INTO "{SCHEMA}".facilities '
                "(id, name, name_key, latitude, longitude, details, status, created_at, updated_at, version) "
                "VALUES (:id, :name, :name_key, :lat, :lon, CAST(:details AS jsonb), :status, now(), now(), 1) "
                "ON CONFLICT (name_key, latitude, longitude) DO UPDATE SET "
                " name = EXCLUDED.name, details = EXCLUDED.details, status = EXCLUDED.status, updated_at = now() "
                "RETURNING id"
            ),
            {
                "id": uuid4(),
                "name": facility.name,
                "name_key": facility.name.casefold(),
                "lat": facility.latitude,
                "lon": facility.longitude,
                "details": json.dumps(facility.details),
                "status": facility.status,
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
    session: AsyncSession, source: SourceSeed, *, destination_id: str | None = None, facility_id: str | None = None
) -> None:
    await session.execute(
        text(
            f'INSERT INTO "{SCHEMA}".source_references '
            "(id, url, destination_id, facility_id, collected_at, verification_status, created_at, updated_at, version) "
            "VALUES (:id, :url, :destination, :facility, now(), :verification_status, now(), now(), 1) "
            "ON CONFLICT DO NOTHING"
        ),
        {
            "id": uuid4(),
            "url": source.url,
            "destination": destination_id,
            "facility": facility_id,
            "verification_status": source.verification_status,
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
        for source in destination.sources:
            await _upsert_source_reference(session, source, destination_id=destination_id)

        for facility in destination.facilities:
            facility_id = await _upsert_facility(session, facility)
            facility_count += 1

            for code in facility.categories:
                await _link_facility_category(session, facility_id, category_ids[code])
            for source in facility.sources:
                await _upsert_source_reference(session, source, facility_id=facility_id)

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
