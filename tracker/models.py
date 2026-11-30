from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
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