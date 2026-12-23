from django.contrib.syndication.views import Feed
from django.utils.html import strip_tags


class BlogIndexFeed(Feed):
    """RSS 2.0 feed of the live, public posts under one BlogIndexPage."""

    def get_object(self, request, page):
        self.request = request
        return page

    def title(self, obj):
        return obj.title

    def link(self, obj):
        return obj.get_full_url(self.request)

    def description(self, obj):
        return strip_tags(obj.intro) or obj.title

    def items(self, obj):
        from blog.models import BlogPostPage

        return (
            BlogPostPage.objects.child_of(obj)
            .live()
            .public()
            .order_by("-fecha_publicacion")[:20]
        )

    def item_title(self, item):
        return item.title

    def item_link(self, item):
        return item.get_full_url(self.request)

    def item_description(self, item):
        return item.search_description or strip_tags(item.cuerpo)[:300]

    def item_pubdate(self, item):
        return item.fecha_publicacion
