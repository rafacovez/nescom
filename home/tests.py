
from django.test import TestCase
from wagtail.models import Page, Site

from home.models import HomePage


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
        self.assertContains(response, 'application/ld+json')
        self.assertContains(response, '"@type": "Organization"')
        self.assertContains(response, 'rel="canonical"')
        self.assertContains(response, 'og:locale')
