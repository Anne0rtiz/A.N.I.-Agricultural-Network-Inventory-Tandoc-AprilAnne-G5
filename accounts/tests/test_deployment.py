"""Tests for the deployment (PD4) changes: DATABASE_URL parsing and DB-backed uploads."""
import io

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.test import TestCase
from PIL import Image

from accounts.models import Cooperative, StoredFile, User
from config.settings import database_from_url


def png_bytes():
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), (40, 120, 60)).save(buffer, format="PNG")
    return buffer.getvalue()


class DatabaseUrlTests(TestCase):
    def test_supabase_pooler_url_is_parsed(self):
        db = database_from_url(
            "postgresql://postgres.abcd:p%40ss%23word@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres"
        )
        self.assertEqual(db["USER"], "postgres.abcd")
        self.assertEqual(db["PASSWORD"], "p@ss#word")
        self.assertEqual(db["HOST"], "aws-0-ap-southeast-1.pooler.supabase.com")
        self.assertEqual(db["PORT"], "5432")
        self.assertEqual(db["NAME"], "postgres")
        self.assertEqual(db["SSLMODE"], "require")

    def test_sslmode_from_query_string(self):
        db = database_from_url("postgres://u:p@localhost/ani_db?sslmode=disable")
        self.assertEqual(db["SSLMODE"], "disable")
        self.assertEqual(db["PORT"], "5432")


class DatabaseStorageTests(TestCase):
    def setUp(self):
        coop = Cooperative.objects.create(name="Storage Coop")
        self.user = User.objects.create_user(
            username="photo_user", email="photo@example.com", password="Pass#12345",
            role=User.Role.FARMER, cooperative=coop,
        )

    def test_profile_photo_is_saved_in_database_and_served(self):
        self.user.profile_photo.save("me.png", ContentFile(png_bytes()), save=True)
        name = self.user.profile_photo.name
        self.assertTrue(StoredFile.objects.filter(name=name).exists())
        self.assertTrue(default_storage.exists(name))
        self.assertEqual(self.user.profile_photo.url, f"/media/{name}")

        self.client.force_login(self.user)
        response = self.client.get(self.user.profile_photo.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(response.content, png_bytes())

    def test_same_name_gets_a_unique_name(self):
        first = default_storage.save("profile_photos/a.png", ContentFile(b"one"))
        second = default_storage.save("profile_photos/a.png", ContentFile(b"two"))
        self.assertNotEqual(first, second)
        self.assertEqual(default_storage.open(second).read(), b"two")

    def test_media_requires_login_and_unknown_file_is_404(self):
        name = default_storage.save("profile_photos/b.png", ContentFile(png_bytes()))
        response = self.client.get(f"/media/{name}")
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/media/profile_photos/missing.png").status_code, 404)
