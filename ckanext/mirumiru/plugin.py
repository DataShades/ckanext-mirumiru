from urllib.parse import urlparse

import ckan.lib.datapreview as datapreview
import ckan.plugins as plugins
import ckan.plugins.toolkit as tk

from ckan import types

from ckanext.mirumiru import const
from ckanext.mirumiru.schema import get_preview_schema


@tk.blanket.blueprints
class MirumiruPlugin(plugins.SingletonPlugin):
    plugins.implements(plugins.IConfigurer)
    plugins.implements(plugins.IResourceView)

    # IConfigurer

    def update_config(self, config_):
        tk.add_template_directory(config_, "templates")
        tk.add_public_directory(config_, "public")
        tk.add_resource("assets", "mirumiru")

    # IResourceView

    def info(self):
        return {
            "name": "mirumiru_view",
            "title": "Mirumiru Viewer",
            "icon": "fa fa-eye",
            "iframed": False,
            "always_available": True,
            "default_title": "Mirumiru Viewer",
            "schema": get_preview_schema(),
        }

    def can_view(self, data_dict):
        resource = data_dict.get("resource")

        if not resource:
            return False

        return resource.get("format", "").lower() in const.SUPPORTED_FORMATS

    def view_template(self, context: types.Context, data_dict: types.DataDict) -> str:
        return "mirumiru/mirumiru_view.html"

    def form_template(self, context: types.Context, data_dict: types.DataDict) -> str:
        return "mirumiru/mirumiru_form.html"

    def setup_template_variables(
        self, context: types.Context, data_dict: types.DataDict
    ) -> dict[str, str]:
        data_dict["resource_view"].setdefault("title", "Mirumiru Viewer")

        resource = data_dict["resource"]
        resource_view = data_dict["resource_view"]

        file_url = resource_view.get("file_url", "")
        language = resource_view.get("language", "")
        resource_url = resource["url"]

        data_dict.update(
            {
                "resource_format": (language or resource.get("format") or "").lower(),
                "resource_url": self.get_proxified_resource_url(
                    resource, resource_view, file_url or resource_url
                ),
            }
        )

        return {}

    def get_proxified_resource_url(
        self,
        resource: types.DataDict,
        resource_view: types.DataDict,
        file_url: str,
        proxy_schemes: tuple[str, str] = ("http", "https"),
    ):
        ckan_url = tk.config.get("ckan.site_url")
        compare_domains = datapreview.compare_domains

        if (
            not compare_domains([ckan_url, file_url])
            and urlparse(file_url).scheme in proxy_schemes
        ):
            file_url = tk.h.url_for(
                "mirumiru.proxy_view",
                resource_id=resource["id"],
                view_id=resource_view.get("id"),
            )

        return file_url
