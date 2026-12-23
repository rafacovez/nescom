from unittest.mock import patch

import requests
from django.test import TestCase
from wagtail.models import Page, Site

from home.blocks import ExternalWebsitePreviewBlock, GalleryBlock
from home.models import HomePage

RSS_SAMPLE = b"""<?xml version="1.0"?>
<rss version="2.0"><channel>
  <item><title>Uno</title><link>https://blog.test/uno</link>
    <pubDate>Mon, 01 Jan 2024 10:00:00 GMT</pubDate></item>
  <item><title>Dos</title><link>https://blog.test/dos</link>
    <pubDate>Tue, 02 Jan 2024 10:00:00 GMT</pubDate></item>
  <item><title>Tres</title><link>https://blog.test/tres</link>
    <pubDate>Wed, 03 Jan 2024 10:00:00 GMT</pubDate></item>
  <item><title>Cuatro</title><link>https://blog.test/cuatro</link>
    <pubDate>Thu, 04 Jan 2024 10:00:00 GMT</pubDate></item>
</channel></rss>"""

ATOM_SAMPLE = b"""<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry><title>Atom uno</title>
    <link rel="alternate" href="https://atom.test/uno"/>
    <published>2024-01-05T10:00:00Z</published></entry>
</feed>"""


class FakeRawResponse:
    def __init__(self, content):
        self._content = content

    def read(self, amt=None, decode_content=False):
        return self._content


class FakeResponse:
    def __init__(self, content):
        self.raw = FakeRawResponse(content)

    def raise_for_status(self):
        return None


class ExternalFeedReaderTests(TestCase):
    def setUp(self):
        from django.core.cache import cache

        cache.clear()

    @patch("home.feed_reader.requests.get")
    def test_rss_returns_three_newest_entries(self, mock_get):
        from home.feed_reader import get_feed_entries

        mock_get.return_value = FakeResponse(RSS_SAMPLE)

        entries = get_feed_entries("https://blog.test/feed.xml", limit=3)

        self.assertEqual([e["title"] for e in entries], ["Cuatro", "Tres", "Dos"])
        self.assertEqual(entries[0]["link"], "https://blog.test/cuatro")

    @patch("home.feed_reader.requests.get")
    def test_atom_entries_are_parsed(self, mock_get):
        from home.feed_reader import get_feed_entries

        mock_get.return_value = FakeResponse(ATOM_SAMPLE)

        entries = get_feed_entries("https://atom.test/feed", limit=3)

        self.assertEqual(entries[0]["title"], "Atom uno")
        self.assertEqual(entries[0]["link"], "https://atom.test/uno")

    @patch("home.feed_reader.requests.get")
    def test_network_failure_returns_empty_and_is_cached(self, mock_get):
        from home.feed_reader import get_feed_entries

        mock_get.side_effect = requests.ConnectionError("down")

        self.assertEqual(get_feed_entries("https://down.test/feed", limit=3), [])
        self.assertEqual(get_feed_entries("https://down.test/feed", limit=3), [])
        self.assertEqual(mock_get.call_count, 1)

    @patch("home.feed_reader.requests.get")
    def test_malformed_xml_returns_empty(self, mock_get):
        from home.feed_reader import get_feed_entries

        mock_get.return_value = FakeResponse(b"<rss><channel>")

        self.assertEqual(get_feed_entries("https://bad.test/feed", limit=3), [])

    @patch("home.feed_reader.requests.get")
    def test_successful_feed_is_cached(self, mock_get):
        from home.feed_reader import get_feed_entries

        mock_get.return_value = FakeResponse(RSS_SAMPLE)

        get_feed_entries("https://cache.test/feed", limit=3)
        get_feed_entries("https://cache.test/feed", limit=3)

        self.assertEqual(mock_get.call_count, 1)

    def test_no_url_returns_empty_without_request(self):
        from home.feed_reader import get_feed_entries

        with patch("home.feed_reader.requests.get") as mock_get:
            self.assertEqual(get_feed_entries("", limit=3), [])
            mock_get.assert_not_called()


class ExternalPreviewBlockTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        root = Page.get_first_root_node()
        cls.home = HomePage(title="Inicio externo")
        root.add_child(instance=cls.home)
        site = Site.objects.get(is_default_site=True)
        site.root_page = cls.home
        site.save()

    def setUp(self):
        from django.core.cache import cache

        cache.clear()

    def _render_with_block(self, value):
        block = ExternalWebsitePreviewBlock()
        return block.render(value)

    @patch("home.feed_reader.requests.get")
    def test_block_renders_feed_entries_with_safe_links(self, mock_get):
        mock_get.return_value = FakeResponse(RSS_SAMPLE)
        html = self._render_with_block(
            {
                "titulo": "Nuestro blog",
                "descripcion": "Lo último",
                "enlace": "https://blog.test/",
                "feed_url": "https://blog.test/feed.xml",
            }
        )

        self.assertIn("Nuestro blog", html)
        self.assertIn("Cuatro", html)
        self.assertIn('rel="noopener noreferrer"', html)
        self.assertNotIn("Uno", html)

    @patch("home.feed_reader.requests.get")
    def test_block_without_feed_renders_plain_card(self, mock_get):
        html = self._render_with_block(
            {
                "titulo": "Sin feed",
                "descripcion": "",
                "enlace": "https://sin-feed.test/",
                "feed_url": "",
            }
        )

        self.assertIn("Sin feed", html)
        mock_get.assert_not_called()

    @patch("home.feed_reader.requests.get")
    def test_block_with_broken_feed_still_renders_card(self, mock_get):
        mock_get.side_effect = requests.Timeout("slow")
        html = self._render_with_block(
            {
                "titulo": "Feed caído",
                "descripcion": "",
                "enlace": "https://caido.test/",
                "feed_url": "https://caido.test/feed",
            }
        )

        self.assertIn("Feed caído", html)
        self.assertNotIn("<ul", html)


class GalleryBlockTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from wagtail.images import get_image_model
        from wagtail.images.tests.utils import get_test_image_file

        root = Page.get_first_root_node()
        cls.home = HomePage(title="Inicio galería")
        root.add_child(instance=cls.home)
        site = Site.objects.get(is_default_site=True)
        site.root_page = cls.home
        site.save()

        image_model = get_image_model()
        cls.images = [
            image_model.objects.create(
                title=f"Foto {n}", file=get_test_image_file(filename=f"foto{n}.png")
            )
            for n in range(2)
        ]

    def _render(self, imagenes):
        block = GalleryBlock()
        return block.render(
            {"titular": "Nuestra galería", "subtitular": "", "imagenes": imagenes}
        )

    def test_gallery_renders_one_thumbnail_per_image_with_lazy_loading(self):
        html = self._render(self.images)

        self.assertIn("Nuestra galería", html)
        self.assertEqual(html.count("data-gallery-open="), 2)
        self.assertEqual(html.count('loading="lazy"'), 2)
        self.assertIn('alt="Foto 0"', html)

    def test_gallery_includes_lightbox_dialog_and_script(self):
        html = self._render(self.images[:1])

        self.assertIn("<dialog", html)
        self.assertIn("data-gallery-prev", html)
        self.assertIn("data-gallery-next", html)
        self.assertIn("ArrowRight", html)

    def test_empty_gallery_renders_no_thumbnails(self):
        html = self._render([])

        self.assertNotIn("data-gallery-open=", html)


class HomeSeoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        root = Page.get_first_root_node()
        cls.home = HomePage(title="Inicio")
        root.add_child(instance=cls.home)
        site = Site.objects.get(is_default_site=True)
        site.root_page = cls.home
        site.save()

    def test_home_has_organization_json_ld(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "application/ld+json")
        self.assertContains(response, '"@type": "Organization"')
        self.assertContains(response, 'rel="canonical"')
        self.assertContains(response, "og:locale")
