"""Authentication, MFA, session and account endpoints. All rules are enforced here."""
import hashlib
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.core import signing
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    PermissionDenied,
    ValidationError as DRFValidationError,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.settings import api_settings

from apps.audit.models import AuditAction
from apps.audit.services import record as audit_record

from . import mfa
from .emails import send_password_reset_email
from .errors import BusinessError, LockedOut
from apps.core.serializers import EmptySerializer

from .models import PasswordResetToken, User, UserSession
from .serializers import (
    EmailVerifySerializer,
    LoginSerializer,
    MFAActivateSerializer,
    MFADisableSerializer,
    MFARecoveryRotateSerializer,
    MFAVerifySerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserSerializer,
    UserSessionSerializer,
)
from .verification import issue_verification, verify_email
from .tokens import (
    blacklist_jti,
    clear_refresh_cookie,
    create_scoped_token,
    issue_tokens,
    require_same_origin_header,
    revoke_all_sessions,
    set_refresh_cookie,
    user_from_scoped_token,
)

logger = logging.getLogger("apps.accounts")


def _locked(email: str, request) -> None:
    key = _login_key(email, request)
    count = cache.get(key, 0)
    if count >= settings.LOGIN_MAX_FAILED_ATTEMPTS:
        ttl = cache.ttl(key) if hasattr(cache, "ttl") else None
        retry_after = int(ttl or settings.LOGIN_LOCKOUT_SECONDS)
        raise LockedOut(
            f"Too many failed sign-in attempts. Try again in {retry_after} seconds."
        )


def _login_key(email: str, request) -> str:
    ip = getattr(request, "client_ip", "") or ""
    digest = hashlib.sha256(f"{email}:{ip}".encode()).hexdigest()[:32]
    return f"login_fail:{digest}"


def _mfa_key(user: User) -> str:
    return f"mfa_fail:{user.pk}"


def _check_mfa_lock(user: User) -> None:
    if cache.get(_mfa_key(user), 0) >= settings.MFA_MAX_FAILED_ATTEMPTS:
        raise LockedOut(
            "Too many incorrect verification codes. Sign in again after 15 minutes."
        )


def _register_mfa_failure(user: User) -> None:
    key = _mfa_key(user)
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=settings.MFA_FAILURE_WINDOW_SECONDS)


def _mfa_token_from_header(request) -> str:
    header = request.headers.get("Authorization", "")
    scheme, _, raw = header.partition(" ")
    if scheme.lower() != "bearer" or not raw:
        raise NotAuthenticated("A bearer token is required.")
    return raw


def _auth_payload(user: User, request, amr=("pwd",)) -> Response:
    access, refresh, _session = issue_tokens(user, request, amr=amr)
    response = Response(
        {"access": access, "mfa_required": False, "user": UserSerializer(user).data}
    )
    set_refresh_cookie(response, refresh)
    return response


def _finish_login(user: User, request, method: str) -> Response:
    user.last_login = timezone.now()
    user.last_login_ip = getattr(request, "client_ip", None)
    user.save(update_fields=["last_login", "last_login_ip"])
    cache.delete(_mfa_key(user))
    response = _auth_payload(user, request, amr=("pwd", method))
    audit_record(
        action=AuditAction.LOGIN_SUCCEEDED,
        request=request,
        actor=user,
        metadata={"second_factor": method},
        target_type="user",
        target_id=user.pk,
    )
    return response


class RegisterView(APIView):
    serializer_class = RegisterSerializer
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            user = serializer.save()
            audit_record(
                action=AuditAction.REGISTERED,
                request=request,
                actor=user,
                target_type="user",
                target_id=user.pk,
            )
        issue_verification(user)
        audit_record(
            action=AuditAction.EMAIL_VERIFICATION_SENT,
            request=request,
            actor=user,
            metadata={"trigger": "registration"},
        )
        response = _auth_payload(user, request)
        response.status_code = status.HTTP_201_CREATED
        return response


class EmailVerifyView(APIView):
    """Confirm an email address with the single-use link token."""

    serializer_class = EmailVerifySerializer
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_email"

    def post(self, request):
        serializer = EmailVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = verify_email(serializer.validated_data["token"])
        if user is None:
            raise BusinessError(
                "This link is invalid, used or expired. Request a new one.",
                code="invalid_verification_token",
            )
        audit_record(
            action=AuditAction.EMAIL_VERIFIED,
            request=request,
            actor=user,
            target_type="user",
            target_id=user.pk,
        )
        return Response({"verified": True, "email": user.email})


class EmailVerificationResendView(APIView):
    serializer_class = EmptySerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_email"

    def post(self, request):
        user = request.user
        if user.email_verified:
            return Response({"email_verified": True, "message": "Your email is already confirmed."})
        issue_verification(user)
        audit_record(
            action=AuditAction.EMAIL_VERIFICATION_SENT,
            request=request,
            actor=user,
            metadata={"trigger": "resend"},
        )
        return Response(
            {"email_verified": False, "message": "A new confirmation link has been sent."},
            status=status.HTTP_202_ACCEPTED,
        )


class LoginView(APIView):
    serializer_class = LoginSerializer
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        email = str(request.data.get("email", "")).strip().lower()
        _locked(email, request)

        try:
            serializer.is_valid(raise_exception=True)
        except DRFValidationError:
            key = _login_key(email, request)
            try:
                cache.incr(key)
            except ValueError:
                cache.set(key, 1, timeout=settings.LOGIN_LOCKOUT_SECONDS)
            audit_record(
                action=AuditAction.LOGIN_FAILED,
                request=request,
                actor_email=email,
            )
            count = cache.get(key, 1)
            if count >= settings.LOGIN_MAX_FAILED_ATTEMPTS:
                audit_record(
                    action=AuditAction.LOCKED_OUT,
                    request=request,
                    actor_email=email,
                    metadata={"attempts": count},
                )
            raise

        user = serializer.validated_data["user"]
        cache.delete(_login_key(email, request))

        if user.requires_mfa and not user.mfa_enabled:
            token = create_scoped_token(
                user, "mfa_setup", settings.MFA_TOKEN_LIFETIME_MINUTES
            )
            audit_record(
                action=AuditAction.MFA_REQUIRED,
                request=request,
                actor=user,
                metadata={"setup_required": True},
            )
            return Response(
                {"mfa_required": True, "setup_required": True, "mfa_token": token}
            )

        if user.mfa_enabled:
            token = create_scoped_token(user, "mfa", settings.MFA_TOKEN_LIFETIME_MINUTES)
            audit_record(
                action=AuditAction.MFA_REQUIRED,
                request=request,
                actor=user,
                metadata={"setup_required": False},
            )
            return Response(
                {"mfa_required": True, "setup_required": False, "mfa_token": token,
                 "user": {"email": user.email, "full_name": user.full_name}}
            )

        return _finish_login(user, request, "password_only")


class MFAVerifyView(APIView):
    serializer_class = MFAVerifySerializer
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_mfa"

    def post(self, request):
        serializer = MFAVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user, _token = user_from_scoped_token(
                serializer.validated_data["mfa_token"], ("mfa",)
            )
        except AuthenticationFailed as exc:
            raise BusinessError(
                "The verification session has expired. Sign in again.",
                code="mfa_session_expired",
            ) from exc

        if not user.mfa_enabled:
            raise BusinessError("Second factor is not enabled for this account.", code="mfa_not_enabled")
        _check_mfa_lock(user)

        method = mfa.verify_second_factor(user, serializer.validated_data["code"])
        if method is None:
            _register_mfa_failure(user)
            audit_record(
                action=AuditAction.MFA_FAILED,
                request=request,
                actor=user,
            )
            raise BusinessError("That code is not correct or has expired.", code="invalid_code")

        return _finish_login(user, request, method)


class MFASetupView(APIView):
    """Start TOTP enrolment. A patient uses their access token; staff use the
    short-lived setup token returned at sign-in."""

    serializer_class = EmptySerializer
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_mfa"

    def post(self, request):
        user, token = user_from_scoped_token(
            _mfa_token_from_header(request), ("full", "mfa_setup")
        )
        if user.mfa_enabled:
            raise BusinessError("Second factor is already enabled.", code="mfa_already_enabled")

        secret = mfa.generate_secret()
        mfa.create_device(user, secret)
        audit_record(
            action=AuditAction.MFA_SETUP_STARTED,
            request=request,
            actor=user,
        )
        return Response(
            {
                "secret": secret,
                "otpauth_uri": mfa.provisioning_uri(user, secret),
                "issuer": settings.MFA_ISSUER,
                "account": user.email,
                "digits": 6,
                "period": 30,
            }
        )


class MFAActivateView(APIView):
    serializer_class = MFAActivateSerializer
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_mfa"

    def post(self, request):
        serializer = MFAActivateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, token = user_from_scoped_token(
            serializer.validated_data["mfa_token"], ("full", "mfa_setup")
        )
        device = getattr(user, "mfa_device", None)
        if device is None:
            raise BusinessError("Start second factor setup first.", code="mfa_setup_missing")
        if device.is_confirmed:
            raise BusinessError("Second factor is already enabled.", code="mfa_already_enabled")

        _check_mfa_lock(user)
        try:
            secret = mfa.read_secret(device)
        except ValueError as exc:
            raise BusinessError(
                "The stored secret cannot be read. Start setup again.", code="mfa_secret_invalid"
            ) from exc

        if not mfa.verify_totp(secret, serializer.validated_data["code"]):
            _register_mfa_failure(user)
            audit_record(action=AuditAction.MFA_FAILED, request=request, actor=user)
            raise BusinessError("That code is not correct. Check your authenticator.", code="invalid_code")

        mfa.confirm_device(device)
        user.refresh_from_db(fields=["mfa_enabled"])
        recovery_codes = mfa.generate_recovery_codes(user)
        cache.delete(_mfa_key(user))
        audit_record(
            action=AuditAction.MFA_ENABLED,
            request=request,
            actor=user,
            metadata={"method": "totp"},
        )

        payload = {"recovery_codes": recovery_codes, "mfa_enabled": True}
        if token.get("scope") == "mfa_setup":
            access, refresh, _session = issue_tokens(user, request, amr=("pwd", "totp"))
            payload.update({"access": access, "user": UserSerializer(user).data})
            response = Response(payload, status=status.HTTP_200_OK)
            set_refresh_cookie(response, refresh)
            audit_record(
                action=AuditAction.LOGIN_SUCCEEDED,
                request=request,
                actor=user,
                metadata={"second_factor": "totp", "first_login": True},
            )
            return response
        return Response(payload)


class MFADisableView(APIView):
    serializer_class = MFADisableSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        serializer = MFADisableSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if user.requires_mfa:
            raise PermissionDenied(
                "Nurses and administrators must keep a second factor enabled.",
                code="mfa_required_for_role",
            )
        if not user.check_password(serializer.validated_data["password"]):
            raise BusinessError("Password is incorrect.", code="invalid_password")
        if mfa.verify_second_factor(user, serializer.validated_data["code"]) is None:
            raise BusinessError("That code is not correct or has expired.", code="invalid_code")

        audit_record(action=AuditAction.MFA_DISABLED, request=request, actor=user)
        mfa.deactivate_mfa(user)
        revoke_all_sessions(user)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response


class MFARecoveryCodeRotateView(APIView):
    """Replace all recovery codes after re-checking the password and a current factor."""

    serializer_class = MFARecoveryRotateSerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_mfa"

    def post(self, request):
        user = request.user
        serializer = MFARecoveryRotateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not user.mfa_enabled:
            raise BusinessError(
                "Set up an authenticator app before creating recovery codes.",
                code="mfa_not_enabled",
            )
        if not user.check_password(serializer.validated_data["password"]):
            raise BusinessError("Password is incorrect.", code="invalid_password")
        if mfa.verify_second_factor(user, serializer.validated_data["code"]) is None:
            raise BusinessError(
                "That code is not correct or has expired.", code="invalid_code"
            )
        codes = mfa.generate_recovery_codes(user)
        audit_record(
            action=AuditAction.MFA_RECOVERY_ROTATED,
            request=request,
            actor=user,
            metadata={"count": len(codes)},
        )
        return Response({"recovery_codes": codes})


class RefreshView(APIView):
    serializer_class = EmptySerializer
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        require_same_origin_header(request)
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if not raw:
            return Response(
                {"error": {"code": "not_authenticated", "message": "No active session."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            token = RefreshToken(raw)
        except TokenError as exc:
            response = Response(
                {"error": {"code": "session_expired", "message": "Session expired. Sign in again."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            clear_refresh_cookie(response)
            return response

        user = User.objects.filter(pk=token.get(api_settings.USER_ID_CLAIM)).first()
        if not user or not user.is_active:
            response = Response(
                {"error": {"code": "account_unavailable", "message": "Account is not available."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            clear_refresh_cookie(response)
            return response

        session = UserSession.objects.filter(jti=token["jti"], user=user).first()
        if session is None or not session.is_active:
            response = Response(
                {"error": {"code": "session_revoked", "message": "This session was revoked."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            clear_refresh_cookie(response)
            return response

        token.blacklist()
        session.revoked_at = timezone.now()
        session.save(update_fields=["revoked_at"])

        access, new_refresh, _new_session = issue_tokens(
            user, request, family=session.family, amr=token.get("amr", ["pwd"])
        )
        response = Response({"access": access, "user": UserSerializer(user).data})
        set_refresh_cookie(response, new_refresh)
        return response


class LogoutView(APIView):
    serializer_class = EmptySerializer
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        require_same_origin_header(request)
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if raw:
            try:
                token = RefreshToken(raw)
                session = UserSession.objects.filter(jti=token["jti"]).first()
                if session:
                    UserSession.objects.filter(family=session.family, revoked_at__isnull=True).update(
                        revoked_at=timezone.now()
                    )
                token.blacklist()
                audit_record(
                    action=AuditAction.LOGGED_OUT,
                    request=request,
                    actor=token and User.objects.filter(pk=token.get("user_id")).first(),
                )
            except TokenError:
                pass
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response


class LogoutAllView(APIView):
    serializer_class = EmptySerializer
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        audit_record(action=AuditAction.SESSIONS_REVOKED_ALL, request=request, actor=user)
        revoke_all_sessions(user)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response


class MeView(APIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        changed = list(serializer.validated_data.keys())
        if not changed:
            raise BusinessError("Send a name or phone number to update.", code="no_changes")
        for field, value in serializer.validated_data.items():
            setattr(request.user, field, value)
        request.user.save(update_fields=changed + ["updated_at"])
        audit_record(
            action=AuditAction.PROFILE_UPDATED,
            request=request,
            actor=request.user,
            metadata={"fields": changed},
        )
        return Response(UserSerializer(request.user).data)


class PasswordChangeView(APIView):
    serializer_class = PasswordChangeSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password", "updated_at"])
        audit_record(action=AuditAction.PASSWORD_CHANGED, request=request, actor=user)
        revoke_all_sessions(user)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response


class PasswordResetRequestView(APIView):
    serializer_class = PasswordResetRequestSerializer
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_password_reset"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        user = User.objects.filter(email=email, is_active=True).first()
        if user:
            raw_token = signing.dumps(
                {
                    "uid": str(user.pk),
                    "ph": user.password[-12:],
                    "nonce": secrets.token_hex(8),
                },
                salt="mobile-nurse-password-reset",
            )
            PasswordResetToken.objects.create(
                user=user,
                token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
                expires_at=timezone.now()
                + timedelta(seconds=settings.PASSWORD_RESET_TIMEOUT_SECONDS),
                requested_ip=getattr(request, "client_ip", None),
            )
            try:
                send_password_reset_email(user.email, user.full_name, raw_token)
            except Exception:
                logger.exception("Password reset email failed")
            audit_record(
                action=AuditAction.PASSWORD_RESET_REQUESTED,
                request=request,
                actor=user,
            )
        return Response(
            {"message": "If an account matches that email, a reset link has been sent."},
            status=status.HTTP_202_ACCEPTED,
        )


class PasswordResetConfirmView(APIView):
    serializer_class = PasswordResetConfirmSerializer
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_password_reset"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        raw_token = serializer.validated_data["token"]

        try:
            data = signing.loads(
                raw_token,
                salt="mobile-nurse-password-reset",
                max_age=settings.PASSWORD_RESET_TIMEOUT_SECONDS,
            )
        except signing.BadSignature as exc:
            raise BusinessError(
                "This reset link is invalid or has expired.", code="invalid_reset_token"
            ) from exc

        user = User.objects.filter(pk=data.get("uid"), is_active=True).first()
        if user is None or user.password[-12:] != data.get("ph"):
            raise BusinessError(
                "This reset link is no longer valid.", code="invalid_reset_token"
            )

        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        record = PasswordResetToken.objects.filter(
            user=user,
            token_hash=token_hash,
            used_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).first()
        if record is None:
            raise BusinessError(
                "This reset link has already been used.", code="reset_token_used"
            )

        with transaction.atomic():
            user.set_password(serializer.validated_data["new_password"])
            user.save(update_fields=["password", "updated_at"])
            record.used_at = timezone.now()
            record.save(update_fields=["used_at"])
            audit_record(
                action=AuditAction.PASSWORD_RESET_COMPLETED,
                request=request,
                actor=user,
            )
            revoke_all_sessions(user)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_refresh_cookie(response)
        return response


class SessionListView(APIView):
    serializer_class = UserSessionSerializer
    permission_classes = [IsAuthenticated]

    def get(self, request):
        sessions = UserSession.objects.filter(user=request.user, revoked_at__isnull=True)
        return Response(
            UserSessionSerializer(sessions, many=True, context={"request": request}).data
        )


class SessionRevokeView(APIView):
    serializer_class = EmptySerializer
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        session = UserSession.objects.filter(pk=session_id, user=request.user).first()
        if session is None:
            raise BusinessError("Session not found.", code="session_not_found")
        if session.revoked_at is not None:
            raise BusinessError("Session is already revoked.", code="session_already_revoked")
        with transaction.atomic():
            UserSession.objects.filter(family=session.family, revoked_at__isnull=True).update(
                revoked_at=timezone.now()
            )
            blacklist_jti(session.jti)
            audit_record(
                action=AuditAction.SESSION_REVOKED,
                request=request,
                actor=request.user,
                target_type="session",
                target_id=session.pk,
            )
        response = Response(status=status.HTTP_204_NO_CONTENT)
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if raw:
            try:
                if RefreshToken(raw).get("jti") == session.jti:
                    clear_refresh_cookie(response)
            except TokenError:
                pass
        return response
