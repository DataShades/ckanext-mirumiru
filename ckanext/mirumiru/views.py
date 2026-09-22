from __future__ import annotations

import ipaddress
import logging
import socket
from urllib.parse import urlsplit

import requests
from flask import Blueprint, Response

import ckan.plugins.toolkit as tk
from ckan import types

from ckanext.mirumiru import const

log = logging.getLogger(__name__)


mirumiru = Blueprint("mirumiru", __name__)


def _build_context() -> types.Context:
    return {
        "user": tk.current_user.name,  # type: ignore
        "auth_user_obj": tk.current_user,
    }


def _resolve_resource_url(resource_id: str, view_id: str | None) -> str | None:
    """Resolve the URL to proxy for a resource.

    Goes through the standard CKAN actions so the normal read-permission
    checks (private datasets, draft state, etc.) apply to this endpoint too,
    instead of trusting a caller-supplied URL directly.
    """
    resource = tk.get_action("resource_show")(_build_context(), {"id": resource_id})

    if view_id:
        resource_view = tk.get_action("resource_view_show")(
            _build_context(), {"id": view_id}
        )
        if resource_view.get("resource_id") == resource_id:
            file_url = resource_view.get("file_url")
            if file_url:
                return file_url

    return resource.get("url")


def _is_safe_to_proxy(url: str) -> bool:
    """Reject anything that isn't a plain http(s) URL resolving to a public host.

    Prevents this endpoint from being used to reach loopback/link-local/private
    network addresses (cloud metadata services, internal admin UIs, etc).
    """
    parts = urlsplit(url)

    if parts.scheme not in ("http", "https") or not parts.hostname:
        return False

    try:
        addrinfo = socket.getaddrinfo(parts.hostname, None)
    except socket.gaierror:
        return False

    for family, _type, _proto, _canonname, sockaddr in addrinfo:
        if family not in (socket.AF_INET, socket.AF_INET6):
            continue

        ip = ipaddress.ip_address(sockaddr[0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            return False

    return True


def proxy_resource(url: str) -> Response:
    if not _is_safe_to_proxy(url):
        return tk.abort(409, tk._("This URL cannot be proxied."))

    timeout = tk.config.get("ckan.resource_proxy.timeout") or const.DEFAULT_PROXY_TIMEOUT
    max_file_size = (
        tk.config.get("ckan.resource_proxy.max_file_size")
        or const.DEFAULT_PROXY_MAX_FILE_SIZE
    )
    proxy = tk.config.get("ckan.download_proxy")
    proxies = {"http": proxy, "https": proxy} if proxy else None

    # user-requested chunk size
    req_chunk = tk.request.args.get("chunk_size", type=int)
    default_chunk = (
        tk.config.get("ckan.resource_proxy.chunk_size") or const.DEFAULT_PROXY_CHUNK_SIZE
    )
    chunk_size = req_chunk if req_chunk else default_chunk

    headers = {}
    range_header = tk.request.headers.get("Range")
    if range_header:
        headers["Range"] = range_header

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

        def generate():
            total = 0

            for chunk in r.iter_content(chunk_size=chunk_size):
                total += len(chunk)

                if total > max_file_size:
                    log.warning(
                        "Proxying stopped: content exceeded max size (%s bytes)",
                        max_file_size,
                    )
                    break
                yield chunk

        # Mirumiru only ever renders proxied content as escaped text inside a
        # <pre><code> block, so the upstream Content-Type is never honoured:
        # reflecting it as-is would let a remote server serve HTML/JS that
        # gets executed in the CKAN origin (session-cookie theft, etc).
        result = Response(generate(), status=r.status_code, content_type="text/plain; charset=utf-8")
        result.headers["Content-Disposition"] = "inline"
        result.headers["X-Content-Type-Options"] = "nosniff"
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
    resource_id = tk.request.args.get("resource_id")
    view_id = tk.request.args.get("view_id")

    if not resource_id:
        return tk.abort(404, tk._("No resource specified"))

    try:
        url = _resolve_resource_url(resource_id, view_id)
    except tk.ObjectNotFound:
        return tk.abort(404, tk._("Resource not found"))
    except tk.NotAuthorized:
        return tk.abort(403, tk._("Not authorized to access this resource"))

    if not url:
        return tk.abort(404, tk._("Resource has no URL to proxy"))

    return proxy_resource(url)


mirumiru.add_url_rule("/mirumiru/proxy_view", view_func=proxy_view)
