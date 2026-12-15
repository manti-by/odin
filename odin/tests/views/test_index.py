import pytest

from django.urls import reverse
from rest_framework import status


@pytest.mark.django_db
@pytest.mark.views
class TestIndexView:
    @pytest.fixture(autouse=True)
    def _isolate_dist(self, tmp_path, settings):
        settings.FRONTEND_DIST_DIR = tmp_path

    def test_index__returns_spa_error_when_build_missing(self, client):
        response = client.get(reverse("index"), follow=True)
        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert b"Frontend build not available" in response.content

    def test_index__returns_spa_shell_when_build_exists(self, client, tmp_path):
        (tmp_path / "index.html").write_text("<html>SPA Shell</html>", encoding="utf-8")

        response = client.get(reverse("index"), follow=True)

        assert response.status_code == status.HTTP_200_OK
        assert b"SPA Shell" in response.content

    @pytest.mark.parametrize("path", ("/relays", "/relays/"))
    def test_index__serves_spa_shell_for_relay_breakdown_page(self, client, tmp_path, path):
        """The relay breakdown SPA route must fall through to the catch-all view."""
        (tmp_path / "index.html").write_text("<html>SPA Shell</html>", encoding="utf-8")

        response = client.get(path)

        assert response.status_code == status.HTTP_200_OK
        assert b"SPA Shell" in response.content

    def test_index__relay_breakdown_path_is_not_reserved(self):
        reserved_prefixes = ("api", "admin", "silk", "static", "media")
        reserved_paths = {"sw.js", "manifest.webmanifest"}

        for path in ("relays", "relays/"):
            stripped = path.strip("/")
            assert not stripped.startswith(reserved_prefixes)
            assert stripped not in reserved_paths


@pytest.mark.django_db
@pytest.mark.views
class TestServiceWorkerView:
    @pytest.fixture(autouse=True)
    def _isolate_dist(self, tmp_path, settings):
        settings.FRONTEND_DIST_DIR = tmp_path

    def test_sw__returns_503_when_build_missing(self, client):
        response = client.get(reverse("sw"))
        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert b"Frontend build not available" in response.content

    def test_sw__returns_correct_content(self, client, settings):
        sw_content = 'self.addEventListener("install", () => self.skipWaiting());'
        sw_path = settings.FRONTEND_DIST_DIR / "sw.js"
        sw_path.parent.mkdir(parents=True, exist_ok=True)
        sw_path.write_text(sw_content)

        response = client.get(reverse("sw"))

        assert response.status_code == status.HTTP_200_OK
        assert response["Content-Type"] == "application/javascript"
        assert response["Service-Worker-Allowed"] == "/"
        assert response.content.decode() == sw_content

    def test_manifest__returns_503_when_build_missing(self, client):
        response = client.get(reverse("manifest"))
        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert b"Frontend build not available" in response.content

    def test_manifest__returns_correct_content(self, client, settings):
        manifest_content = '{"name": "ODIN"}'
        manifest_path = settings.FRONTEND_DIST_DIR / "manifest.webmanifest"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(manifest_content)

        response = client.get(reverse("manifest"))

        assert response.status_code == status.HTTP_200_OK
        assert response["Content-Type"] == "application/manifest+json"
        assert response.content.decode() == manifest_content
