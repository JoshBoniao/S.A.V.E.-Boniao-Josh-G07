from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin

def is_household_admin(user):
    return bool(getattr(user, "is_household_admin", False))

class HouseholdAdminRequiredMixin(UserPassesTestMixin):
    """Logged-out visitors go to login; logged-in non-admins get a 403 page."""

    def test_func(self):
        return is_household_admin(self.request.user)


class OwnerScopedMixin(LoginRequiredMixin):
    """Household users only reach their own records; admins reach all of them.

    Records outside the user's scope return 404, so their existence is not leaked.
    """

    owner_field = "owner"

    def get_queryset(self):
        queryset = super().get_queryset()
        if is_household_admin(self.request.user):
            return queryset
        return queryset.filter(**{self.owner_field: self.request.user})