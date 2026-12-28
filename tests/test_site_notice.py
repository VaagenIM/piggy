"""Only the static homepage invites readers to try the new site."""

import unittest
from pathlib import Path

from jinja2 import ChoiceLoader, DictLoader, Environment, FileSystemLoader


class SiteNoticeTest(unittest.TestCase):
    def test_homepage_notice_only_on_pages(self):
        templates = Path(__file__).resolve().parents[1] / "piggy" / "templates"
        env = Environment(
            loader=ChoiceLoader(
                [
                    DictLoader({"layout.html": "{% block base %}{% endblock %}"}),
                    FileSystemLoader(templates),
                ]
            )
        )
        env.globals["url_for"] = lambda endpoint, filename: f"/{endpoint}/{filename}"
        home = env.get_template("index.html")
        pages = home.render(github_pages=True, piggymap={})
        self.assertEqual(pages.count('href="https://piglet.iktim.no/"'), 2)
        self.assertIn("Denne siden oppdateres ikke lenger.", pages)
        self.assertIn('method="dialog"', pages)
        self.assertNotIn("piglet.iktim.no", home.render(github_pages=False, piggymap={}))
