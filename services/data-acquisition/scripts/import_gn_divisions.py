"""Import all Sri Lanka GN divisions from GN_BOUNDARY_URL (or a GeoJSON file) and assign balanced groups.

Usage (from services/data-acquisition/):
    uv run python scripts/import_gn_divisions.py --group-size 100
    uv run python scripts/import_gn_divisions.py --source-file ./gn_divisions.geojson --group-size 100
"""

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import config
from app.modules.discovery.infrastructure.persistence.models import GnDivisionModel

_PAGE_SIZE = 1000
_UPSERT_BATCH = 500


def _extract_record(feature: dict[str, Any]) -> dict[str, str] | None:
    props = feature.get("properties")
    if not isinstance(props, dict):
        props = feature.get("attributes")
    if not isinstance(props, dict):
        return None

    admin_code = str(props.get("ADMIN_CODE") or "").strip()
    gnd_no = str(props.get("GND_NO") or "").strip()
    gnd_code = str(props.get("GND_C") or "").strip()
    new_gnd_code = str(props.get("New_GND_Code") or "").strip()
    name = str(props.get("GND_N") or "").strip()
    # ADMIN_CODE is the nationally unique 7-digit code; GND_NO and GND_C repeat across DSDs.
    gn_identifier = admin_code or new_gnd_code or gnd_no or gnd_code or name
    if not gn_identifier:
        return None

    geometry = feature.get("geometry")
    geojson_geometry = json.dumps(geometry) if isinstance(geometry, dict) else ""
    return {
        "gn_identifier": gn_identifier,
        "gnd_code": gnd_code,
        "new_gnd_code": new_gnd_code,
        "name": name or gn_identifier,
        "dsd": str(props.get("DSD_N") or "").strip(),
        "district": str(props.get("DISTRICT_N") or "").strip(),
        "geojson_geometry": geojson_geometry,
    }


async def _fetch_from_arcgis(boundary_url: str) -> list[dict[str, str]]:
    url = f"{boundary_url.rstrip('/')}/query"
    records_by_id: dict[str, dict[str, str]] = {}
    offset = 0

    async with httpx.AsyncClient(
        timeout=max(config.GN_BOUNDARY_TIMEOUT_SECONDS, 60.0),
        headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
    ) as client:
        while True:
            params = {
                "where": "1=1",
                "outFields": "OBJECTID_1,ADMIN_CODE,GND_N,GND_NO,GND_C,New_GND_Code,DSD_N,DISTRICT_N",
                "outSR": "4326",
                "f": "geojson",
                "resultOffset": str(offset),
                "resultRecordCount": str(_PAGE_SIZE),
                "orderByFields": "OBJECTID_1",
            }
            response = await client.get(url, params=params)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or "error" in payload:
                raise RuntimeError(f"ArcGIS query error at offset {offset}: {payload}")

            features = payload.get("features")
            if not isinstance(features, list) or not features:
                break

            for feature in features:
                if isinstance(feature, dict):
                    rec = _extract_record(feature)
                    if rec is not None:
                        records_by_id[rec["gn_identifier"]] = rec

            print(f"Fetched offset={offset}, page={len(features)}, unique={len(records_by_id)}")
            if len(features) < _PAGE_SIZE and not payload.get("exceededTransferLimit"):
                break
            offset += len(features)

    return list(records_by_id.values())


def _load_from_file(path: Path) -> list[dict[str, str]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    features = payload.get("features") if isinstance(payload, dict) else None
    if not isinstance(features, list):
        raise ValueError("Source GeoJSON must contain a 'features' array")

    records_by_id: dict[str, dict[str, str]] = {}
    for feature in features:
        if isinstance(feature, dict):
            rec = _extract_record(feature)
            if rec is not None:
                records_by_id[rec["gn_identifier"]] = rec
    return list(records_by_id.values())


def assign_groups(records: list[dict[str, str]], *, group_size: int) -> list[dict[str, Any]]:
    """Sort divisions deterministically and assign 1-based balanced groups."""
    ordered = sorted(
        records,
        key=lambda r: (r["district"].casefold(), r["dsd"].casefold(), r["name"].casefold(), r["gn_identifier"]),
    )
    grouped: list[dict[str, Any]] = []
    for idx, rec in enumerate(ordered):
        group_index = (idx // group_size) + 1
        grouped.append(
            {
                "id": uuid4(),
                **rec,
                "group_index": group_index,
                "group_name": f"Group {group_index:03d}",
            }
        )
    return grouped


async def _upsert_records(records: list[dict[str, Any]]) -> None:
    engine = create_async_engine(config.database_url)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as session:
            for start in range(0, len(records), _UPSERT_BATCH):
                batch = records[start : start + _UPSERT_BATCH]
                stmt = insert(GnDivisionModel).values(batch)
                stmt = stmt.on_conflict_do_update(
                    index_elements=["gn_identifier"],
                    set_={
                        "gnd_code": stmt.excluded.gnd_code,
                        "new_gnd_code": stmt.excluded.new_gnd_code,
                        "name": stmt.excluded.name,
                        "dsd": stmt.excluded.dsd,
                        "district": stmt.excluded.district,
                        "group_index": stmt.excluded.group_index,
                        "group_name": stmt.excluded.group_name,
                        "geojson_geometry": stmt.excluded.geojson_geometry,
                    },
                )
                await session.execute(stmt)
            await session.commit()
    finally:
        await engine.dispose()


async def main() -> None:
    parser = argparse.ArgumentParser(description="Import and group all Sri Lanka GN divisions.")
    parser.add_argument("--group-size", type=int, default=100, help="Number of GN divisions per group (default: 100).")
    parser.add_argument("--source-file", type=Path, default=None, help="Optional local GeoJSON FeatureCollection file.")
    args = parser.parse_args()
    if args.group_size < 1:
        raise SystemExit("--group-size must be >= 1")

    if args.source_file is not None:
        raw = _load_from_file(args.source_file)
    else:
        if not config.GN_BOUNDARY_URL:
            raise SystemExit("GN_BOUNDARY_URL is not configured in .env")
        raw = await _fetch_from_arcgis(config.GN_BOUNDARY_URL)

    grouped = assign_groups(raw, group_size=args.group_size)
    await _upsert_records(grouped)
    total_groups = grouped[-1]["group_index"] if grouped else 0
    print(f"Upserted {len(grouped)} GN divisions into {total_groups} groups (size={args.group_size}).")


if __name__ == "__main__":
    asyncio.run(main())
