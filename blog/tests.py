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


def create_tagged_post(parent, title, tags):
    post = BlogPostPage(title=title, cuerpo="<p>contenido</p>")
    post.tags.set(tags)
    parent.add_child(instance=post)
    return BlogPostPage.objects.get(pk=post.pk)


class PostSeoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        root = Page.get_first_root_node()
        index = BlogIndexPage(title="Blog SEO", intro="<p>Intro</p>")
        root.add_child(instance=index)
        site = Site.objects.get(is_default_site=True)
        site.root_page = index
        site.save()
        cls.post = create_tagged_post(index, "Post SEO", ["noticias", "economia"])

    def test_post_has_canonical_link_and_article_meta(self):
        response = self.client.get(self.post.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'rel="canonical"')
        self.assertContains(response, 'property="og:type" content="article"')
        self.assertContains(response, 'property="article:published_time"')
        self.assertContains(response, 'name="keywords" content="noticias, economia"')

    def test_post_has_article_and_breadcrumb_json_ld(self):
        response = self.client.get(self.post.url)

        self.assertContains(response, 'application/ld+json')
        self.assertContains(response, '"@type": "Article"')
        self.assertContains(response, '"@type": "BreadcrumbList"')
        self.assertContains(response, '"keywords": ["noticias", "economia"]')


class SitemapTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        root = Page.get_first_root_node()
        cls.index = BlogIndexPage(title="Blog sitemap", intro="<p>Intro</p>")
        root.add_child(instance=cls.index)
        site = Site.objects.get(is_default_site=True)
        site.root_page = cls.index
        site.save()
        cls.post = create_tagged_post(cls.index, "Post en sitemap", ["noticias"])

    def test_sitemap_lists_live_blog_pages(self):
        response = self.client.get("/sitemap.xml")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<urlset")
        self.assertContains(response, self.index.url)
        self.assertContains(response, self.post.url)


class TagArchiveTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        root = Page.get_first_root_node()
        index = BlogIndexPage(title="Blog de etiquetas", intro="<p>Intro</p>")
        root.add_child(instance=index)
        create_tagged_post(index, "Post con etiqueta", ["noticias"])
        create_tagged_post(index, "Post sin etiqueta", ["deportes"])

    def test_archive_lists_only_posts_with_the_tag(self):
        response = self.client.get("/blog/tag/noticias/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Post con etiqueta")
        self.assertNotContains(response, "Post sin etiqueta")

    def test_unknown_tag_returns_404(self):
        response = self.client.get("/blog/tag/no-existe/")

        self.assertEqual(response.status_code, 404)


class RelatedPostsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        root = Page.get_first_root_node()
        index = BlogIndexPage(title="Blog relacionados", intro="<p>Intro</p>")
        root.add_child(instance=index)
        cls.main = create_tagged_post(index, "Principal", ["noticias", "economia"])
        cls.shares_one = create_tagged_post(index, "Comparte uno", ["noticias"])
        cls.unrelated = create_tagged_post(index, "No relacionado", ["deportes"])
        cls.untagged = create_tagged_post(index, "Sin tags", [])

    def test_related_posts_share_at_least_one_tag(self):
        related = list(self.main.get_related_posts())

        self.assertIn(self.shares_one, related)
        self.assertNotIn(self.main, related)
        self.assertNotIn(self.unrelated, related)

    def test_post_without_tags_has_no_related_posts(self):
        self.assertFalse(self.untagged.get_related_posts().exists())
