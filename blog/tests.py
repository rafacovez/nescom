from django.test import TestCase
from wagtail.models import Page, Site

from blog.models import BlogIndexPage, BlogPostPage


class BlogIndexFeedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        root = Page.get_first_root_node()
        cls.index = BlogIndexPage(title="Blog de prueba", intro="<p>Intro</p>")
        root.add_child(instance=cls.index)
        site = Site.objects.get(is_default_site=True)
        site.root_page = cls.index
        site.save()
        cls.live_post = BlogPostPage(
            title="Artículo publicado", cuerpo="<p>Contenido</p>"
        )
        cls.index.add_child(instance=cls.live_post)
        cls.draft_post = BlogPostPage(title="Borrador oculto", cuerpo="<p>x</p>")
        cls.index.add_child(instance=cls.draft_post)
        cls.draft_post.unpublish()

    def test_feed_returns_rss_with_live_posts_only(self):
        response = self.client.get("/feed/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("application/rss+xml", response["Content-Type"])
        content = response.content.decode()
        self.assertIn("Artículo publicado", content)
        self.assertNotIn("Borrador oculto", content)

    def test_blog_index_links_to_feed(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'type="application/rss+xml"')
        self.assertContains(response, 'href="/feed/"')
