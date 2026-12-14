"""Input validation for authentication and account endpoints."""
import re

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import User, UserRole, UserSession

PHONE_PATTERN = re.compile(r"^\+254[17]\d{8}$")


def normalise_phone(raw: str) -> str:
    value = re.sub(r"[\s\-()]", "", raw or "")
    if value.startswith("+254"):
        pass
    elif value.startswith("254") and len(value) == 12:
        value = "+" + value
    elif value.startswith("0") and len(value) == 10:
        value = "+254" + value[1:]
    elif len(value) == 9 and value[0] in "17":
        value = "+254" + value
    if not PHONE_PATTERN.fullmatch(value):
        raise serializers.ValidationError(
            "Enter a Kenyan mobile number, for example 0712 345 678."
        )
    return value


def run_password_validators(password: str, user: User | None = None) -> None:
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(list(exc.messages)) from exc


class UserSerializer(serializers.ModelSerializer):
    mfa_required = serializers.BooleanField(source="requires_mfa", read_only=True)
    email_verified = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "phone",
            "role",
            "mfa_enabled",
            "mfa_required",
            "email_verified",
            "date_joined",
        ]
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    full_name = serializers.CharField(min_length=2, max_length=120)
    phone = serializers.CharField(max_length=24)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    accepted_terms = serializers.BooleanField(write_only=True)

    def validate_email(self, value: str) -> str:
        email = value.strip().lower()
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email

    def validate_full_name(self, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise serializers.ValidationError("Enter your full name.")
        return cleaned

    def validate_phone(self, value: str) -> str:
        return normalise_phone(value)

    def validate_password(self, value: str) -> str:
        run_password_validators(value)
        return value

    def validate_accepted_terms(self, value: bool) -> bool:
        if not value:
            raise serializers.ValidationError("You must accept the terms of service.")
        return value

    def create(self, validated_data):
        validated_data.pop("accepted_terms", None)
        from django.utils import timezone

        return User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data["full_name"],
            phone=validated_data["phone"],
            role=UserRole.PATIENT,
            accepted_terms_at=timezone.now(),
        )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        email = attrs["email"].strip().lower()
        user = authenticate(
            request=self.context.get("request"),
            username=email,
            password=attrs["password"],
        )
        if user is None:
            raise serializers.ValidationError(
                {"non_field_errors": ["Email or password is incorrect."]},
                code="invalid_credentials",
            )
        if not user.is_active:
            raise serializers.ValidationError(
                {"non_field_errors": ["This account is disabled."]},
                code="account_disabled",
            )
        attrs["user"] = user
        return attrs


class MFAVerifySerializer(serializers.Serializer):
    mfa_token = serializers.CharField(write_only=True)
    code = serializers.CharField(max_length=32, trim_whitespace=True)


class MFAActivateSerializer(serializers.Serializer):
    mfa_token = serializers.CharField(write_only=True)
    code = serializers.CharField(min_length=6, max_length=6)


class MFADisableSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    code = serializers.CharField(max_length=32)


class MFARecoveryRotateSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    code = serializers.CharField(max_length=32)


class EmailVerifySerializer(serializers.Serializer):
    token = serializers.CharField(write_only=True)


class ProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(min_length=2, max_length=120, required=False)
    phone = serializers.CharField(max_length=24, required=False)

    def validate_full_name(self, value: str) -> str:
        return " ".join(value.split())

    def validate_phone(self, value: str) -> str:
        return normalise_phone(value)


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_current_password(self, value: str) -> str:
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_password(self, value: str) -> str:
        user = self.context["request"].user
        run_password_validators(value, user)
        if user.check_password(value):
            raise serializers.ValidationError("Choose a password you have not used before.")
        return value


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_new_password(self, value: str) -> str:
        run_password_validators(value)
        return value


class UserSessionSerializer(serializers.ModelSerializer):
    current = serializers.SerializerMethodField()

    class Meta:
        model = UserSession
        fields = [
            "id",
            "user_agent",
            "ip_address",
            "created_at",
            "last_used_at",
            "expires_at",
            "current",
        ]
        read_only_fields = fields

    def get_current(self, obj) -> bool:
        request = self.context.get("request")
        if not request:
            return False
        raw = request.COOKIES.get("mn_refresh")
        if not raw:
            return False
        try:
            from rest_framework_simplejwt.tokens import RefreshToken

            return RefreshToken(raw).get("jti") == obj.jti
        except Exception:
            return False
