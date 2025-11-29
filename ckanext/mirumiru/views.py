import logging

import requests
from urllib.parse import urlsplit
from flask import Blueprint, make_response, Response

import ckan.plugins.toolkit as tk

log = logging.getLogger(__name__)


mirumiru = Blueprint("mirumiru", __name__)


def proxy_resource(url: str) -> Response:
    parts = urlsplit(url)
    if not parts.scheme or not parts.netloc:
        return tk.abort(409, tk._("Invalid URL."))

    timeout = tk.config.get("ckan.resource_proxy.timeout")
    max_file_size = tk.config.get("ckan.resource_proxy.max_file_size")
    proxy = tk.config.get("ckan.download_proxy")
    proxies = {"http": proxy, "https": proxy} if proxy else None

    # user-requested chunk size
    req_chunk = tk.request.args.get("chunk_size", type=int)
    default_chunk = tk.config.get("ckan.resource_proxy.chunk_size", 128 * 1024)
    chunk_size = req_chunk if req_chunk else default_chunk

    headers = {"Range": tk.request.headers.get("Range")}

    try:
        did_get = False
        r = requests.head(url, timeout=timeout, proxies=proxies)
        if r.status_code in (400, 403, 405):
            r = requests.get(
                url, timeout=timeout, stream=True, headers=headers, proxies=proxies
            )
            did_get = True

        r.raise_for_status()

        if not did_get:
            r = requests.get(
                url, timeout=timeout, stream=True, headers=headers, proxies=proxies
            )

        content_type = r.headers.get("content-type")

        def generate():
            total = 0

            for chunk in r.iter_content(chunk_size=chunk_size):
                total += len(chunk)

                if total > max_file_size:
                    # raise tk.abort(409, detail="Content is too large to be proxied.")
                    log.warning(
                        "Proxying stopped: content exceeded max size (%s bytes)",
                        max_file_size,
                    )
                    break
                yield chunk

        result = Response(generate(), status=206, content_type=content_type)
        return result

    except requests.exceptions.HTTPError as error:
        details = "Could not proxy resource."
        if error.response is not None:
            details += f" Server responded with {error.response.status_code} {error.response.reason}"
        return tk.abort(409, detail=details)

    except requests.exceptions.ConnectionError as error:
        return tk.abort(
            502,
            detail=f"Could not proxy resource because a connection error occurred. {error}",
        )

    except requests.exceptions.Timeout:
        return tk.abort(
            504, detail="Could not proxy resource because the connection timed out."
        )


def proxy_view():
    url = tk.request.args.get("url")

    if not url:
        return tk.abort(404, tk._("No URL specified"))

    return proxy_resource(url)


mirumiru.add_url_rule("/mirumiru/proxy_view", view_func=proxy_view)
