from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Appliance, Category, ElectricityRate, UsageRecord

User = get_user_model()
PW = "Sup3r-Secret-Pw!"


class PD2FixTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("ana", "ana@x.com", PW)
        cls.category, _ = Category.objects.get_or_create(name="Other")
        cls.today = timezone.localdate()
        ElectricityRate.objects.create(
            rate_per_kwh=Decimal("10.00"),
            effective_date=cls.today - timedelta(days=30),
        )
        cls.tv = Appliance.objects.create(
            owner=cls.user, category=cls.category, name="TV",
            power_watts=Decimal("100"),
        )
        cls.record = UsageRecord.objects.create(
            user=cls.user, appliance=cls.tv, usage_date=cls.today,
            hours_used=Decimal("5"),
        )

    def setUp(self):
        self.client.force_login(self.user)

    def edit_watts(self, watts):
        return self.client.post(
            reverse("appliance_update", args=[self.tv.pk]),
            {"name": "TV", "category": self.category.pk, "power_watts": watts},
            follow=True,
        )

    def test_iss01_wattage_change_recalculates_saved_usage(self):
        self.assertEqual(self.record.cost, Decimal("5.00"))
        resp = self.edit_watts("200")
        self.assertContains(resp, "recalculated")
        self.record.refresh_from_db()
        self.assertEqual(self.record.kwh, Decimal("1.0000"))
        self.assertEqual(self.record.cost, Decimal("10.00"))

    def test_iss01_recalculation_keeps_the_rate_the_record_was_saved_with(self):
        ElectricityRate.objects.create(
            rate_per_kwh=Decimal("20.00"), effective_date=self.today
        )
        self.edit_watts("200")
        self.record.refresh_from_db()
        self.assertEqual(self.record.rate_applied, Decimal("10.0000"))
        self.assertEqual(self.record.cost, Decimal("10.00"))

    def test_iss01_invalid_wattage_changes_nothing(self):
        resp = self.edit_watts("0")
        self.assertContains(resp, "Please fix the errors")
        self.record.refresh_from_db()
        self.assertEqual(self.record.kwh, Decimal("0.5000"))

    def test_iss04_usage_is_refused_when_no_rate_applies(self):
        ElectricityRate.objects.all().delete()
        day = self.today - timedelta(days=1)
        resp = self.client.post(reverse("usage_create"), {
            "appliance": self.tv.pk, "usage_date": day.isoformat(),
            "hours_used": "2",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "No electricity rate is in force")
        self.assertFalse(UsageRecord.objects.filter(usage_date=day).exists())

    def test_iss04_usage_is_saved_when_a_rate_applies(self):
        day = self.today - timedelta(days=1)
        resp = self.client.post(reverse("usage_create"), {
            "appliance": self.tv.pk, "usage_date": day.isoformat(),
            "hours_used": "2",
        })
        self.assertRedirects(resp, reverse("usage_list"))
        self.assertTrue(UsageRecord.objects.filter(usage_date=day).exists())