from dependency_injector import containers, providers
from platform_kit.database import Database

from app.core.config import config
from app.modules.discovery.application.use_cases import DiscoveryUseCases
from app.modules.discovery.infrastructure.google_place_media_provider import GooglePlaceMediaProvider
from app.modules.discovery.infrastructure.llm_search_provider import (
    LLMDestinationSearchProvider,
    LLMFacilitySearchProvider,
)
from app.modules.discovery.infrastructure.persistence.sqlalchemy_gn_division_repository import (
    SqlAlchemyGnDivisionRepository,
)
from app.modules.discovery.infrastructure.shapely_geographic_validator import ShapelyGeographicValidator
from app.modules.discovery.infrastructure.source_registry_gateway import SourceRegistryGateway
from app.modules.discovery.infrastructure.survey_gn_boundary_provider import SurveyGNBoundaryProvider
from app.modules.source_registry.public import SourceRegistryUseCases


class DiscoveryContainer(containers.DeclarativeContainer):
    db = providers.Dependency(instance_of=Database)
    source_registry_use_cases = providers.Dependency(instance_of=SourceRegistryUseCases)

    gn_division_repository = providers.Factory(
        SqlAlchemyGnDivisionRepository,
        session=db.provided.scoped_session,
    )

    boundary_provider = providers.Factory(
        SurveyGNBoundaryProvider,
        boundary_url=config.GN_BOUNDARY_URL,
        timeout_seconds=config.GN_BOUNDARY_TIMEOUT_SECONDS,
    )
    destination_provider = providers.Factory(
        LLMDestinationSearchProvider,
        api_key=config.LLM_API_KEY,
        base_url=config.LLM_BASE_URL,
        model=config.LLM_MODEL,
        timeout_seconds=config.LLM_TIMEOUT_SECONDS,
        tavily_api_key=config.TAVILY_API_KEY,
        web_search_timeout_seconds=config.WEB_SEARCH_TIMEOUT_SECONDS,
    )
    facility_provider = providers.Factory(
        LLMFacilitySearchProvider,
        api_key=config.LLM_API_KEY,
        base_url=config.LLM_BASE_URL,
        model=config.LLM_MODEL,
        timeout_seconds=config.LLM_TIMEOUT_SECONDS,
        tavily_api_key=config.TAVILY_API_KEY,
        web_search_timeout_seconds=config.WEB_SEARCH_TIMEOUT_SECONDS,
    )
    geography = providers.Factory(ShapelyGeographicValidator)
    media_provider = providers.Factory(
        GooglePlaceMediaProvider,
        youtube_api_key=config.YOUTUBE_API_KEY,
        google_cse_api_key=config.GOOGLE_CSE_API_KEY,
        google_cse_id=config.GOOGLE_CSE_ID,
        tavily_api_key=config.TAVILY_API_KEY,
        timeout_seconds=config.MEDIA_SEARCH_TIMEOUT_SECONDS,
    )
    registry_gateway = providers.Factory(SourceRegistryGateway, source_registry=source_registry_use_cases)

    # Used by router.py as Provide["discovery.use_cases"]
    use_cases = providers.Factory(
        DiscoveryUseCases,
        boundary_provider=boundary_provider,
        destination_provider=destination_provider,
        facility_provider=facility_provider,
        geography=geography,
        registry_gateway=registry_gateway,
        media_provider=media_provider,
        gn_division_repository=gn_division_repository,
    )
