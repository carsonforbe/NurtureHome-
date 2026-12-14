"""Token issuance, refresh cookie handling and session registry helpers."""
from datetime import datetime, timedelta, timezone as dt_timezone
from uuid import uuid4

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed, ParseError
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from .models import User, UserSession


class SetupTokenError(AuthenticationFailed):
    default_detail = "This security token is not valid. Sign in again."
    default_code = "invalid_token"


def client_ip(request) -> str | None:
    return getattr(request, "client_ip", None)


def create_session(user: User, refresh: RefreshToken, request, family=None) -> UserSession:
    return UserSession.objects.create(
        user=user,
        jti=refresh["jti"],
        family=family or uuid4(),
        user_agent=(request.headers.get("User-Agent", "") if request else "")[:300],
        ip_address=client_ip(request),
        expires_at=datetime.fromtimestamp(int(refresh["exp"]), tz=dt_timezone.utc),
    )


def issue_tokens(user: User, request, family=None, amr=("pwd",)):
    refresh = RefreshToken.for_user(user)
    refresh["role"] = user.role
    refresh["scope"] = "full"
    refresh["amr"] = list(amr)
    refresh["ver"] = user.auth_version

    access = refresh.access_token
    access["role"] = user.role
    access["scope"] = "full"
    access["amr"] = list(amr)
    access["ver"] = user.auth_version

    session = create_session(user, refresh, request, family=family)
    return str(access), str(refresh), session


def set_refresh_cookie(response: Response, refresh_token: str) -> None:
    max_age = int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds())
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        refresh_token,
        max_age=max_age,
        httponly=True,
        secure=settings.REFRESH_COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path=settings.REFRESH_COOKIE_PATH,
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        settings.REFRESH_COOKIE_NAME,
        path=settings.REFRESH_COOKIE_PATH,
        samesite=settings.COOKIE_SAMESITE,
    )


def require_same_origin_header(request) -> None:
    """Refresh and logout use cookies, so require a header a cross-site form cannot set."""
    if request.headers.get("X-Requested-With", "").lower() != "xmlhttprequest":
        raise ParseError("Missing X-Requested-With header.", code="csrf_header_required")


def create_scoped_token(user: User, scope: str, minutes: int) -> str:
    token = AccessToken()
    token["user_id"] = str(user.pk)
    token["scope"] = scope
    token["role"] = user.role
    token["ver"] = user.auth_version
    token["token_type"] = "access"
    token.set_exp(lifetime=timedelta(minutes=minutes))
    return str(token)


def user_from_scoped_token(raw_token: str, allowed_scopes: tuple[str, ...]) -> tuple[User, dict]:
    try:
        token = AccessToken(raw_token)
    except TokenError as exc:
        raise SetupTokenError() from exc
    scope = token.get("scope")
    if scope not in allowed_scopes:
        raise SetupTokenError("This token cannot be used here.")
    user_id = token.get(api_settings.USER_ID_CLAIM)
    user = User.objects.filter(pk=user_id).first()
    if not user or not user.is_active:
        raise SetupTokenError("Account is not available.")
    if token.get("ver") != user.auth_version:
        raise SetupTokenError("This security token has expired. Sign in again.")
    return user, token


def blacklist_jti(jti: str) -> None:
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

    outstanding = OutstandingToken.objects.filter(jti=jti).first()
    if outstanding:
        BlacklistedToken.objects.get_or_create(token=outstanding)


def blacklist_user_tokens(user: User) -> None:
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

    for outstanding in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=outstanding)


def revoke_all_sessions(user: User) -> None:
    UserSession.objects.filter(user=user, revoked_at__isnull=True).update(
        revoked_at=timezone.now()
    )
    blacklist_user_tokens(user)
    User.objects.filter(pk=user.pk).update(auth_version=user.auth_version + 1)
    user.refresh_from_db(fields=["auth_version"])
