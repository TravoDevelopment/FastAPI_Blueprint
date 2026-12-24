"""
PUBLIC API of the search module: the ONLY file other modules of this service may import from.

Re-exports only, no logic. Another module that needs search imports `SearchUseCases`
from here, never from application/ or infrastructure/. Other SERVICES never import this code: they
call `/v1/search` over HTTP.
"""

from app.modules.search.application.use_cases import CreateSearchCommand, UpdateSearchCommand, SearchUseCases
from app.modules.search.domain.entities import Search
from app.modules.search.domain.value_objects import SearchStatus

__all__ = ["CreateSearchCommand", "UpdateSearchCommand", "Search", "SearchStatus", "SearchUseCases"]
