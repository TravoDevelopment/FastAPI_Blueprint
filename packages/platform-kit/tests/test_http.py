import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from platform_kit.database import Database
from platform_kit.errors import NotFoundError, PreconditionFailedError
from platform_kit.http.app import create_service_app
from platform_kit.http.conditional import check_if_match, etag_for
from platform_kit.http.problems import PROBLEM_JSON, exception_handlers
from platform_kit.logging import REDACTED, redact_sensitive
from platform_kit.settings import ServiceSettings


def _app() -> FastAPI:
    app = FastAPI()
    for exc_type, handler in exception_handlers("https://errors.test").items():
        app.add_exception_handler(exc_type, handler)

    class Body(BaseModel):
        name: str

    @app.get("/missing")
    async def missing() -> None:
        raise NotFoundError("Thing not found")

    @app.post("/things")
    async def create(body: Body) -> Body:
        return body

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret internals")

    return app


def _service_app() -> FastAPI:
    router = APIRouter()

    @router.post("/things")
    async def create() -> dict[str, str]:
        return {"ok": "true"}

    settings = ServiceSettings(_env_file=None, CORS_ORIGINS="http://localhost:3000")
    db = Database(url="postgresql+asyncpg://user:pass@localhost:5432/db", schema="public")
    return create_service_app(settings=settings, db=db, routers=[router], title="Test Service")


def test_credentialed_preflight_is_accepted() -> None:
    """The web app calls cross-origin with `withCredentials` + CSRF header: the preflight
    must not be rejected (Starlette answers 400 when credentials/headers are missing)."""
    response = TestClient(_service_app()).options(
        "/things",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type, x-csrf-token, idempotency-key",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert response.headers["access-control-allow-credentials"] == "true"
    allowed_headers = response.headers["access-control-allow-headers"].lower()
    assert "x-csrf-token" in allowed_headers
    assert "idempotency-key" in allowed_headers


def test_preflight_from_unlisted_origin_gets_no_cors_headers() -> None:
    response = TestClient(_service_app()).options(
        "/things",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_app_error_becomes_problem_details() -> None:
    response = TestClient(_app()).get("/missing")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith(PROBLEM_JSON)
    body = response.json()
    assert body["type"] == "https://errors.test/not_found"
    assert body["detail"] == "Thing not found"
    assert body["instance"] == "/missing"


def test_validation_error_lists_fields() -> None:
    response = TestClient(_app()).post("/things", json={})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "name"


def test_unexpected_error_hides_internals() -> None:
    response = TestClient(_app(), raise_server_exceptions=False).get("/boom")
    assert response.status_code == 500
    assert "secret internals" not in response.text


def test_unknown_route_is_problem_details() -> None:
    response = TestClient(_app()).get("/nope")
    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


@pytest.mark.parametrize("header", [None, 'W/"3"', '"3"', "*", 'W/"1", W/"3"'])
def test_check_if_match_accepts_current_version(header: str | None) -> None:
    check_if_match(header, 3)


def test_check_if_match_rejects_stale_version() -> None:
    with pytest.raises(PreconditionFailedError) as excinfo:
        check_if_match('W/"2"', 3)
    assert excinfo.value.extra == {"current_etag": etag_for(3)}


def test_logs_redact_secrets_and_emails() -> None:
    event = redact_sensitive(None, "info", {"event": "x", "authorization": "Bearer t", "note": "mail a@b.com"})
    assert event["authorization"] == REDACTED
    assert event["note"] == "mail [EMAIL]"
