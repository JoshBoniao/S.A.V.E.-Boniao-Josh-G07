from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models.functions import Lower
from django.utils import timezone


class Category(models.Model):
    name = models.CharField(max_length=60, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Appliance(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="appliances"
    )
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="appliances"
    )
    name = models.CharField(max_length=120)
    power_watts = models.DecimalField(
        "power rating (W)",
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01")), MaxValueValidator(Decimal("100000"))],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                Lower("name"), "owner", name="unique_appliance_name_per_owner"
            )
        ]

    def __str__(self):
        return self.name
    
    def recalculate_usage(self):
        """Recalculate saved kWh and cost after the power rating changes.
        Each record keeps the rate it was saved with."""
        records = list(self.usage_records.all())
        for record in records:
            record.appliance = self
            record.calculate(keep_rate=True)
        UsageRecord.objects.bulk_update(records, ["kwh", "cost"])
        return len(records)

class ElectricityRate(models.Model):
    rate_per_kwh = models.DecimalField(
        "rate per kWh (PHP)",
        max_digits=8,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001")), MaxValueValidator(Decimal("1000"))],
    )
    effective_date = models.DateField(
        unique=True,
        error_messages={"unique": "A rate for this effective date already exists."},
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="rates_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_date"]

    def __str__(self):
        return f"PHP {self.rate_per_kwh} from {self.effective_date}"

    @classmethod
    def for_date(cls, on_date):
        """Rate in force on a date: the latest rate effective on or before it."""
        rate = cls.objects.filter(effective_date__lte=on_date).first()
        if rate:
            return rate.rate_per_kwh
        return Decimal(str(settings.DEFAULT_RATE_PER_KWH))
    

class UsageRecord(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="usage_records"
    )
    appliance = models.ForeignKey(
        Appliance, on_delete=models.CASCADE, related_name="usage_records"
    )
    usage_date = models.DateField(default=timezone.localdate)
    hours_used = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01")), MaxValueValidator(Decimal("24"))],
    )

    kwh = models.DecimalField(max_digits=10, decimal_places=4, editable=False)
    rate_applied = models.DecimalField(max_digits=8, decimal_places=4, editable=False)
    cost = models.DecimalField(max_digits=12, decimal_places=2, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-usage_date", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["appliance", "usage_date"],
                name="one_usage_record_per_appliance_per_day",
                violation_error_message=(
                    "This appliance already has a usage record for that date. "
                    "Edit that record instead."
                ),
            )
        ]

    def __str__(self):
        return f"{self.appliance} on {self.usage_date}"

    def calculate(self, keep_rate=False):
        """Fill in kWh, rate_applied and cost."""
        if not (keep_rate and self.rate_applied is not None):
            self.rate_applied = ElectricityRate.for_date(self.usage_date)
        self.kwh = (
            self.appliance.power_watts * self.hours_used / Decimal(1000)
        ).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        self.cost = (self.kwh * self.rate_applied).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    def save(self, *args, **kwargs):
        self.calculate()
        super().save(*args, **kwargs)