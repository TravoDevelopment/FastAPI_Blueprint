"""
Who is calling, from `Authorization: Bearer <access token>` or the `x-path-token` cookie issued by the
identity service (verified offline by `platform_kit.auth`).
"""

from typing import Annotated

from fastapi import Depends, Header, Request
from platform_kit.access import AccessSubject
from platform_kit.auth import Principal, TokenVerifier, bearer_token
from platform_kit.errors import AuthenticationError

from app.core.config import config

AUTH_COOKIE_NAME = "x-path-token"

_verifier = TokenVerifier(secret_key=config.JWT_SECRET_KEY.get_secret_value(), algorithm=config.JWT_ALGORITHM)


def roles_of(principal: Principal) -> frozenset[str]:
    """The roles a caller holds, as named in the access document (today: the token's `role` claim)."""
    return frozenset({principal.role})


def _extract_token(request: Request, authorization: str | None) -> str:
    if authorization:
        return bearer_token(authorization)
    cookie_token = request.cookies.get(AUTH_COOKIE_NAME)
    if cookie_token:
        return cookie_token
    return bearer_token(None)


async def get_current_user(request: Request, authorization: Annotated[str | None, Header()] = None) -> Principal:
    return _verifier.verify(_extract_token(request, authorization))


async def get_access_subject(request: Request, authorization: Annotated[str | None, Header()] = None) -> AccessSubject:
    try:
        principal = _verifier.verify(_extract_token(request, authorization))
    except AuthenticationError as e:
        return AccessSubject.anonymous(e)
    return AccessSubject.signed_in(roles_of(principal))


CurrentUserDep = Annotated[Principal, Depends(get_current_user)]
