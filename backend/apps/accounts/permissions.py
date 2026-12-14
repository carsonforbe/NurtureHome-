from rest_framework.permissions import BasePermission

from .models import UserRole


class HasRole(BasePermission):
    """Base class for server-side role checks. Never trust client-provided roles."""

    allowed_roles: tuple[str, ...] = ()

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.role in self.allowed_roles
        )


class IsPatient(HasRole):
    allowed_roles = (UserRole.PATIENT,)


class IsNurse(HasRole):
    allowed_roles = (UserRole.NURSE,)


class IsAdmin(HasRole):
    allowed_roles = (UserRole.ADMIN,)


class IsClinicalStaff(HasRole):
    allowed_roles = (UserRole.NURSE, UserRole.ADMIN)


def roles_required(*roles: str):
    """Factory used by views: permission_classes = [roles_required(UserRole.NURSE)]."""

    class _RolePermission(HasRole):
        allowed_roles = roles

    return _RolePermission


class IsStaffWithMFA(BasePermission):
    """Require an enrolled second factor for nurse and administrator accounts."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.role in (UserRole.NURSE, UserRole.ADMIN):
            return bool(user.mfa_enabled)
        return True
