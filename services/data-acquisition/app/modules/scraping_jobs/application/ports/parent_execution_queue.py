"""Port for handing a parent execution to the background worker."""

from abc import ABC, abstractmethod
from uuid import UUID


class ParentExecutionQueue(ABC):
    """Asks the worker to execute a parent execution without blocking the caller."""

    @abstractmethod
    def enqueue_after_commit(self, parent_execution_id: UUID) -> None:
        """Queues the parent execution once the current transaction has committed."""

    @abstractmethod
    async def enqueue(self, parent_execution_id: UUID) -> None:
        """Queues the parent execution for the worker (called after commit)."""
