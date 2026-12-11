from collections import defaultdict

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.discovery.application.ports.gn_division_repository import (
    GnDivisionGroupSummary,
    GnDivisionRepository,
)
from app.modules.discovery.domain.value_objects import GNBoundary, GNSuggestion
from app.modules.discovery.infrastructure.persistence.models import GnDivisionModel


class SqlAlchemyGnDivisionRepository(GnDivisionRepository):
    """Read-side SQLAlchemy repository for persisted Sri Lanka GN divisions and groups."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def count_divisions(self) -> int:
        count = await self.session.scalar(select(func.count()).select_from(GnDivisionModel))
        return int(count or 0)

    async def list_groups(self) -> list[GnDivisionGroupSummary]:
        rows = (
            await self.session.execute(
                select(
                    GnDivisionModel.group_index,
                    GnDivisionModel.group_name,
                    GnDivisionModel.gn_identifier,
                    GnDivisionModel.name,
                    GnDivisionModel.district,
                ).order_by(GnDivisionModel.group_index.asc(), GnDivisionModel.name.asc())
            )
        ).all()

        grouped: dict[int, list[tuple[str, str, str, str]]] = defaultdict(list)
        group_names: dict[int, str] = {}
        for group_index, group_name, gn_id, name, district in rows:
            grouped[group_index].append((gn_id, name, district, group_name))
            if group_index not in group_names:
                group_names[group_index] = group_name or f"Group {group_index:03d}"

        summaries: list[GnDivisionGroupSummary] = []
        for group_index in sorted(grouped):
            items = grouped[group_index]
            districts = tuple(dict.fromkeys(d for _, _, d, _ in items if d))
            summaries.append(
                GnDivisionGroupSummary(
                    group_index=group_index,
                    group_name=group_names[group_index],
                    division_count=len(items),
                    gn_identifiers=tuple(gn_id for gn_id, _, _, _ in items),
                    sample_names=tuple(name for _, name, _, _ in items[:5]),
                    districts=districts,
                )
            )
        return summaries

    async def search_divisions(self, query: str, *, limit: int = 15) -> list[GNSuggestion]:
        needle = f"%{query.strip()}%"
        rows = (
            await self.session.scalars(
                select(GnDivisionModel)
                .where(
                    or_(
                        GnDivisionModel.name.ilike(needle),
                        GnDivisionModel.gn_identifier.ilike(needle),
                        GnDivisionModel.gnd_code.ilike(needle),
                        GnDivisionModel.new_gnd_code.ilike(needle),
                    )
                )
                .order_by(GnDivisionModel.name.asc())
                .limit(limit)
            )
        ).all()
        return [
            GNSuggestion(
                gn_identifier=row.gn_identifier,
                name=row.name,
                dsd=row.dsd,
                district=row.district,
            )
            for row in rows
        ]

    async def get_boundary_by_identifier(self, identifier: str) -> GNBoundary | None:
        key = identifier.strip()
        if not key:
            return None
        row = await self.session.scalar(
            select(GnDivisionModel)
            .where(
                or_(
                    GnDivisionModel.gn_identifier == key,
                    GnDivisionModel.gnd_code == key,
                    GnDivisionModel.new_gnd_code == key,
                    GnDivisionModel.name == key,
                )
            )
            .limit(1)
        )
        if row is None or not row.geojson_geometry:
            return None
        display_parts = [p for p in (row.name, row.dsd, row.district) if p]
        return GNBoundary(
            identifier=identifier,
            geojson_geometry=row.geojson_geometry,
            display_name=", ".join(display_parts),
        )
