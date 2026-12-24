"""
ADAPTER: the `SearchRepository` port implemented with SQLAlchemy.

Its only job is translation: entity -> table row when saving, table row -> entity when loading. No
business rules here, and no commit: the request commits when the response is successful.
"""

from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.search.application.ports import SearchPage, SearchRepository
from app.modules.search.domain.entities import Search
from app.modules.search.domain.exceptions import SearchCodeTaken, SearchNotFound
from app.modules.search.domain.value_objects import SearchCode, SearchName, SearchStatus
from app.modules.search.infrastructure.persistence.models import SearchModel


class SqlAlchemySearchRepository(SearchRepository):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, search: Search) -> None:
        row = SearchModel(
            id=search.id,
            name=search.name.value,
            code=search.code.value,
            status=search.status.value,
            version=1,
        )
        self.session.add(row)
        await self._flush(search.code)
        search.created_at, search.updated_at = row.created_at, row.updated_at

    async def get(self, search_id: UUID) -> Search:
        row = await self.session.get(SearchModel, search_id, populate_existing=True)
        if row is None:
            raise SearchNotFound()
        return self._to_entity(row)

    async def list(self, *, status: SearchStatus | None, offset: int, limit: int) -> SearchPage:
        conditions = [] if status is None else [SearchModel.status == status.value]
        total = await self.session.scalar(select(func.count()).select_from(SearchModel).where(*conditions))
        rows = await self.session.scalars(
            select(SearchModel)
            .where(*conditions)
            .order_by(SearchModel.name, SearchModel.id)
            .offset(offset)
            .limit(limit)
        )
        return SearchPage(items=[self._to_entity(row) for row in rows], total=total or 0)

    async def update(self, search: Search) -> None:
        row = await self.session.get(SearchModel, search.id)
        if row is None:
            raise SearchNotFound()
        row.name, row.code, row.status = search.name.value, search.code.value, search.status.value
        row.version += 1
        await self._flush(search.code)
        search.updated_at = row.updated_at

    async def delete(self, search_id: UUID) -> None:
        result = await self.session.execute(delete(SearchModel).where(SearchModel.id == search_id))
        if result.rowcount == 0:  # type: ignore[attr-defined]
            raise SearchNotFound()

    async def code_exists(self, code: SearchCode, *, except_id: UUID | None = None) -> bool:
        query = select(SearchModel.id).where(SearchModel.code == code.value)
        if except_id is not None:
            query = query.where(SearchModel.id != except_id)
        return await self.session.scalar(query.limit(1)) is not None

    async def _flush(self, code: SearchCode) -> None:
        """Sends the SQL now. If two requests save the same code at once, the unique index wins -> 409."""
        try:
            await self.session.flush()
        except IntegrityError as e:
            raise SearchCodeTaken(f"Code {code.value} is already used") from e

    @staticmethod
    def _to_entity(row: SearchModel) -> Search:
        """Table row -> entity (value objects are rebuilt, so loaded data is checked too)."""
        return Search(
            id=row.id,
            name=SearchName(row.name),
            code=SearchCode(row.code),
            status=SearchStatus(row.status),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
