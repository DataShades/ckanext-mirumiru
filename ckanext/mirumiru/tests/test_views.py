import ipaddress
import json
import socket

import pytest
import responses

import ckan.plugins.toolkit as tk
from ckan.tests import factories, helpers

from ckanext.mirumiru.views import _is_safe_to_proxy

JSON_BODY = json.dumps({"a": "foo", "b": 42})


class TestIsSafeToProxy:
    @pytest.mark.parametrize(
        "url",
        [
            "http://127.0.0.1/secret",
            "http://localhost/secret",
            "http://169.254.169.254/latest/meta-data/",
            "http://10.0.0.5/internal",
            "ftp://example.com/file.txt",
            "file:///etc/passwd",
            "not-a-url",
        ],
    )
    def test_rejects_unsafe_urls(self, url):
        assert _is_safe_to_proxy(url) is False

    def test_allows_public_http_url(self, monkeypatch):
        # Avoid depending on real DNS resolution in tests.
        monkeypatch.setattr(
            "ckanext.mirumiru.views.socket.getaddrinfo",
            lambda *a, **k: [
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))
            ],
        )

        assert _is_safe_to_proxy("http://example.com/file.json") is True


@pytest.mark.usefixtures("clean_db", "with_plugins", "with_request_context")
@pytest.mark.ckan_config("ckan.plugins", "mirumiru_view")
class TestProxyView:
    @pytest.fixture(autouse=True)
    def initial_data(self):
        self.url = "http://example.com/static/example.json"
        self.dataset = factories.Dataset()
        self.resource = factories.Resource(package_id=self.dataset["id"], url=self.url)

    @pytest.fixture(autouse=True)
    def mock_dns(self, monkeypatch):
        # Resolve every hostname to a fake public address, and let literal IPs
        # resolve to themselves, so the safety check runs deterministically
        # without hitting real DNS.
        def _fake_getaddrinfo(host, *a, **k):
            try:
                ipaddress.ip_address(host)
                addr = host
            except ValueError:
                addr = "93.184.216.34"
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (addr, 0))]

        monkeypatch.setattr(
            "ckanext.mirumiru.views.socket.getaddrinfo", _fake_getaddrinfo
        )

    def _proxy_url(self, **overrides):
        params = {"resource_id": self.resource["id"]}
        params.update(overrides)
        return tk.url_for("mirumiru.proxy_view", **params)

    def test_missing_resource_id_is_rejected(self, app):
        resp = app.get(tk.url_for("mirumiru.proxy_view"))

        assert resp.status_code == 404

    def test_unknown_resource_is_rejected(self, app):
        resp = app.get(self._proxy_url(resource_id="does-not-exist"))

        assert resp.status_code == 404

    def test_private_resource_is_forbidden_for_anonymous(self, app):
        org = factories.Organization()
        dataset = factories.Dataset(owner_org=org["id"], private=True)
        resource = factories.Resource(package_id=dataset["id"], url=self.url)

        resp = app.get(tk.url_for("mirumiru.proxy_view", resource_id=resource["id"]))

        assert resp.status_code == 403

    def test_local_resource_url_is_rejected(self, app):
        resource = factories.Resource(
            package_id=self.dataset["id"], url="http://127.0.0.1/secret"
        )

        resp = app.get(tk.url_for("mirumiru.proxy_view", resource_id=resource["id"]))

        assert resp.status_code == 409

    @responses.activate
    def test_successful_proxy_forces_text_plain(self, app):
        responses.add(
            responses.HEAD, self.url, content_type="application/json", body=JSON_BODY
        )
        responses.add(
            responses.GET, self.url, content_type="application/json", body=JSON_BODY
        )

        resp = app.get(self._proxy_url())

        assert resp.status_code == 200
        # The upstream's Content-Type is never trusted/forwarded.
        assert resp.content_type == "text/plain; charset=utf-8"
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert JSON_BODY.encode() in resp.data

    @responses.activate
    def test_upstream_http_error_is_surfaced_as_409(self, app):
        responses.add(responses.HEAD, self.url, status=404)
        responses.add(responses.GET, self.url, status=404)

        resp = app.get(self._proxy_url())

        assert resp.status_code == 409

    @responses.activate
    def test_view_file_url_overrides_resource_url(self, app):
        alt_url = "http://example.org/other.json"
        resource_view = helpers.call_action(
            "resource_view_create",
            resource_id=self.resource["id"],
            view_type="mirumiru_view",
            title="Mirumiru Viewer",
            file_url=alt_url,
        )

        responses.add(responses.HEAD, alt_url, content_type="text/plain", body="alt content")
        responses.add(responses.GET, alt_url, content_type="text/plain", body="alt content")

        resp = app.get(self._proxy_url(view_id=resource_view["id"]))

        assert resp.status_code == 200
        assert b"alt content" in resp.data
