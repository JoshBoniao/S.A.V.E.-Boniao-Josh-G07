from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from tracker.models import Appliance, Category, ElectricityRate, UsageRecord

User = get_user_model()

DEMO = [
    # category, name, watts, base hours per day
    ("Air conditioner", "Bedroom aircon", "1200", "6"),
    ("Refrigerator", "Kitchen refrigerator", "150", "12"),
    ("Television", "Living room TV", "100", "4"),
    ("Computer", "Study desktop", "250", "5"),
    ("Electric fan", "Bedroom fan", "50", "8"),
]


class Command(BaseCommand):
    help = "Create sample appliances and 30 days of usage for save_user."

    def handle(self, *args, **options):
        try:
            user = User.objects.get(username="save_user")
        except User.DoesNotExist:
            raise CommandError("Run seed_test_accounts first.")
        today = timezone.localdate()
        if not ElectricityRate.objects.exists():
            ElectricityRate.objects.create(
                rate_per_kwh=Decimal("12.00"),
                effective_date=today - timedelta(days=400),
            )
        created = 0
        for category_name, name, watts, base_hours in DEMO:
            category, _ = Category.objects.get_or_create(name=category_name)
            appliance, _ = Appliance.objects.get_or_create(
                owner=user, name=name,
                defaults={"category": category, "power_watts": Decimal(watts)},
            )
            for offset in range(1, 31):
                hours = Decimal(base_hours) + Decimal("0.5") * (offset % 3)
                _, was_created = UsageRecord.objects.get_or_create(
                    appliance=appliance,
                    usage_date=today - timedelta(days=offset),
                    defaults={"user": user, "hours_used": hours},
                )
                created += was_created
        self.stdout.write(f"Demo data ready ({created} new usage records).")