from django.contrib.auth import get_user_model
from django.test import TestCase


class DemoAuthenticationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.member = user_model.objects.create_user(username="member", password="member-password")
        cls.admin = user_model.objects.create_superuser(username="admin", password="admin-password")

    def test_home_requires_login(self):
        response = self.client.get("/")

        self.assertRedirects(response, "/accounts/login/?next=/")

    def test_login_and_home(self):
        self.assertTrue(self.client.login(username="member", password="member-password"))

        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'href="/admin/">Manage users')

    def test_admin_can_open_builtin_user_admin(self):
        self.assertTrue(self.client.login(username="admin", password="admin-password"))

        response = self.client.get("/admin/auth/user/add/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(self.client.get("/"), 'href="/admin/">Manage users')

    def test_api_returns_json_unauthorized(self):
        response = self.client.post("/extract", data="{}", content_type="application/json")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"], "Sign in required.")
