import re
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from .models import Appliance, Category, ElectricityRate, UsageRecord
from .views import ApplianceListView

User = get_user_model()
PW = "Sup3r-Secret-Pw!"


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.today = timezone.localdate()
        cls.yesterday = cls.today - timedelta(days=1)
        cls.category, _ = Category.objects.get_or_create(name="Other")
        cls.ana = User.objects.create_user("ana", "ana@x.com", PW)
        cls.ben = User.objects.create_user("ben", "ben@x.com", PW)
        cls.boss = User.objects.create_user(
            "boss", "boss@x.com", PW, role=User.Role.HOUSEHOLD_ADMIN
        )
        ElectricityRate.objects.create(
            rate_per_kwh=Decimal("10.00"),
            effective_date=cls.today - timedelta(days=60),
        )
        cls.fan = Appliance.objects.create(
            owner=cls.ana, category=cls.category, name="Fan",
            power_watts=Decimal("50"),
        )
        cls.bens_tv = Appliance.objects.create(
            owner=cls.ben, category=cls.category, name="BensSecretTV",
            power_watts=Decimal("100"),
        )
        cls.record = UsageRecord.objects.create(
            user=cls.ana, appliance=cls.fan, usage_date=cls.yesterday,
            hours_used=Decimal("4"),
        )
        cls.bens_record = UsageRecord.objects.create(
            user=cls.ben, appliance=cls.bens_tv, usage_date=cls.yesterday,
            hours_used=Decimal("2"),
        )

    def appliance_data(self, **overrides):
        data = {"name": "Aircon", "category": self.category.pk, "power_watts": "1200"}
        data.update(overrides)
        return data

    def usage_data(self, **overrides):
        data = {
            "appliance": self.fan.pk,
            "usage_date": (self.today - timedelta(days=2)).isoformat(),
            "hours_used": "3",
        }
        data.update(overrides)
        return data


class ValidInputTests(Base):
    def setUp(self):
        self.client.force_login(self.ana)

    def test_valid_appliance_is_saved_for_the_signed_in_user(self):
        resp = self.client.post(reverse("appliance_create"), self.appliance_data(), follow=True)
        self.assertRedirects(resp, reverse("appliance_list"))
        self.assertContains(resp, "was added")
        self.assertTrue(Appliance.objects.filter(owner=self.ana, name="Aircon").exists())

    def test_valid_usage_calculates_kwh_and_cost(self):
        resp = self.client.post(reverse("usage_create"), self.usage_data())
        self.assertRedirects(resp, reverse("usage_list"))
        record = UsageRecord.objects.get(appliance=self.fan, hours_used=Decimal("3"))
        self.assertEqual(record.user, self.ana)
        self.assertEqual(record.kwh, Decimal("0.1500"))   # 50 W x 3 h / 1000
        self.assertEqual(record.cost, Decimal("1.50"))    # x PHP 10.00


class InvalidInputTests(Base):
    def setUp(self):
        self.client.force_login(self.ana)

    def test_invalid_appliance_is_rejected_with_a_message(self):
        bad = [
            {"power_watts": "0"},
            {"power_watts": "-5"},
            {"power_watts": "100001"},
            {"power_watts": "abc"},
            {"name": "   "},
            {"name": "fan"},  # duplicate of "Fan", case-insensitive
        ]
        before = Appliance.objects.count()
        for overrides in bad:
            with self.subTest(overrides=overrides):
                resp = self.client.post(reverse("appliance_create"), self.appliance_data(**overrides))
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, "Please fix the errors")
        self.assertEqual(Appliance.objects.count(), before)

    def test_invalid_usage_is_rejected_with_a_message(self):
        bad = [
            {"hours_used": "0"},
            {"hours_used": "25"},
            {"hours_used": "abc"},
            {"usage_date": (self.today + timedelta(days=1)).isoformat()},
            {"usage_date": "not-a-date"},
            {"usage_date": self.yesterday.isoformat()},  # fan already has that day
        ]
        before = UsageRecord.objects.count()
        for overrides in bad:
            with self.subTest(overrides=overrides):
                resp = self.client.post(reverse("usage_create"), self.usage_data(**overrides))
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, "Please fix the errors")
        self.assertEqual(UsageRecord.objects.count(), before)

    def test_second_record_for_the_same_day_says_to_edit_instead(self):
        resp = self.client.post(
            reverse("usage_create"), self.usage_data(usage_date=self.yesterday.isoformat())
        )
        self.assertContains(resp, "Edit that record instead")

    def test_usage_needs_a_rate_in_force(self):
        ElectricityRate.objects.all().delete()
        resp = self.client.post(reverse("usage_create"), self.usage_data())
        self.assertContains(resp, "No electricity rate is in force")

    def test_cannot_log_usage_for_someone_elses_appliance(self):
        resp = self.client.post(
            reverse("usage_create"), self.usage_data(appliance=self.bens_tv.pk)
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(UsageRecord.objects.filter(user=self.ana, appliance=self.bens_tv).exists())

    def test_bad_filter_values_do_not_crash_list_pages(self):
        for url in (
            reverse("usage_list") + "?date_from=garbage&date_to=nope&category=abc",
            reverse("usage_list") + "?date_from=2026-12-31&date_to=2026-01-01",
            reverse("appliance_list") + "?category=abc&q=%00",
            reverse("appliance_list") + "?page=abc",
        ):
            with self.subTest(url=url):
                self.assertIn(self.client.get(url).status_code, (200, 404))


class LoginRequiredTests(Base):
    def urls(self):
        a, u, r = self.fan.pk, self.record.pk, 1
        return [
            reverse("dashboard"), reverse("profile"), reverse("profile_edit"),
            reverse("password_change"),
            reverse("appliance_list"), reverse("appliance_create"),
            reverse("appliance_detail", args=[a]), reverse("appliance_update", args=[a]),
            reverse("appliance_delete", args=[a]),
            reverse("usage_list"), reverse("usage_create"),
            reverse("usage_update", args=[u]), reverse("usage_delete", args=[u]),
            reverse("rate_list"), reverse("rate_create"),
            reverse("rate_update", args=[r]), reverse("rate_delete", args=[r]),
            reverse("rate_update", args=[r]), reverse("rate_delete", args=[r]),
            reverse("report"),
        ]
        

    def test_visitors_are_sent_to_the_login_page(self):
        for url in self.urls():
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 302)
                self.assertIn(reverse("login"), resp["Location"])

    def test_visitors_cannot_post_changes(self):
        self.client.post(reverse("appliance_delete", args=[self.fan.pk]))
        self.client.post(reverse("usage_delete", args=[self.record.pk]))
        self.client.post(reverse("appliance_create"), self.appliance_data())
        self.assertTrue(Appliance.objects.filter(pk=self.fan.pk).exists())
        self.assertTrue(UsageRecord.objects.filter(pk=self.record.pk).exists())
        self.assertFalse(Appliance.objects.filter(name="Aircon").exists())


class OwnershipTests(Base):
    def setUp(self):
        self.client.force_login(self.ana)

    def test_other_users_records_return_404_for_every_action(self):
        detail = reverse("appliance_detail", args=[self.bens_tv.pk])
        self.assertEqual(self.client.get(detail).status_code, 404)
        urls = [
            reverse("appliance_update", args=[self.bens_tv.pk]),
            reverse("appliance_delete", args=[self.bens_tv.pk]),
            reverse("usage_update", args=[self.bens_record.pk]),
            reverse("usage_delete", args=[self.bens_record.pk]),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.post(url, {"name": "x"}).status_code, 404)
        self.assertTrue(Appliance.objects.filter(pk=self.bens_tv.pk).exists())
        self.assertTrue(UsageRecord.objects.filter(pk=self.bens_record.pk).exists())

    def test_editing_someone_elses_record_changes_nothing(self):
        self.client.post(
            reverse("appliance_update", args=[self.bens_tv.pk]),
            self.appliance_data(name="Hacked", power_watts="1"),
        )
        self.bens_tv.refresh_from_db()
        self.assertEqual(self.bens_tv.name, "BensSecretTV")

    def test_lists_only_show_my_own_records(self):
        self.assertNotContains(self.client.get(reverse("appliance_list")), "BensSecretTV")
        self.assertNotContains(self.client.get(reverse("usage_list")), "BensSecretTV")

    def test_administrator_can_open_any_household_record(self):
        self.client.force_login(self.boss)
        resp = self.client.get(reverse("appliance_update", args=[self.bens_tv.pk]))
        self.assertEqual(resp.status_code, 200)


class RoleTests(Base):
    def test_household_user_is_blocked_from_admin_pages_in_the_view(self):
        self.client.force_login(self.ana)
        for name in ("rate_list", "rate_create"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 403)
        before = ElectricityRate.objects.count()
        resp = self.client.post(
            reverse("rate_create"),
            {"rate_per_kwh": "99", "effective_date": self.today.isoformat()},
        )
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(ElectricityRate.objects.count(), before)

    def test_administrator_can_open_admin_pages(self):
        self.client.force_login(self.boss)
        for name in ("rate_list", "rate_create"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)


class DeleteSafetyTests(Base):
    def setUp(self):
        self.client.force_login(self.ana)

    def test_get_only_shows_a_confirmation_page(self):
        resp = self.client.get(reverse("usage_delete", args=[self.record.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(UsageRecord.objects.filter(pk=self.record.pk).exists())

    def test_post_deletes_and_shows_a_message(self):
        resp = self.client.post(reverse("usage_delete", args=[self.record.pk]), follow=True)
        self.assertContains(resp, "was deleted")
        self.assertFalse(UsageRecord.objects.filter(pk=self.record.pk).exists())

    def test_deleting_an_appliance_removes_its_usage_in_one_step(self):
        self.client.post(reverse("appliance_delete", args=[self.fan.pk]))
        self.assertFalse(UsageRecord.objects.filter(appliance_id=self.fan.pk).exists())


class ErrorHandlingTests(Base):
    def setUp(self):
        self.client.force_login(self.ana)

    def test_unknown_ids_return_404_not_a_crash(self):
        for name in ("appliance_detail", "appliance_update", "appliance_delete",
                     "usage_update", "usage_delete"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name, args=[999999])).status_code, 404)

    def test_custom_404_page_is_used(self):
        resp = self.client.get("/this/page/does/not/exist/")
        self.assertContains(resp, "404", status_code=404)
        self.assertNotContains(resp, "Traceback", status_code=404)
        self.assertNotContains(resp, "URLconf", status_code=404)

    def test_custom_500_page_is_used(self):
        self.client.raise_request_exception = False
        with patch.object(ApplianceListView, "get", side_effect=RuntimeError("boom")):
            resp = self.client.get(reverse("appliance_list"))
        self.assertContains(resp, "500", status_code=500)
        self.assertNotContains(resp, "boom", status_code=500)


class DatabaseIntegrityTests(Base):
    def assertRejected(self, **kwargs):
        with self.assertRaises(IntegrityError), transaction.atomic():
            kwargs["model"].objects.create(**{k: v for k, v in kwargs.items() if k != "model"})

    def test_database_refuses_out_of_range_values(self):
        self.assertRejected(model=Appliance, owner=self.ana, category=self.category,
                            name="Zero", power_watts=Decimal("0"))
        self.assertRejected(model=UsageRecord, user=self.ana, appliance=self.fan,
                            usage_date=self.today - timedelta(days=9),
                            hours_used=Decimal("25"))
        self.assertRejected(model=ElectricityRate, rate_per_kwh=Decimal("0"),
                            effective_date=self.today)

    def test_database_refuses_two_records_for_one_appliance_and_day(self):
        self.assertRejected(model=UsageRecord, user=self.ana, appliance=self.fan,
                            usage_date=self.yesterday, hours_used=Decimal("1"))

    def test_usage_must_belong_to_the_appliance_owner(self):
        record = UsageRecord(user=self.ben, appliance=self.fan,
                             usage_date=self.today, hours_used=Decimal("1"))
        with self.assertRaises(ValidationError):
            record.clean()

    def test_foreign_key_delete_rules(self):
        with self.assertRaises(ProtectedError):
            self.category.delete()           # PROTECT: category is in use
        rate = ElectricityRate.objects.create(
            rate_per_kwh=Decimal("11"), effective_date=self.today, created_by=self.boss
        )
        self.boss.delete()
        rate.refresh_from_db()
        self.assertIsNone(rate.created_by)   # SET_NULL: the rate survives

    def test_list_pages_do_not_query_once_per_row(self):
        self.client.force_login(self.ana)

        def queries(name):
            with CaptureQueriesContext(connection) as ctx:
                self.client.get(reverse(name))
            return len(ctx)

        before = (queries("appliance_list"), queries("usage_list"))
        for i in range(5):
            extra = Appliance.objects.create(
                owner=self.ana, category=self.category, name=f"Extra {i}",
                power_watts=Decimal("10"),
            )
            UsageRecord.objects.create(
                user=self.ana, appliance=extra,
                usage_date=self.today - timedelta(days=3 + i), hours_used=Decimal("1"),
            )
        self.assertEqual((queries("appliance_list"), queries("usage_list")), before)


class SecurityTests(Base):
    def test_csrf_token_is_enforced_on_post(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.ana)
        resp = client.post(reverse("appliance_create"), self.appliance_data())
        self.assertEqual(resp.status_code, 403)
        self.assertFalse(Appliance.objects.filter(name="Aircon").exists())

    def test_every_post_form_in_the_templates_has_a_csrf_token(self):
        pattern = re.compile(
            r"<form\b[^>]*method=[\"']post[\"'][^>]*>(.*?)</form>", re.S | re.I
        )
        missing = []
        for path in Path(settings.BASE_DIR).glob("templates/**/*.html"):
            for body in pattern.findall(path.read_text(encoding="utf-8")):
                if "{% csrf_token %}" not in body:
                    missing.append(path.name)
        self.assertEqual(missing, [])

    def test_templates_never_mark_user_input_as_safe(self):
        offenders = [
            p.name for p in Path(settings.BASE_DIR).glob("templates/**/*.html")
            if "|safe" in p.read_text(encoding="utf-8")
        ]
        self.assertEqual(offenders, [])

    def test_secrets_are_not_committed(self):
        self.assertFalse(settings.SECRET_KEY.startswith("django-insecure"))
        gitignore = Path(settings.BASE_DIR, ".gitignore").read_text(encoding="utf-8")
        self.assertIn(".env", gitignore.splitlines())