"""The deploy runs `seed_demo` on every build, so it must be repeatable."""
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from accounts.models import User
from machinery.models import Machine, Reservation
from proxylog.models import CropDeposit, EquipmentRental


class SeedDemoTests(TestCase):
    def test_seed_creates_test_accounts_and_sample_data_once(self):
        call_command("seed_demo", stdout=StringIO())
        counts = (
            User.objects.count(), Machine.objects.count(), CropDeposit.objects.count(),
            EquipmentRental.objects.count(), Reservation.objects.count(),
        )
        self.assertEqual(counts, (3, 5, 8, 4, 4))
        self.assertEqual(EquipmentRental.objects.filter(status="active").count(), 1)

        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(
            counts,
            (User.objects.count(), Machine.objects.count(), CropDeposit.objects.count(),
             EquipmentRental.objects.count(), Reservation.objects.count()),
        )

    def test_demo_accounts_can_log_in(self):
        call_command("seed_demo", stdout=StringIO())
        for username in ("demo_admin", "demo_farmer1"):
            self.assertTrue(self.client.login(username=username, password="AniDemo#2026"))
            response = self.client.get("/dashboard/", follow=True)
            self.assertEqual(response.status_code, 200)
            self.client.logout()
