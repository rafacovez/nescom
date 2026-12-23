from django.shortcuts import get_object_or_404, render
from taggit.models import Tag

from blog.models import BlogPostPage


def tag_archive(request, tag_slug):
    tag = get_object_or_404(Tag, slug=tag_slug)
    posts = (
        BlogPostPage.objects.live()
        .public()
        .filter(tags__slug=tag.slug)
        .order_by("-fecha_publicacion")
    )
    return render(
        request,
        "blog/tag_archive.html",
        {"tag": tag, "posts": posts},
    )
