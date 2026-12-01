from dependency_injector import containers, providers

from app.core.config import config
from app.modules.discovery.application.use_cases import DiscoveryUseCases
from app.modules.discovery.infrastructure.groq_search_provider import (
    GroqDestinationSearchProvider,
    GroqFacilitySearchProvider,
)
from app.modules.discovery.infrastructure.shapely_geographic_validator import ShapelyGeographicValidator
from app.modules.discovery.infrastructure.survey_gn_boundary_provider import SurveyGNBoundaryProvider


class DiscoveryContainer(containers.DeclarativeContainer):
    boundary_provider = providers.Factory(
        SurveyGNBoundaryProvider,
        boundary_url=config.GN_BOUNDARY_URL,
        timeout_seconds=config.GN_BOUNDARY_TIMEOUT_SECONDS,
    )
    destination_provider = providers.Factory(
        GroqDestinationSearchProvider,
        api_key=config.GROQ_API_KEY,
        base_url=config.GROQ_BASE_URL,
        model=config.GROQ_MODEL,
        timeout_seconds=config.GROQ_TIMEOUT_SECONDS,
    )
    facility_provider = providers.Factory(
        GroqFacilitySearchProvider,
        api_key=config.GROQ_API_KEY,
        base_url=config.GROQ_BASE_URL,
        model=config.GROQ_MODEL,
        timeout_seconds=config.GROQ_TIMEOUT_SECONDS,
    )
    geography = providers.Factory(ShapelyGeographicValidator)

    # Used by router.py as Provide["discovery.use_cases"]
    use_cases = providers.Factory(
        DiscoveryUseCases,
        boundary_provider=boundary_provider,
        destination_provider=destination_provider,
        facility_provider=facility_provider,
        geography=geography,
    )
