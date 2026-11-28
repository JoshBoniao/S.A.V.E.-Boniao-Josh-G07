from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from accounts.models import CustomUser


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ["username", "email", "role", "household_name", "is_staff"]
    fieldsets = UserAdmin.fieldsets + (
        ("S.A.V.E. profile", {"fields": ("role", "household_name")}),
    )