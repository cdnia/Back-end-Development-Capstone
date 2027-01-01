from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Concert, ConcertAttending


class BandWebsiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.fan = User.objects.create_user(
            username="testfan",
            password="LabTesting!123",
        )

        cls.other_fan = User.objects.create_user(
            username="otherfan",
            password="LabTesting!456",
        )

        cls.admin = User.objects.create_superuser(
            username="testadmin",
            email="testadmin@example.com",
            password="LabAdmin!123",
        )

        cls.concert = Concert.objects.create(
            concert_name="Test Concert",
            duration=2,
            city="Test City",
            date=date(2027, 2, 15),
        )

    def test_public_pages(self):
        response = self.client.get(reverse("index"))
        self.assertContains(response, "Djirection")

        response = self.client.get(reverse("songs"))

        self.assertContains(
            response,
            "duis faucibus accumsan odio curabitur convallis",
        )

        self.assertContains(response, "Morbi non lectus")
        self.assertEqual(len(response.context["songs"]), 1)

        response = self.client.get(reverse("photos"))

        self.assertContains(response, "Washington")
        self.assertEqual(len(response.context["photos"]), 1)

    def test_signup_and_duplicate(self):
        password = "  LabSignup!123  "

        response = self.client.post(
            reverse("signup"),
            {
                "username": "newfan",
                "password": password,
            },
        )

        self.assertRedirects(response, reverse("index"))

        user = User.objects.get(username="newfan")

        self.assertTrue(user.check_password(password))
        self.assertNotEqual(user.password, password)

        self.assertEqual(
            self.client.session["_auth_user_id"],
            str(user.pk),
        )

        self.client.logout()

        response = self.client.post(
            reverse("signup"),
            {
                "username": "newfan",
                "password": "Different!123",
            },
        )

        self.assertContains(response, "user already exist")

        self.assertEqual(
            User.objects.filter(username="newfan").count(),
            1,
        )

        self.assertNotIn("_auth_user_id", self.client.session)

        response = self.client.post(
            reverse("login"),
            {
                "username": "newfan",
                "password": password,
            },
        )

        self.assertRedirects(response, reverse("index"))

    def test_login_and_logout(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "testfan",
                "password": "incorrect",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

        response = self.client.post(
            reverse("login"),
            {
                "username": "testfan",
                "password": "LabTesting!123",
            },
        )

        self.assertRedirects(response, reverse("index"))

        self.assertRedirects(
            self.client.get(reverse("logout")),
            reverse("login"),
        )

        self.assertNotIn("_auth_user_id", self.client.session)

    def test_anonymous_concert_access(self):
        self.assertRedirects(
            self.client.get(reverse("concerts")),
            reverse("login"),
        )

        detail = reverse(
            "concert_detail",
            args=[self.concert.pk],
        )

        self.assertRedirects(
            self.client.get(detail),
            reverse("login"),
        )

        response = self.client.post(
            reverse("concert_attendee"),
            {
                "concert_id": self.concert.pk,
                "attendee_choice": "Attending",
            },
        )

        self.assertRedirects(response, reverse("index"))
        self.assertFalse(ConcertAttending.objects.exists())

    def test_attendance_updates_and_user_isolation(self):
        self.client.force_login(self.fan)

        url = reverse("concert_attendee")

        for status in ("Attending", "Not Attending"):
            response = self.client.post(
                url,
                {
                    "concert_id": self.concert.pk,
                    "attendee_choice": status,
                },
            )

            self.assertRedirects(
                response,
                reverse("concerts"),
            )

            record = ConcertAttending.objects.get(
                concert=self.concert,
                user=self.fan,
            )

            self.assertEqual(record.attending, status)

        self.assertEqual(
            ConcertAttending.objects.count(),
            1,
        )

        self.client.force_login(self.other_fan)

        response = self.client.get(reverse("concerts"))

        self.assertEqual(
            response.context["concerts"][0]["status"],
            "-",
        )

    def test_invalid_attendance(self):
        self.client.force_login(self.fan)

        response = self.client.post(
            reverse("concert_attendee"),
            {
                "concert_id": self.concert.pk,
                "attendee_choice": "Invalid",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(ConcertAttending.objects.exists())

        response = self.client.get(
            reverse("concert_detail", args=[999999]),
        )

        self.assertEqual(response.status_code, 404)

    def test_admin_concert_crud(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("admin:concert_concert_add"),
            {
                "concert_name": "Admin Test Concert",
                "duration": 3,
                "city": "Test City",
                "date": "2027-02-20",
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 302)

        concert = Concert.objects.get(
            concert_name="Admin Test Concert",
        )

        response = self.client.post(
            reverse(
                "admin:concert_concert_change",
                args=[concert.pk],
            ),
            {
                "concert_name": "Updated Test Concert",
                "duration": 4,
                "city": "Updated City",
                "date": "2027-02-21",
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 302)

        concert.refresh_from_db()

        self.assertEqual(
            concert.concert_name,
            "Updated Test Concert",
        )

        self.assertEqual(concert.duration, 4)

        response = self.client.post(
            reverse(
                "admin:concert_concert_delete",
                args=[concert.pk],
            ),
            {"post": "yes"},
        )

        self.assertEqual(response.status_code, 302)

        self.assertFalse(
            Concert.objects.filter(pk=concert.pk).exists(),
        )
