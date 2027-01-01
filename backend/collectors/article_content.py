"""Retrieve readable text from public article URLs."""

import socket
from ipaddress import ip_address, ip_network
from time import monotonic

import httpx


MAX_PAGE_BYTES = 5_000_000
MAX_REDIRECTS = 5
PUBLIC_IPV6 = ip_network("2000::/3")
WEB_PORTS = {"http": 80, "https": 443}


class ArticleContentError(ValueError):
    """The article could not be retrieved or read."""


def _public_addresses(url: httpx.URL) -> list[str]:
    port = WEB_PORTS.get(url.scheme)
    if port is None or not url.host or url.userinfo or url.port not in (None, port):
        raise ArticleContentError("Use a public HTTP or HTTPS article URL with a standard port.")

    records = socket.getaddrinfo(url.raw_host.decode("ascii"), port, type=socket.SOCK_STREAM)
    addresses = list(dict.fromkeys(record[4][0] for record in records))
    for address in map(ip_address, addresses):
        if (not address.is_global or address.is_multicast or address.is_reserved
                or (address.version == 6 and address not in PUBLIC_IPV6)):
            raise ArticleContentError("The article URL must resolve to public IP addresses.")
    return addresses


def _remaining_time(deadline: float) -> float:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise ArticleContentError("Fetching the article timed out.")
    return remaining


def _read_text(response: httpx.Response, url: httpx.URL, deadline: float) -> str:
    media_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type not in {"text/html", "application/xhtml+xml", "text/plain"}:
        raise ArticleContentError("The article URL must return HTML or plain text.")
    if response.headers.get("content-encoding", "identity").lower() != "identity":
        raise ArticleContentError("The article server returned an unsupported content encoding.")

    body = bytearray()
    for chunk in response.iter_bytes():
        _remaining_time(deadline)
        if len(body) + len(chunk) > MAX_PAGE_BYTES:
            raise ArticleContentError("The article exceeds the 5 MB download limit.")
        body.extend(chunk)

    if media_type == "text/plain":
        text = body.decode(response.encoding or "utf-8", errors="replace")
    else:
        from trafilatura import extract

        text = extract(bytes(body), url=str(url), include_comments=False) or ""

    if not (text := text.strip()):
        raise ArticleContentError("No readable article text was found at this URL.")
    return text


def _fetch_page(url: httpx.URL, deadline: float) -> str | httpx.URL:
    _remaining_time(deadline)
    addresses = _public_addresses(url)
    hostname = url.raw_host.decode("ascii")
    headers = {"Host": url.netloc.decode("ascii"), "User-Agent": "MorningDigest/0.1",
               "Accept-Encoding": "identity"}

    with httpx.Client(trust_env=False) as client:
        for address in addresses:
            # Connect to the checked IP and use the article hostname for TLS verification.
            try:
                with client.stream(
                    "GET", url.copy_with(host=address), headers=headers,
                    extensions={"sni_hostname": hostname}, timeout=min(10, _remaining_time(deadline)),
                    follow_redirects=False,
                ) as response:
                    if response.has_redirect_location:
                        return url.join(response.headers["location"])
                    response.raise_for_status()
                    return _read_text(response, url, deadline)
            except (httpx.ConnectError, httpx.ConnectTimeout):
                continue

    raise ArticleContentError("Could not connect to the article server.")


def fetch_article_text(url: str) -> str:
    """Fetch a public HTML or plain-text article and return its main text."""
    deadline = monotonic() + 20
    try:
        page = httpx.URL(url)
        for _ in range(MAX_REDIRECTS + 1):
            result = _fetch_page(page, deadline)
            if isinstance(result, str):
                return result
            page = result
    except httpx.HTTPStatusError as exc:
        raise ArticleContentError(f"The article server returned HTTP {exc.response.status_code}.") from exc
    except (httpx.InvalidURL, httpx.HTTPError, OSError) as exc:
        raise ArticleContentError("Could not retrieve the article from this URL.") from exc

    raise ArticleContentError("The article URL redirected too many times.")
