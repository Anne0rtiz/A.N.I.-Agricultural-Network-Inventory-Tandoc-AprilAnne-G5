"""File storage that keeps uploaded files in the database (accounts.StoredFile).

Used for profile photos so they survive redeploys on hosting platforms whose disk is
temporary (Render free plan). Files are served by accounts.views.media_file.
"""
import mimetypes

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible
from django.utils.encoding import filepath_to_uri


@deconstructible
class DatabaseStorage(Storage):
    def _model(self):
        from .models import StoredFile

        return StoredFile

    def _open(self, name, mode="rb"):
        stored = self._model().objects.filter(name=name).first()
        if stored is None:
            raise FileNotFoundError(name)
        return ContentFile(bytes(stored.content), name=name)

    def _save(self, name, content):
        if hasattr(content, "seek"):
            content.seek(0)
        data = content.read()
        if isinstance(data, str):
            data = data.encode()
        content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        self._model().objects.create(
            name=name, content=data, size=len(data), content_type=content_type
        )
        return name

    def delete(self, name):
        self._model().objects.filter(name=name).delete()

    def exists(self, name):
        return self._model().objects.filter(name=name).exists()

    def size(self, name):
        stored = self._model().objects.filter(name=name).only("size").first()
        if stored is None:
            raise FileNotFoundError(name)
        return stored.size

    def url(self, name):
        return f"/{settings.MEDIA_URL.strip('/')}/{filepath_to_uri(name)}"

    def get_created_time(self, name):
        stored = self._model().objects.filter(name=name).only("created_at").first()
        if stored is None:
            raise FileNotFoundError(name)
        return stored.created_at

    get_modified_time = get_created_time
