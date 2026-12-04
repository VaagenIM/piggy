"""Unit and template tests for assignment step navigation, brief card, and local progress hooks."""

import unittest
from pathlib import Path

from jinja2 import ChoiceLoader, DictLoader, Environment, FileSystemLoader

from piggy.assignment_ui import (
    build_assignment_brief,
    build_assignment_navigation,
    get_assignment_ui_labels,
)


class AssignmentUiHelperTest(unittest.TestCase):
    def setUp(self):
        self.levels_data = {
            "meta": {
                "name": "Bygg, test og forklar et lokalnett",
                "type": "assignment",
                "level_name": "Nivå",
            },
            "data": {
                "Lokalnett_Level_2_-_Bygg": {
                    "level": 2,
                    "meta": {"title": "Bygg og konfigurer"},
                    "translation_meta": {"eng": {"title": "Build and configure"}},
                },
                "Lokalnett_Level_1_-_Planlegg": {
                    "level": 1,
                    "meta": {"title": "Planlegg og tegn"},
                    "translation_meta": {"eng": {"title": "Plan and draw"}},
                },
                "Lokalnett_Level_3_-_Test": {
                    "level": 3,
                    "meta": {"title": "Test og forklar"},
                    "translation_meta": {},
                },
            },
        }

    def test_navigation_sorts_levels_and_computes_prev_next(self):
        nav = build_assignment_navigation(
            self.levels_data,
            2,
            "/main/VG1/IM/Teknologiforstaelse/Assignment_-_Lokalnett",
        )
        self.assertIsNotNone(nav)
        self.assertEqual([step["number"] for step in nav["steps"]], [1, 2, 3])
        self.assertEqual(nav["current_index"], 1)
        self.assertEqual(nav["previous"]["label"], "Nivå 1")
        self.assertEqual(nav["next"]["label"], "Nivå 3")
        self.assertTrue(nav["steps"][1]["is_current"])

    def test_navigation_respects_github_pages_translation_urls(self):
        nav = build_assignment_navigation(
            self.levels_data,
            1,
            "/main/VG1/IM/Teknologiforstaelse/Assignment_-_Lokalnett",
            language="eng",
            github_pages=True,
        )
        self.assertIsNotNone(nav)
        self.assertEqual(nav["steps"][0]["title"], "Plan and draw")
        self.assertTrue(nav["steps"][1]["url"].endswith("/Lokalnett_Level_2_-_Bygg/lang/eng"))
        # Level 3 has no English translation, so it falls back to the base URL
        self.assertTrue(nav["steps"][2]["url"].endswith("/Lokalnett_Level_3_-_Test"))

    def test_navigation_suppressed_for_books_and_standalone_siblings(self):
        self.assertIsNone(
            build_assignment_navigation(
                self.levels_data,
                1,
                "/main/x",
                book_navigation={"title": "Book"},
            )
        )
        standalone = {
            **self.levels_data,
            "meta": {**self.levels_data["meta"], "sibling_links": False},
        }
        self.assertIsNone(build_assignment_navigation(standalone, 1, "/main/x"))

    def test_brief_requires_assignment_page_type_and_sanitizes_start_here(self):
        self.assertIsNone(
            build_assignment_brief({"page_type": "explanation", "goal": "Ignored"})
        )
        self.assertIsNone(build_assignment_brief({"page_type": "assignment"}))

        brief = build_assignment_brief(
            {
                "page_type": "assignment",
                "goal": "  Lag kabel og sett opp ruter. ",
                "deliverables": ["kabel.md", "adresseplan.md"],
                "done_when": "Klienten får IP fra DHCP.",
                "start_here": {"label": "Start ved 2.1", "target": "#del-2-1"},
            }
        )
        self.assertIsNotNone(brief)
        self.assertEqual(brief["goal"], "Lag kabel og sett opp ruter.")
        self.assertEqual(brief["deliverables"], ["kabel.md", "adresseplan.md"])
        self.assertEqual(
            brief["start_here"], {"label": "Start ved 2.1", "href": "#del-2-1"}
        )

        # Unsafe URLs in start_here are rejected
        unsafe = build_assignment_brief(
            {
                "page_type": "assignment",
                "start_here": "javascript:alert(1)",
            }
        )
        self.assertIsNone(unsafe)

    def test_brief_uses_localized_labels_and_translated_fields(self):
        brief = build_assignment_brief(
            {
                "page_type": "assignment",
                "goal": "Build and test a cable.",
                "deliverables": ["kabel.md"],
                "done_when": "All 8 wires pass.",
                "start_here": "#del-2-1",
            },
            language="eng",
        )
        self.assertIsNotNone(brief)
        self.assertEqual(brief["labels"]["goal"], "Goal")
        self.assertEqual(brief["labels"]["deliverables"], "Deliverables")
        self.assertEqual(brief["start_here"], {"label": "Start here", "href": "#del-2-1"})


class AssignmentTemplateRenderTest(unittest.TestCase):
    def setUp(self):
        templates_dir = Path(__file__).resolve().parents[1] / "piggy" / "templates"
        self.env = Environment(
            loader=ChoiceLoader(
                [
                    DictLoader(
                        {
                            "layout.html": "{% block base %}{% endblock %}",
                            "partials/parts/relevant_pages.html": "",
                            "partials/parts/glossary-relations.html": "",
                        }
                    ),
                    FileSystemLoader(templates_dir),
                ]
            ),
            autoescape=False,
        )
        self.env.globals["url_for"] = lambda endpoint, **values: f"/{endpoint}/{values.get('filename', '')}"

    def test_assignment_page_renders_steps_brief_pagination_and_progress_script(self):
        levels_data = {
            "meta": {"type": "assignment", "level_name": "Nivå"},
            "data": {
                "Level_1": {"level": 1, "meta": {"title": "Planlegg <1>"}},
                "Level_2": {"level": 2, "meta": {"title": "Bygg"}},
            },
        }
        nav = build_assignment_navigation(levels_data, 1, "/main/VG1/IM/TF/Oppdrag")
        brief = build_assignment_brief(
            {
                "page_type": "assignment",
                "goal": "Tegn kart <test>",
                "deliverables": ["nettverkskart.drawio"],
                "done_when": "Alle lag er med.",
                "start_here": "#del-1-1",
            }
        )
        rendered = self.env.get_template("assignments/5-assignment.html").render(
            meta={"page_type": "assignment"},
            content={"heading": "Planlegg og tegn", "body": "<p>Innhold</p>"},
            assignment_navigation=nav,
            assignment_brief=brief,
            assignment_ui_labels=get_assignment_ui_labels(""),
            assignment_progress_key="test-uuid-123",
            book_navigation=None,
            referenced_by=[],
        )

        self.assertIn('class="assignment-steps"', rendered)
        self.assertIn("Planlegg &lt;1&gt;", rendered)
        self.assertIn('aria-current="page"', rendered)
        self.assertIn('class="assignment-brief"', rendered)
        self.assertIn("Tegn kart &lt;test&gt;", rendered)
        self.assertIn('href="#del-1-1"', rendered)
        self.assertIn('class="assignment-pagination"', rendered)
        self.assertIn('data-assignment-progress-key="test-uuid-123"', rendered)
        self.assertIn("js/components/assignment-progress.js", rendered)

    def test_non_assignment_page_omits_assignment_progress_script(self):
        rendered = self.env.get_template("assignments/5-assignment.html").render(
            meta={"page_type": "explanation"},
            content={"heading": "Forklaring", "body": "<p>Tekst</p>"},
            assignment_navigation=None,
            assignment_brief=None,
            book_navigation=None,
            referenced_by=[],
        )
        self.assertNotIn("assignment-progress.js", rendered)
        self.assertNotIn('class="assignment-steps"', rendered)
        self.assertNotIn('class="assignment-brief"', rendered)


if __name__ == "__main__":
    unittest.main()
