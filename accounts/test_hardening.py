from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .forms import CustomUserCreationForm

User = get_user_model()
PW = "Sup3r-Secret-Pw!"


class AccountHardeningTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ana = User.objects.create_user("ana", "ana@x.com", PW, first_name="Ana", last_name="Reyes")
        cls.ben = User.objects.create_user("ben", "ben@x.com", PW, first_name="Ben", last_name="Lim")
        cls.boss = User.objects.create_user("boss", "boss@x.com", PW, role=User.Role.HOUSEHOLD_ADMIN)

    def profile_data(self, **overrides):
        data = {"first_name": "Ana", "last_name": "Reyes", "email": "ana@x.com", "household_name": "Reyes home"}
        data.update(overrides)
        return data

    def test_role_cannot_be_chosen_at_registration(self):
        self.assertNotIn("role", CustomUserCreationForm().fields)

    def test_dashboard_and_profile_need_login(self):
        for name in ("dashboard", "profile", "profile_edit", "password_change"):
            with self.subTest(name=name):
                resp = self.client.get(reverse(name))
                self.assertEqual(resp.status_code, 302)
                self.assertIn(reverse("login"), resp["Location"])

    def test_wrong_password_does_not_log_in(self):
        resp = self.client.post(reverse("login"), {"username": "ana", "password": "wrong"})
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_must_be_a_post(self):
        self.client.force_login(self.ana)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)
        self.client.post(reverse("logout"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_both_roles_reach_their_dashboard(self):
        for user in (self.ana, self.boss):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

    def test_valid_profile_edit_saves(self):
        self.client.force_login(self.ana)
        resp = self.client.post(reverse("profile_edit"), self.profile_data(first_name="Anna"), follow=True)
        self.assertContains(resp, "Your profile was updated.")
        self.ana.refresh_from_db()
        self.assertEqual(self.ana.first_name, "Anna")

    def test_invalid_profile_edit_is_rejected(self):
        self.client.force_login(self.ana)
        for overrides in ({"first_name": ""}, {"email": "not-an-email"}, {"email": "BEN@x.com"}):
            with self.subTest(overrides=overrides):
                resp = self.client.post(reverse("profile_edit"), self.profile_data(**overrides))
                self.assertContains(resp, "Please fix the errors")
        self.ana.refresh_from_db()
        self.assertEqual(self.ana.email, "ana@x.com")

    def test_profile_edit_cannot_change_role_username_or_other_users(self):
        self.client.force_login(self.ana)
        self.client.post(reverse("profile_edit"), self.profile_data(
            role=User.Role.HOUSEHOLD_ADMIN, username="hacker", is_superuser="on",
            is_staff="on", pk=self.ben.pk, id=self.ben.pk,
        ))
        self.ana.refresh_from_db()
        self.ben.refresh_from_db()
        self.assertEqual(self.ana.username, "ana")
        self.assertEqual(self.ana.role, User.Role.HOUSEHOLD_USER)
        self.assertFalse(self.ana.is_superuser or self.ana.is_staff)
        self.assertEqual(self.ben.first_name, "Ben")