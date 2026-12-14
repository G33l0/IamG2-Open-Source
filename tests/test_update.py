"""Offline checks for update.py: no network, sample repos only."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("update", ROOT / "update.py")
update = importlib.util.module_from_spec(spec)
spec.loader.exec_module(update)


def repo(name, **extra):
    data = {"name": name, "full_name": f"G33l0/{name}", "html_url": f"https://github.com/G33l0/{name}",
            "description": None, "language": "Python", "stargazers_count": 0, "fork": False, "archived": False,
            "private": False, "visibility": "public", "homepage": None, "pushed_at": "2026-12-01T10:00:00Z"}
    data.update(extra)
    return data


TEMPLATE = "{{BADGES}}\n{{COUNT}}\n{{LANGUAGES}}\n{{PROJECTS}}\n"


class Render(unittest.TestCase):
    def test_newest_activity_comes_first(self):
        out = update.render([repo("old", pushed_at="2025-01-01T00:00:00Z"), repo("new")], {}, TEMPLATE)
        self.assertLess(out.index("**new**"), out.index("**old**"))

    def test_a_release_gets_a_download_link(self):
        out = update.render([repo("app")], {"G33l0/app": ("v1.2", "https://x/rel")}, TEMPLATE)
        self.assertIn("[v1.2](https://x/rel)", out)
        self.assertIn("with%20downloads-1", out)

    def test_forks_and_archived_repos_get_their_own_sections(self):
        out = update.render([repo("main"), repo("copy", fork=True), repo("gone", archived=True)], {}, TEMPLATE)
        self.assertLess(out.index("**main**"), out.index("### Forks"))
        self.assertLess(out.index("### Forks"), out.index("**copy**"))
        self.assertLess(out.index("### Archived"), out.index("**gone**"))
        self.assertIn("projects-1-", out)

    def test_no_fork_or_archived_heading_when_there_are_none(self):
        out = update.render([repo("main")], {}, TEMPLATE)
        self.assertNotIn("### Forks", out)
        self.assertNotIn("### Archived", out)


class About(unittest.TestCase):
    def test_trailing_dots_and_markdown_bold_are_tidied(self):
        self.assertEqual(update.about(repo("a", description="**Load** testing bot.......")), "Load testing bot")

    def test_long_text_is_cut_at_a_word(self):
        text = update.about(repo("a", description="word " * 60))
        self.assertTrue(text.endswith("word…"))
        self.assertLessEqual(len(text), update.ABOUT_LIMIT + 1)

    def test_pipes_cannot_break_the_table(self):
        self.assertEqual(update.about(repo("a", description="a | b")), "a \\| b")

    def test_missing_description_shows_a_dash_and_the_site(self):
        self.assertEqual(update.about(repo("a", homepage="https://s")), "– · [site](https://s)")


class Visibility(unittest.TestCase):
    def test_private_repos_and_this_repo_are_never_listed(self):
        listing = [repo("public"), repo("secret", private=True, visibility="private"),
                   repo("internal", visibility="internal"), repo(update.THIS_REPO)]
        original = update.get
        update.get = lambda path: listing if "/users/" in path else None
        try:
            names = [r["name"] for r in update.public_repos()]
        finally:
            update.get = original
        self.assertEqual(names, ["public"])


if __name__ == "__main__":
    unittest.main()
