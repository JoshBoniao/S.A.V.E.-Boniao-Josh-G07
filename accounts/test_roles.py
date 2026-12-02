from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()
PW = "Sup3r-Secret-Pw!"


class RoleManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ana = User.objects.create_user("ana", "ana@x.com", PW)
        cls.ben = User.objects.create_user("ben", "ben@x.com", PW)
        cls.boss = User.objects.create_user("boss", "boss@x.com", PW, role=User.Role.HOUSEHOLD_ADMIN)
        cls.root = User.objects.create_superuser("root", "root@x.com", PW)

    def change(self, user, role):
        return self.client.post(reverse("user_role", args=[user.pk]), {"role": role}, follow=True)

    def test_iss03_admin_sees_users_and_household_user_is_blocked(self):
        self.client.force_login(self.boss)
        self.assertContains(self.client.get(reverse("user_list")), "ben")
        self.client.force_login(self.ana)
        self.assertEqual(self.client.get(reverse("user_list")).status_code, 403)

    def test_iss03_visitors_are_sent_to_login(self):
        resp = self.client.get(reverse("user_list"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("login"), resp["Location"])

    def test_iss03_admin_can_change_a_role(self):
        self.client.force_login(self.boss)
        resp = self.change(self.ben, User.Role.HOUSEHOLD_ADMIN)
        self.assertContains(resp, "ben is now a")
        self.ben.refresh_from_db()
        self.assertEqual(self.ben.role, User.Role.HOUSEHOLD_ADMIN)

    def test_iss03_household_user_cannot_change_roles(self):
        self.client.force_login(self.ana)
        resp = self.change(self.ana, User.Role.HOUSEHOLD_ADMIN)
        self.assertEqual(resp.status_code, 403)
        self.ana.refresh_from_db()
        self.assertEqual(self.ana.role, User.Role.HOUSEHOLD_USER)

    def test_iss03_cannot_change_own_role_or_a_superuser(self):
        self.client.force_login(self.boss)
        self.assertContains(self.change(self.boss, User.Role.HOUSEHOLD_USER), "cannot change your own role")
        self.assertContains(self.change(self.root, User.Role.HOUSEHOLD_USER), "Django admin site")
        self.boss.refresh_from_db()
        self.assertEqual(self.boss.role, User.Role.HOUSEHOLD_ADMIN)

    def test_iss03_invalid_role_unknown_user_and_get_are_rejected(self):
        self.client.force_login(self.boss)
        self.assertContains(self.change(self.ben, "superhero"), "Choose a valid role")
        self.assertEqual(self.client.post(reverse("user_role", args=[999999]), {"role": User.Role.HOUSEHOLD_ADMIN}).status_code, 404)
        self.assertEqual(self.client.get(reverse("user_role", args=[self.ben.pk])).status_code, 405)
        self.ben.refresh_from_db()
        self.assertEqual(self.ben.role, User.Role.HOUSEHOLD_USER)