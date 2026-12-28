"""
PUBLIC API of the source_registry module: the ONLY file other modules of this service may import from.

Re-exports only, no logic. Another module that needs source_registry imports `SourceRegistryUseCases`
from here, never from application/ or infrastructure/. Other SERVICES never import this code: they
call `/v1/sources` over HTTP.
"""

from app.modules.source_registry.application.ports import FacilityCategorySnapshotRecord
from app.modules.source_registry.application.use_cases import (
    AddSourceReferenceCommand,
    CreateCategoryCommand,
    LinkFacilityCommand,
    RegisterDestinationCommand,
    RegisterFacilityCommand,
    RegisterSourceCommand,
    SourceRegistryUseCases,
    UpdateSourceCommand,
)
from app.modules.source_registry.domain.entities import (
    AcquisitionSource,
    Category,
    Destination,
    DestinationFacility,
    Facility,
    SourceReference,
)
from app.modules.source_registry.domain.exceptions import (
    DuplicateRegistryRecord,
    InvalidCategoryAssignment,
    InvalidFacilityLink,
)
from app.modules.source_registry.domain.value_objects import CategoryType

__all__ = [
    "AcquisitionSource",
    "AddSourceReferenceCommand",
    "Category",
    "CategoryType",
    "CreateCategoryCommand",
    "Destination",
    "DestinationFacility",
    "DuplicateRegistryRecord",
    "Facility",
    "FacilityCategorySnapshotRecord",
    "InvalidCategoryAssignment",
    "InvalidFacilityLink",
    "LinkFacilityCommand",
    "RegisterDestinationCommand",
    "RegisterFacilityCommand",
    "RegisterSourceCommand",
    "SourceReference",
    "SourceRegistryUseCases",
    "UpdateSourceCommand",
]
