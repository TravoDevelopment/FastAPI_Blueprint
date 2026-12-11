"""HTTP endpoints for scraping-job scheduling and execution workflows."""

from typing import Annotated
from uuid import UUID

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Path, Response, status
from platform_kit.access import require_access
from platform_kit.http.pagination import PageInfo, Pagination

from app.core.security import rate_limit
from app.modules.scraping_jobs.application.use_cases import (
    CreateBulkScrapingSchedulesCommand,
    CreateScrapingScheduleCommand,
    FailScrapingJobCommand,
    ParentExecutionUseCases,
    RecordScrapingResultCommand,
    RunScrapingScheduleNow,
    ScrapingJobUseCases,
    ScrapingScheduleUseCases,
    StartParentExecutionCommand,
)
from app.modules.scraping_jobs.schemas import (
    AllParentExecutionsResponse,
    AllScheduleOccurrencesResponse,
    AllScrapingJobsResponse,
    AllScrapingSchedulesResponse,
    BulkScrapingSchedulesResponse,
    ClaimScheduleOccurrenceRequest,
    CreateBulkScrapingSchedulesRequest,
    CreatedScrapingJobsResponse,
    CreateScrapingScheduleRequest,
    FailScrapingJobRequest,
    JobAttemptResponse,
    ParentExecutionResponse,
    RecordScrapingResultRequest,
    ScheduleOccurrenceResponse,
    ScrapingJobAttemptsResponse,
    ScrapingJobList,
    ScrapingJobResponse,
    ScrapingScheduleResponse,
    StartParentExecutionRequest,
)

router = APIRouter(tags=["scraping-jobs"], dependencies=[require_access()])

READ_LIMIT = [rate_limit("200/minute")]
WRITE_LIMIT = [rate_limit("60/minute")]
JOB_USE_CASES = "scraping_jobs.use_cases"
SCHEDULE_USE_CASES = "scraping_jobs.scraping_schedule_use_cases"
PARENT_EXECUTION_USE_CASES = "scraping_jobs.parent_execution_use_cases"
RUN_NOW_USE_CASES = "scraping_jobs.run_schedule_now_use_cases"


@router.get(
    "/scraping-jobs/",
    response_model=AllScrapingJobsResponse,
    operation_id="listAllScrapingJobs",
    summary="List every scraping job",
    dependencies=READ_LIMIT,
)
@inject
async def list_all_scraping_jobs(
    use_cases: ScrapingJobUseCases = Depends(Provide[JOB_USE_CASES]),
) -> AllScrapingJobsResponse:
    jobs = await use_cases.list_all()
    items = [ScrapingJobResponse.from_entity(job) for job in jobs]
    return AllScrapingJobsResponse(items=items, total_count=len(items))


@router.get(
    "/scraping-jobs/{scraping_job_id}",
    response_model=ScrapingJobResponse,
    operation_id="getScrapingJob",
    summary="Get a scraping job",
    dependencies=READ_LIMIT,
)
@inject
async def get_scraping_job(
    scraping_job_id: Annotated[UUID, Path(description="Scraping job identifier")],
    use_cases: ScrapingJobUseCases = Depends(Provide[JOB_USE_CASES]),
) -> ScrapingJobResponse:
    return ScrapingJobResponse.from_entity(await use_cases.get(scraping_job_id))


@router.get(
    "/scraping-jobs/{scraping_job_id}/attempts",
    response_model=ScrapingJobAttemptsResponse,
    operation_id="listScrapingJobAttempts",
    summary="List attempts recorded for a scraping job",
    dependencies=READ_LIMIT,
)
@inject
async def list_scraping_job_attempts(
    scraping_job_id: Annotated[UUID, Path(description="Scraping job identifier")],
    use_cases: ScrapingJobUseCases = Depends(Provide[JOB_USE_CASES]),
) -> ScrapingJobAttemptsResponse:
    attempts = await use_cases.list_attempts(scraping_job_id)
    items = [JobAttemptResponse.from_entity(attempt) for attempt in attempts]
    return ScrapingJobAttemptsResponse(items=items, total_count=len(items))


@router.get(
    "/parent-executions/{parent_execution_id}/scraping-jobs",
    response_model=ScrapingJobList,
    operation_id="listScrapingJobsByParentExecution",
    summary="List child jobs for a parent execution",
    dependencies=READ_LIMIT,
)
@inject
async def list_scraping_jobs_by_parent_execution(
    parent_execution_id: Annotated[UUID, Path(description="Parent execution identifier")],
    page: Pagination,
    use_cases: ScrapingJobUseCases = Depends(Provide[JOB_USE_CASES]),
) -> ScrapingJobList:
    result = await use_cases.list_by_parent_page(
        parent_execution_id,
        offset=page.offset,
        limit=page.page_size,
    )
    return ScrapingJobList(
        items=[ScrapingJobResponse.from_entity(job) for job in result.items],
        page_info=PageInfo(page=page.page, page_size=page.page_size, total_count=result.total),
    )


@router.post(
    "/scraping-jobs/{scraping_job_id}:begin-scraping",
    response_model=ScrapingJobResponse,
    operation_id="beginScrapingJob",
    summary="Begin scraping a queued job after earlier sibling jobs finish",
    dependencies=WRITE_LIMIT,
)
@inject
async def begin_scraping_job(
    scraping_job_id: Annotated[UUID, Path(description="Scraping job identifier")],
    use_cases: ScrapingJobUseCases = Depends(Provide[JOB_USE_CASES]),
) -> ScrapingJobResponse:
    return ScrapingJobResponse.from_entity(await use_cases.begin_scraping(scraping_job_id))


@router.post(
    "/scraping-jobs/{scraping_job_id}:record-result",
    response_model=ScrapingJobResponse,
    operation_id="recordScrapingResult",
    summary="Record a scraping result reference",
    dependencies=WRITE_LIMIT,
)
@inject
async def record_scraping_result(
    scraping_job_id: Annotated[UUID, Path(description="Scraping job identifier")],
    body: RecordScrapingResultRequest,
    use_cases: ScrapingJobUseCases = Depends(Provide[JOB_USE_CASES]),
) -> ScrapingJobResponse:
    result = await use_cases.record_result(
        scraping_job_id,
        RecordScrapingResultCommand(result_reference=body.result_reference),
    )
    return ScrapingJobResponse.from_entity(result)


@router.post(
    "/scraping-jobs/{scraping_job_id}:begin-review-handoff",
    response_model=ScrapingJobResponse,
    operation_id="beginScrapingReviewHandoff",
    summary="Begin review handoff for a scraping result",
    dependencies=WRITE_LIMIT,
)
@inject
async def begin_scraping_review_handoff(
    scraping_job_id: Annotated[UUID, Path(description="Scraping job identifier")],
    use_cases: ScrapingJobUseCases = Depends(Provide[JOB_USE_CASES]),
) -> ScrapingJobResponse:
    return ScrapingJobResponse.from_entity(await use_cases.begin_review_handoff(scraping_job_id))


@router.post(
    "/scraping-jobs/{scraping_job_id}:accept-review-handoff",
    response_model=ScrapingJobResponse,
    operation_id="acceptScrapingReviewHandoff",
    summary="Accept the review handoff and complete a scraping job",
    dependencies=WRITE_LIMIT,
)
@inject
async def accept_scraping_review_handoff(
    scraping_job_id: Annotated[UUID, Path(description="Scraping job identifier")],
    use_cases: ScrapingJobUseCases = Depends(Provide[JOB_USE_CASES]),
) -> ScrapingJobResponse:
    return ScrapingJobResponse.from_entity(await use_cases.accept_review_handoff(scraping_job_id))


@router.post(
    "/scraping-jobs/{scraping_job_id}:fail",
    response_model=ScrapingJobResponse,
    operation_id="failScrapingJob",
    summary="Record a scraping job failure",
    dependencies=WRITE_LIMIT,
)
@inject
async def fail_scraping_job(
    scraping_job_id: Annotated[UUID, Path(description="Scraping job identifier")],
    body: FailScrapingJobRequest,
    use_cases: ScrapingJobUseCases = Depends(Provide[JOB_USE_CASES]),
) -> ScrapingJobResponse:
    result = await use_cases.fail(
        scraping_job_id,
        FailScrapingJobCommand(error_code=body.error_code, retryable=body.retryable),
    )
    return ScrapingJobResponse.from_entity(result)


@router.post(
    "/scraping-jobs/{scraping_job_id}:cancel",
    response_model=ScrapingJobResponse,
    operation_id="cancelScrapingJob",
    summary="Cancel a non-terminal scraping job",
    dependencies=WRITE_LIMIT,
)
@inject
async def cancel_scraping_job(
    scraping_job_id: Annotated[UUID, Path(description="Scraping job identifier")],
    use_cases: ScrapingJobUseCases = Depends(Provide[JOB_USE_CASES]),
) -> ScrapingJobResponse:
    return ScrapingJobResponse.from_entity(await use_cases.cancel(scraping_job_id))


@router.get(
    "/scraping-schedules/",
    response_model=AllScrapingSchedulesResponse,
    operation_id="listAllScrapingSchedules",
    summary="List every scraping schedule",
    dependencies=READ_LIMIT,
)
@inject
async def list_all_scraping_schedules(
    use_cases: ScrapingScheduleUseCases = Depends(Provide[SCHEDULE_USE_CASES]),
) -> AllScrapingSchedulesResponse:
    schedules = await use_cases.list_all()
    items = [ScrapingScheduleResponse.from_entity(schedule) for schedule in schedules]
    return AllScrapingSchedulesResponse(items=items, total_count=len(items))


@router.get(
    "/scraping-schedules/{schedule_id}",
    response_model=ScrapingScheduleResponse,
    operation_id="getScrapingSchedule",
    summary="Get a scraping schedule",
    dependencies=READ_LIMIT,
)
@inject
async def get_scraping_schedule(
    schedule_id: Annotated[UUID, Path(description="Scraping schedule identifier")],
    use_cases: ScrapingScheduleUseCases = Depends(Provide[SCHEDULE_USE_CASES]),
) -> ScrapingScheduleResponse:
    return ScrapingScheduleResponse.from_entity(await use_cases.get(schedule_id))


@router.post(
    "/scraping-schedules/",
    status_code=status.HTTP_201_CREATED,
    response_model=ScrapingScheduleResponse,
    operation_id="createScrapingSchedule",
    summary="Create a scraping schedule",
    dependencies=WRITE_LIMIT,
)
@inject
async def create_scraping_schedule(
    body: CreateScrapingScheduleRequest,
    use_cases: ScrapingScheduleUseCases = Depends(Provide[SCHEDULE_USE_CASES]),
) -> ScrapingScheduleResponse:
    schedule = await use_cases.create(
        CreateScrapingScheduleCommand(
            name=body.name,
            next_run_at=body.next_run_at,
            frequency=body.frequency,
            schedule_type=body.schedule_type,
            interval_days=body.interval_days,
            gn_identifiers=tuple(body.gn_identifiers),
        )
    )
    return ScrapingScheduleResponse.from_entity(schedule)


@router.post(
    "/scraping-schedules:bulk",
    status_code=status.HTTP_201_CREATED,
    response_model=BulkScrapingSchedulesResponse,
    operation_id="createBulkScrapingSchedules",
    summary="Create staggered scraping schedules for GN division groups",
    dependencies=WRITE_LIMIT,
)
@inject
async def create_bulk_scraping_schedules(
    body: CreateBulkScrapingSchedulesRequest,
    use_cases: ScrapingScheduleUseCases = Depends(Provide[SCHEDULE_USE_CASES]),
) -> BulkScrapingSchedulesResponse:
    schedules = await use_cases.create_bulk_for_groups(
        CreateBulkScrapingSchedulesCommand(
            name_prefix=body.name_prefix,
            next_run_at=body.next_run_at,
            frequency=body.frequency,
            schedule_type=body.schedule_type,
            interval_days=body.interval_days,
            group_indices=tuple(body.group_indices),
            enable_immediately=body.enable_immediately,
        )
    )
    items = [ScrapingScheduleResponse.from_entity(schedule) for schedule in schedules]
    return BulkScrapingSchedulesResponse(items=items, created_count=len(items))


@router.post(
    "/scraping-schedules/{schedule_id}:enable",
    response_model=ScrapingScheduleResponse,
    operation_id="enableScrapingSchedule",
    summary="Enable a scraping schedule",
    dependencies=WRITE_LIMIT,
)
@inject
async def enable_scraping_schedule(
    schedule_id: Annotated[UUID, Path(description="Scraping schedule identifier")],
    use_cases: ScrapingScheduleUseCases = Depends(Provide[SCHEDULE_USE_CASES]),
) -> ScrapingScheduleResponse:
    return ScrapingScheduleResponse.from_entity(await use_cases.enable(schedule_id))


@router.post(
    "/scraping-schedules/{schedule_id}:run-now",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=ParentExecutionResponse,
    operation_id="runScrapingScheduleNow",
    summary="Run a scraping schedule now asynchronously (admin)",
    dependencies=WRITE_LIMIT,
)
@inject
async def run_scraping_schedule_now(
    schedule_id: Annotated[UUID, Path(description="Scraping schedule identifier")],
    use_cases: RunScrapingScheduleNow = Depends(Provide[RUN_NOW_USE_CASES]),
) -> ParentExecutionResponse:
    return ParentExecutionResponse.from_entity(await use_cases.run(schedule_id))


@router.post(
    "/scraping-schedules/{schedule_id}:disable",
    response_model=ScrapingScheduleResponse,
    operation_id="disableScrapingSchedule",
    summary="Disable a scraping schedule",
    dependencies=WRITE_LIMIT,
)
@inject
async def disable_scraping_schedule(
    schedule_id: Annotated[UUID, Path(description="Scraping schedule identifier")],
    use_cases: ScrapingScheduleUseCases = Depends(Provide[SCHEDULE_USE_CASES]),
) -> ScrapingScheduleResponse:
    return ScrapingScheduleResponse.from_entity(await use_cases.disable(schedule_id))


@router.delete(
    "/scraping-schedules/{schedule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteScrapingSchedule",
    summary="Soft-delete a scraping schedule",
    dependencies=WRITE_LIMIT,
)
@inject
async def delete_scraping_schedule(
    schedule_id: Annotated[UUID, Path(description="Scraping schedule identifier")],
    use_cases: ScrapingScheduleUseCases = Depends(Provide[SCHEDULE_USE_CASES]),
) -> Response:
    await use_cases.delete(schedule_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/parent-executions/",
    response_model=AllParentExecutionsResponse,
    operation_id="listAllParentExecutions",
    summary="List every parent execution",
    dependencies=READ_LIMIT,
)
@inject
async def list_all_parent_executions(
    use_cases: ParentExecutionUseCases = Depends(Provide[PARENT_EXECUTION_USE_CASES]),
) -> AllParentExecutionsResponse:
    parents = await use_cases.list_all()
    items = [ParentExecutionResponse.from_entity(parent) for parent in parents]
    return AllParentExecutionsResponse(items=items, total_count=len(items))


@router.get(
    "/parent-executions/{parent_execution_id}",
    response_model=ParentExecutionResponse,
    operation_id="getParentExecution",
    summary="Get a parent execution",
    dependencies=READ_LIMIT,
)
@inject
async def get_parent_execution(
    parent_execution_id: Annotated[UUID, Path(description="Parent execution identifier")],
    use_cases: ParentExecutionUseCases = Depends(Provide[PARENT_EXECUTION_USE_CASES]),
) -> ParentExecutionResponse:
    return ParentExecutionResponse.from_entity(await use_cases.get(parent_execution_id))


@router.post(
    "/parent-executions/",
    status_code=status.HTTP_201_CREATED,
    response_model=ParentExecutionResponse,
    operation_id="startParentExecution",
    summary="Start a manual or scheduled parent execution",
    dependencies=WRITE_LIMIT,
)
@inject
async def start_parent_execution(
    body: StartParentExecutionRequest,
    use_cases: ParentExecutionUseCases = Depends(Provide[PARENT_EXECUTION_USE_CASES]),
) -> ParentExecutionResponse:
    parent = await use_cases.start(
        StartParentExecutionCommand(
            trigger_type=body.trigger_type,
            schedule_id=body.schedule_id,
            occurrence_id=body.occurrence_id,
            schedule_type=body.schedule_type,
            gn_identifiers=tuple(body.gn_identifiers),
        )
    )
    return ParentExecutionResponse.from_entity(parent)


@router.post(
    "/parent-executions/{parent_execution_id}/scraping-jobs",
    status_code=status.HTTP_201_CREATED,
    response_model=CreatedScrapingJobsResponse,
    operation_id="discoverAndCreateScrapingJobs",
    summary="Create child jobs from a database discovery snapshot",
    dependencies=WRITE_LIMIT,
)
@inject
async def discover_and_create_scraping_jobs(
    parent_execution_id: Annotated[UUID, Path(description="Parent execution identifier")],
    use_cases: ParentExecutionUseCases = Depends(Provide[PARENT_EXECUTION_USE_CASES]),
) -> CreatedScrapingJobsResponse:
    jobs = await use_cases.discover_and_create_jobs_from_database(
        parent_execution_id=parent_execution_id,
    )
    items = [ScrapingJobResponse.from_entity(job) for job in jobs]
    return CreatedScrapingJobsResponse(items=items, total_count=len(items))


@router.get(
    "/schedule-occurrences/",
    response_model=AllScheduleOccurrencesResponse,
    operation_id="listAllScheduleOccurrences",
    summary="List every schedule occurrence",
    dependencies=READ_LIMIT,
)
@inject
async def list_all_schedule_occurrences(
    use_cases: ScrapingScheduleUseCases = Depends(Provide[SCHEDULE_USE_CASES]),
) -> AllScheduleOccurrencesResponse:
    occurrences = await use_cases.list_occurrences()
    items = [ScheduleOccurrenceResponse.from_entity(occurrence) for occurrence in occurrences]
    return AllScheduleOccurrencesResponse(items=items, total_count=len(items))


@router.get(
    "/schedule-occurrences/{occurrence_id}",
    response_model=ScheduleOccurrenceResponse,
    operation_id="getScheduleOccurrence",
    summary="Get a schedule occurrence",
    dependencies=READ_LIMIT,
)
@inject
async def get_schedule_occurrence(
    occurrence_id: Annotated[UUID, Path(description="Schedule occurrence identifier")],
    use_cases: ScrapingScheduleUseCases = Depends(Provide[SCHEDULE_USE_CASES]),
) -> ScheduleOccurrenceResponse:
    return ScheduleOccurrenceResponse.from_entity(await use_cases.get_occurrence(occurrence_id))


@router.post(
    "/scraping-schedules/{schedule_id}/occurrences",
    status_code=status.HTTP_201_CREATED,
    response_model=ScheduleOccurrenceResponse,
    operation_id="createScheduleOccurrence",
    summary="Create a schedule occurrence",
    dependencies=WRITE_LIMIT,
)
@inject
async def create_schedule_occurrence(
    schedule_id: Annotated[UUID, Path(description="Scraping schedule identifier")],
    use_cases: ScrapingScheduleUseCases = Depends(Provide[SCHEDULE_USE_CASES]),
) -> ScheduleOccurrenceResponse:
    occurrence = await use_cases.create_occurrence(schedule_id)
    return ScheduleOccurrenceResponse.from_entity(occurrence)


@router.post(
    "/schedule-occurrences/{occurrence_id}:claim",
    status_code=status.HTTP_201_CREATED,
    response_model=ParentExecutionResponse,
    operation_id="claimScheduleOccurrence",
    summary="Claim a schedule occurrence and start its parent execution",
    dependencies=WRITE_LIMIT,
)
@inject
async def claim_schedule_occurrence(
    occurrence_id: Annotated[UUID, Path(description="Schedule occurrence identifier")],
    body: ClaimScheduleOccurrenceRequest,
    use_cases: ParentExecutionUseCases = Depends(Provide[PARENT_EXECUTION_USE_CASES]),
) -> ParentExecutionResponse:
    parent = await use_cases.claim_scheduled_occurrence(
        occurrence_id=occurrence_id,
        schedule_id=body.schedule_id,
    )
    return ParentExecutionResponse.from_entity(parent)


@router.post(
    "/parent-executions/{parent_execution_id}:execute",
    response_model=ParentExecutionResponse,
    operation_id="executeParentExecution",
    summary="Execute child jobs sequentially via facility discovery",
    dependencies=WRITE_LIMIT,
)
@inject
async def execute_parent_execution(
    parent_execution_id: Annotated[UUID, Path(description="Parent execution identifier")],
    use_cases: ParentExecutionUseCases = Depends(Provide[PARENT_EXECUTION_USE_CASES]),
) -> ParentExecutionResponse:
    parent = await use_cases.execute(parent_execution_id=parent_execution_id)
    return ParentExecutionResponse.from_entity(parent)


@router.post(
    "/parent-executions/{parent_execution_id}:reconcile",
    response_model=ParentExecutionResponse,
    operation_id="reconcileParentExecution",
    summary="Recompute a parent execution summary from its child jobs",
    dependencies=WRITE_LIMIT,
)
@inject
async def reconcile_parent_execution(
    parent_execution_id: Annotated[UUID, Path(description="Parent execution identifier")],
    use_cases: ParentExecutionUseCases = Depends(Provide[PARENT_EXECUTION_USE_CASES]),
) -> ParentExecutionResponse:
    parent = await use_cases.reconcile_summary(parent_execution_id=parent_execution_id)
    return ParentExecutionResponse.from_entity(parent)
