"""Read adapter for the scraping-jobs discovery snapshot."""

from collections.abc import Sequence

from app.modules.scraping_jobs.application.ports import DiscoverySnapshotRepository
from app.modules.scraping_jobs.domain.entities import DiscoverySnapshotItem
from app.modules.source_registry.public import SourceRegistryUseCases


class SqlAlchemyDiscoverySnapshotRepository(DiscoverySnapshotRepository):
    """Reads every destination crossed with every active facility-type category."""

    def __init__(self, source_registry: SourceRegistryUseCases) -> None:
        self.source_registry = source_registry

    async def get_discovery_snapshot(
        self,
        *,
        gn_identifiers: Sequence[str] | None = None,
    ) -> Sequence[DiscoverySnapshotItem]:
        records = await self.source_registry.list_facility_category_snapshot(gn_identifiers=gn_identifiers)
        return [
            DiscoverySnapshotItem(
                destination_id=record.destination_id,
                place_name=record.destination_name,
                latitude=record.latitude,
                longitude=record.longitude,
                category_id=record.facility_category_id,
                category_code=record.category_code,
                facility_category_name=record.facility_category_name,
            )
            for record in records
        ]
