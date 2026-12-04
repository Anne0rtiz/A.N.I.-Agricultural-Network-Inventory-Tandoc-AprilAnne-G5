"""Create demo accounts, machines and sample activity so the app can be tried (and graded) right away.

Usage:  python manage.py seed_demo
Safe to run more than once (it runs on every deploy from build.sh): accounts and machines
are created only if missing, and the sample drop-offs / rentals / reservations are added
only while the demo cooperative has no crop drop-offs yet.
"""
from datetime import time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import Cooperative, User
from machinery.models import Machine, Reservation
from proxylog.models import CropDeposit, EquipmentRental

PASSWORD = "AniDemo#2026"


class Command(BaseCommand):
    help = "Create demo cooperative, admin, farmers, machinery and sample transactions."

    @transaction.atomic
    def handle(self, *args, **options):
        coop, _ = Cooperative.objects.get_or_create(
            name="Demo Farmers Cooperative", defaults={"location": "Cebu, Philippines"}
        )
        admin = self._user("demo_admin", "Dana", "Admin", User.Role.ADMIN, coop, "09170000001")
        farmer1 = self._user("demo_farmer1", "Fidel", "Farmer", User.Role.FARMER, coop, "09170000002")
        farmer2 = self._user("demo_farmer2", "Flora", "Farmer", User.Role.FARMER, coop, "09170000003")

        machines = [
            ("Kubota L5018 Tractor", Machine.MachineType.TRACTOR, "50 HP 4WD tractor.", "450.00"),
            ("Combine Harvester", Machine.MachineType.HARVESTER, "Rice combine harvester.", "900.00"),
            ("Rice Thresher", Machine.MachineType.THRESHER, "Portable thresher.", "150.00"),
            ("Water Pump 4in", Machine.MachineType.PUMP, "Diesel irrigation pump.", "0.00"),
            ("Knapsack Sprayer", Machine.MachineType.SPRAYER, "16 L power sprayer.", "60.00"),
        ]
        by_name = {}
        for name, kind, desc, rate in machines:
            machine, _ = Machine.objects.get_or_create(
                cooperative=coop,
                name=name,
                defaults={"machine_type": kind, "description": desc, "hourly_rate": rate,
                          "created_by": admin},
            )
            by_name[name] = machine

        if CropDeposit.objects.filter(cooperative=coop).exists():
            note = "sample activity already present"
        else:
            self._sample_activity(coop, admin, farmer1, farmer2, by_name)
            note = "sample drop-offs, rentals and reservations added"

        self.stdout.write(self.style.SUCCESS(
            f"Demo data ready ({note}). Join code: {coop.join_code} | "
            f"password for all demo users: {PASSWORD}"
        ))

    def _user(self, username, first, last, role, coop, phone):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"first_name": first, "last_name": last, "email": f"{username}@example.com",
                      "role": role, "cooperative": coop, "contact_number": phone},
        )
        if created:
            user.set_password(PASSWORD)
            user.save()
        return user

    def _sample_activity(self, coop, admin, farmer1, farmer2, machines):
        now = timezone.now()
        today = timezone.localdate()

        deposits = [
            (farmer1, CropDeposit.CropType.RICE, "420.50", "A", 12, "Dry palay, 9 sacks"),
            (farmer1, CropDeposit.CropType.CORN, "180.00", "B", 9, ""),
            (farmer1, CropDeposit.CropType.RICE, "365.00", "A", 4, "Second harvest"),
            (farmer1, CropDeposit.CropType.VEGETABLES, "45.25", "A", 1, "Eggplant and okra"),
            (farmer2, CropDeposit.CropType.RICE, "510.00", "B", 11, ""),
            (farmer2, CropDeposit.CropType.COCONUT, "260.00", "A", 7, "Copra"),
            (farmer2, CropDeposit.CropType.BANANA, "95.50", "C", 3, "Saba, some bruised"),
            (farmer2, CropDeposit.CropType.CORN, "150.75", "A", 2, ""),
        ]
        for farmer, crop, kg, grade, days_ago, notes in deposits:
            CropDeposit.objects.create(
                cooperative=coop, farmer=farmer, logged_by=admin, crop_type=crop,
                weight_kg=Decimal(kg), grade=grade, notes=notes,
                deposited_at=now - timedelta(days=days_ago, hours=2),
            )

        # Finished rentals (history) ...
        finished = [
            (farmer1, "Kubota L5018 Tractor", 8, "4.0", "4.5"),
            (farmer2, "Rice Thresher", 6, "3.0", "2.5"),
            (farmer2, "Water Pump 4in", 5, "6.0", "6.0"),
        ]
        for farmer, machine_name, days_ago, expected, used in finished:
            start = now - timedelta(days=days_ago, hours=6)
            EquipmentRental.objects.create(
                cooperative=coop, farmer=farmer, machine=machines[machine_name], logged_by=admin,
                start_at=start, expected_hours=Decimal(expected),
                returned_at=start + timedelta(hours=float(used)),
                status=EquipmentRental.Status.RETURNED,
            )
        # ... and one machine currently out, so "Log return" can be demonstrated.
        EquipmentRental.objects.create(
            cooperative=coop, farmer=farmer1, machine=machines["Knapsack Sprayer"], logged_by=admin,
            start_at=now - timedelta(hours=1), expected_hours=Decimal("3.0"),
            status=EquipmentRental.Status.ACTIVE, notes="Spraying north paddy",
        )

        Reservation.objects.create(
            farmer=farmer1, machine=machines["Combine Harvester"], date=today - timedelta(days=10),
            start_time=time(7, 0), end_time=time(11, 0), field_location="Sitio Lower, Lot 4",
            purpose="Harvest wet-season palay", status=Reservation.Status.COMPLETED,
            reviewed_by=admin, reviewed_at=now - timedelta(days=12),
        )
        Reservation.objects.create(
            farmer=farmer2, machine=machines["Combine Harvester"], date=today + timedelta(days=3),
            start_time=time(8, 0), end_time=time(12, 0), field_location="Barangay Uno, Lot 7",
            purpose="Harvest 1.5 ha of palay", status=Reservation.Status.APPROVED,
            reviewed_by=admin, reviewed_at=now, admin_remarks="Approved. Bring fuel.",
        )
        Reservation.objects.create(
            farmer=farmer1, machine=machines["Kubota L5018 Tractor"], date=today + timedelta(days=5),
            start_time=time(6, 0), end_time=time(10, 0), field_location="Sitio Lower, Lot 4",
            purpose="Land preparation for next planting", status=Reservation.Status.PENDING,
        )
        Reservation.objects.create(
            farmer=farmer2, machine=machines["Rice Thresher"], date=today + timedelta(days=1),
            start_time=time(13, 0), end_time=time(16, 0), field_location="Barangay Uno, Lot 7",
            purpose="Threshing after harvest", status=Reservation.Status.REJECTED,
            reviewed_by=admin, reviewed_at=now,
            admin_remarks="Thresher is booked for cooperative maintenance that day.",
        )
