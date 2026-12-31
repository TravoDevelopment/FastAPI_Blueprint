"""Model registry for Alembic and tests: import every module's ORM models here."""

from app.db import Base
from app.modules.discovery.infrastructure.persistence.models import GnDivisionModel  # noqa: F401
from app.modules.scraping_jobs.infrastructure.persistence.models import (
    JobAttemptModel,  # noqa: F401
    ParentExecutionModel,  # noqa: F401
    ScheduleOccurrenceModel,  # noqa: F401
    ScrapingJobModel,  # noqa: F401
    ScrapingScheduleModel,  # noqa: F401
)
from app.modules.source_registry.infrastructure.messaging.outbox_model import OutboxEventModel  # noqa: F401
from app.modules.source_registry.infrastructure.persistence.models import (  # noqa: F401
    AcquisitionSourceModel,
    CategoryModel,
    DestinationFacilityModel,
    DestinationModel,
    FacilityModel,
    RegistryEmbeddingModel,
    SourceReferenceModel,
)

__all__ = ["Base"]
