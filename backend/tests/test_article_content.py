import socket
import unittest
from collections.abc import Callable
from unittest.mock import patch

import httpx
from fastmcp import Client

from collectors.article_content import ArticleContentError, fetch_article_text
from mcp_server.app import mcp


PUBLIC_IP = "93.184.216.34"
ARTICLE_URL = "https://news.example/article"
ARTICLE_HTML = """
<html><body><nav>Site navigation</nav><article>
  <h1>Robotics field report</h1>
  <p>Researchers tested a new robot on uneven terrain and found that the updated controller improved stability.</p>
  <p>The trial measured recovery across several conditions and the team shared its methods and results.</p>
</article></body></html>
"""


def mock_http(handler: Callable[[httpx.Request], httpx.Response]):
    client_class = httpx.Client
    transport = httpx.MockTransport(handler)
    return patch("collectors.article_content.httpx.Client",
                 side_effect=lambda **kwargs: client_class(transport=transport, **kwargs))


def resolve(host, port, *, type):
    address = "127.0.0.1" if host == "localhost" else PUBLIC_IP
    return [(socket.AF_INET, type, socket.IPPROTO_TCP, "", (address, port))]


class ArticleContentTests(unittest.IsolatedAsyncioTestCase):
    async def test_mcp_extracts_article_after_public_redirect(self):
        paths = []

        def respond(request):
            paths.append(request.url.path)
            self.assertEqual(request.url.host, PUBLIC_IP)
            self.assertEqual(request.headers["Host"], "news.example")
            self.assertEqual(request.extensions["sni_hostname"], "news.example")
            if request.url.path == "/article":
                return httpx.Response(302, headers={"Location": "/article/updated"})
            return httpx.Response(200, headers={"Content-Type": "text/html"}, text=ARTICLE_HTML)

        with patch("collectors.article_content.socket.getaddrinfo", side_effect=resolve), \
                mock_http(respond):
            async with Client(mcp) as client:
                result = await client.call_tool("get_article_content", {"url": ARTICLE_URL})

        self.assertEqual(paths, ["/article", "/article/updated"])
        self.assertIn("updated controller improved stability", result.structured_content["result"])
        self.assertNotIn("Site navigation", result.structured_content["result"])

    def test_private_redirect_is_rejected_before_fetch(self):
        requests = []

        def respond(request):
            requests.append(request.url.host)
            return httpx.Response(302, headers={"Location": "http://localhost/article"})

        with patch("collectors.article_content.socket.getaddrinfo", side_effect=resolve), \
                mock_http(respond):
            with self.assertRaisesRegex(ArticleContentError, "public IP addresses"):
                fetch_article_text(ARTICLE_URL)
        self.assertEqual(requests, [PUBLIC_IP])

    def test_rejects_oversized_and_non_text_responses(self):
        for media_type, error in [("text/plain", "download limit"), ("application/pdf", "HTML or plain text")]:
            with self.subTest(media_type=media_type):
                def respond(request):
                    return httpx.Response(200, headers={"Content-Type": media_type}, content=b"article")

                with patch("collectors.article_content.socket.getaddrinfo", side_effect=resolve), \
                        patch("collectors.article_content.MAX_PAGE_BYTES", 4), mock_http(respond):
                    with self.assertRaisesRegex(ArticleContentError, error):
                        fetch_article_text(ARTICLE_URL)
