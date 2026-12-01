from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

User = get_user_model()

TEST_ACCOUNTS = [
    {
        "username": "save_admin",
        "email": "save_admin@example.com",
        "password": "SaveAdmin#2026",
        "first_name": "Test",
        "last_name": "Administrator",
        "role": User.Role.HOUSEHOLD_ADMIN,
        "household_name": "S.A.V.E. Admin",
    },
    {
        "username": "save_user",
        "email": "save_user@example.com",
        "password": "SaveUser#2026",
        "first_name": "Test",
        "last_name": "Household",
        "role": User.Role.HOUSEHOLD_USER,
        "household_name": "Test Household",
    },
]


class Command(BaseCommand):
    help = "Create (or reset) one test account per role. Test passwords only."

    def handle(self, *args, **options):
        for data in TEST_ACCOUNTS:
            data = dict(data)
            password = data.pop("password")
            user, created = User.objects.update_or_create(
                username=data["username"], defaults=data
            )
            user.set_password(password)
            user.save()
            self.stdout.write(
                f"{'Created' if created else 'Updated'} {user.username} "
                f"({user.get_role_display()})"
            )