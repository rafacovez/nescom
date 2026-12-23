from django.urls import path

from blog import views

urlpatterns = [
    path("blog/tag/<slug:tag_slug>/", views.tag_archive, name="tag_archive"),
]
