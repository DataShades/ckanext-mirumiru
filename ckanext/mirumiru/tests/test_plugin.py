import pytest

from ckan.tests import factories

from ckanext.mirumiru.plugin import MirumiruPlugin


class TestCanView:
    def test_no_resource(self):
        assert MirumiruPlugin().can_view({}) is False

    def test_missing_format(self):
        assert MirumiruPlugin().can_view({"resource": {}}) is False

    @pytest.mark.parametrize(
        "fmt",
        [
            "json",
            "JSON",
            "py",
            "rb",
            "rs",
            "md",
            "yaml",
            "sql",
            "Dockerfile",
            "sh",
            "bash",
            "c",
            "h",
            "cpp",
            "hpp",
            "cc",
            "go",
            "toml",
            "properties",
            "graphql",
            "gql",
            "txt",
            "rdf",
            "ttl",
            "xhtml",
            "csv",
        ],
    )
    def test_supported_format(self, fmt):
        assert MirumiruPlugin().can_view({"resource": {"format": fmt}}) is True

    def test_unsupported_format(self):
        assert MirumiruPlugin().can_view({"resource": {"format": "pdf"}}) is False


@pytest.mark.usefixtures("clean_db", "with_plugins", "with_request_context")
@pytest.mark.ckan_config("ckan.plugins", "mirumiru_view")
class TestGetProxifiedResourceUrl:
    def test_same_domain_is_not_proxied(self, ckan_config):
        site_url = ckan_config["ckan.site_url"]
        dataset = factories.Dataset()
        resource = factories.Resource(
            package_id=dataset["id"], url=f"{site_url}/data/file.json"
        )

        result = MirumiruPlugin().get_proxified_resource_url(
            resource, {}, resource["url"]
        )

        assert result == resource["url"]

    def test_cross_domain_is_proxied(self):
        dataset = factories.Dataset()
        resource = factories.Resource(
            package_id=dataset["id"], url="http://example.com/file.json"
        )

        result = MirumiruPlugin().get_proxified_resource_url(
            resource, {"id": "some-view-id"}, resource["url"]
        )

        assert result != resource["url"]
        assert "mirumiru/proxy_view" in result
        assert resource["id"] in result
        assert "some-view-id" in result

    def test_non_http_scheme_is_not_proxied(self):
        dataset = factories.Dataset()
        resource = factories.Resource(
            package_id=dataset["id"], url="ftp://example.com/file.json"
        )

        result = MirumiruPlugin().get_proxified_resource_url(
            resource, {}, resource["url"]
        )

        assert result == resource["url"]

    def test_setup_template_variables_prefers_explicit_language(self):
        dataset = factories.Dataset()
        resource = factories.Resource(package_id=dataset["id"], format="txt")
        data_dict = {"resource": resource, "resource_view": {"language": "Python"}}

        MirumiruPlugin().setup_template_variables({}, data_dict)

        assert data_dict["resource_format"] == "python"

    def test_setup_template_variables_falls_back_to_resource_format(self):
        dataset = factories.Dataset()
        resource = factories.Resource(package_id=dataset["id"], format="JSON")
        data_dict = {"resource": resource, "resource_view": {}}

        MirumiruPlugin().setup_template_variables({}, data_dict)

        assert data_dict["resource_format"] == "json"
