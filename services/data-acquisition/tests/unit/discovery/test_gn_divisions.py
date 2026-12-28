from app.modules.discovery.application.ports import GnDivisionGroupSummary, GnDivisionRepository
from app.modules.discovery.application.use_cases import DiscoverDestinationsCommand, DiscoveryUseCases
from app.modules.discovery.domain.value_objects import Coordinates, DestinationCandidate, GNBoundary, GNSuggestion
from scripts.import_gn_divisions import assign_groups


class _FakeGnDivisionRepo(GnDivisionRepository):
    def __init__(self, groups: list[GnDivisionGroupSummary], boundary: GNBoundary | None = None) -> None:
        self._groups = groups
        self._boundary = boundary

    async def count_divisions(self) -> int:
        return sum(g.division_count for g in self._groups)

    async def list_groups(self) -> list[GnDivisionGroupSummary]:
        return self._groups

    async def search_divisions(self, query: str, *, limit: int = 15) -> list[GNSuggestion]:
        del query
        return [GNSuggestion(gn_identifier="498A", name="Makumbura North", dsd="Homagama", district="Colombo")][:limit]

    async def get_boundary_by_identifier(self, identifier: str) -> GNBoundary | None:
        del identifier
        return self._boundary


def test_assign_groups_sorts_and_balances_divisions() -> None:
    records = [
        {
            "gn_identifier": "3",
            "gnd_code": "",
            "new_gnd_code": "",
            "name": "C",
            "dsd": "D2",
            "district": "Matale",
            "geojson_geometry": "",
        },
        {
            "gn_identifier": "1",
            "gnd_code": "",
            "new_gnd_code": "",
            "name": "A",
            "dsd": "D1",
            "district": "Colombo",
            "geojson_geometry": "",
        },
        {
            "gn_identifier": "2",
            "gnd_code": "",
            "new_gnd_code": "",
            "name": "B",
            "dsd": "D1",
            "district": "Colombo",
            "geojson_geometry": "",
        },
    ]
    grouped = assign_groups(records, group_size=2)

    assert [r["gn_identifier"] for r in grouped] == ["1", "2", "3"]
    assert [(r["group_index"], r["group_name"]) for r in grouped] == [
        (1, "Group 001"),
        (1, "Group 001"),
        (2, "Group 002"),
    ]


async def test_discovery_use_cases_lists_gn_groups_and_uses_local_boundary() -> None:
    from unittest.mock import AsyncMock

    group = GnDivisionGroupSummary(
        group_index=1,
        group_name="Group 001",
        division_count=2,
        gn_identifiers=("498A", "498B"),
        sample_names=("Makumbura North", "Makumbura South"),
        districts=("Colombo",),
    )
    local_boundary = GNBoundary("498A", '{"type":"Polygon","coordinates":[]}', display_name="Makumbura North")
    repo = _FakeGnDivisionRepo([group], boundary=local_boundary)
    boundary_provider = AsyncMock()
    dest_provider = AsyncMock()
    dest_provider.search.return_value = [
        DestinationCandidate(
            name="Test Place",
            coordinates=Coordinates(6.85, 79.95),
            category_codes=("HIKING_TREKKING",),
            description={"overview": "Nice place"},
            source_urls=("https://example.org/place",),
        )
    ]
    geography = AsyncMock()
    geography.contains = lambda _b, _c: True

    use_cases = DiscoveryUseCases(
        boundary_provider=boundary_provider,
        destination_provider=dest_provider,
        facility_provider=AsyncMock(),
        geography=geography,
        gn_division_repository=repo,
    )

    groups, total = await use_cases.list_gn_division_groups()
    assert groups == [group]
    assert total == 2

    suggestions = await use_cases.search_gn_divisions("Makumbura")
    assert len(suggestions) == 1
    boundary_provider.search_divisions.assert_not_awaited()

    result = await use_cases.discover_destinations(DiscoverDestinationsCommand("498A"))
    assert len(result.candidates) == 1
    boundary_provider.get_boundary.assert_not_awaited()
