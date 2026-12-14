"""JWT authentication with an account-level token version for fast revocation."""
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken


class VersionedJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        token_version = validated_token.get("ver")
        if token_version is None or token_version != user.auth_version:
            raise InvalidToken("Session is no longer valid. Sign in again.")
        if validated_token.get("scope", "full") != "full":
            raise InvalidToken("This token cannot access this resource.")
        return user
