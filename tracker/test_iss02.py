from datetime import timedelta
from decimal import Decimal

from django.urls import reverse

from .models import UsageRecord
from .test_hardening import Base
NEW_HOURS = Decimal("3.5") 

class AdminLogsUsageTests(Base):
    def post_usage(self, appliance):
        return self.client.post(reverse("usage_create"), {
            "appliance": appliance.pk,
            "usage_date": (self.today - timedelta(days=3)).isoformat(),
            "hours_used": str(NEW_HOURS),
        })

    def test_iss02_admin_can_log_usage_for_another_household(self):
        self.client.force_login(self.boss)
        resp = self.post_usage(self.bens_tv)
        self.assertRedirects(resp, reverse("usage_list"))
        record = UsageRecord.objects.get(appliance=self.bens_tv, hours_used=NEW_HOURS)
        self.assertEqual(record.user, self.ben)      # saved under the owner
        self.assertEqual(record.kwh, Decimal("0.3500"))

    def test_iss02_admin_form_lists_every_household_with_owner(self):
        self.client.force_login(self.boss)
        resp = self.client.get(reverse("usage_create"))
        self.assertContains(resp, "BensSecretTV (ben)")
        self.assertContains(resp, "Fan (ana)")

    def test_iss02_household_user_still_sees_and_uses_only_own_appliances(self):
        self.client.force_login(self.ana)
        self.assertNotContains(self.client.get(reverse("usage_create")), "BensSecretTV")
        resp = self.post_usage(self.bens_tv)
        self.assertEqual(resp.status_code, 200)       # form error, nothing saved
        self.assertFalse(UsageRecord.objects.filter(appliance=self.bens_tv, hours_used=NEW_HOURS).exists())