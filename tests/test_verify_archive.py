import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.verify_archive import DEFAULT_REPO_ROOT, verify_repository


class VerifyArchiveTests(unittest.TestCase):
    def _make_minimal_repo(self) -> Path:
        tmp = Path(tempfile.mkdtemp(prefix="edelstein_test_"))
        self.addCleanup(lambda: shutil.rmtree(tmp, ignore_errors=True))

        (tmp / "content" / "posts").mkdir(parents=True)
        (tmp / "data" / "posts").mkdir(parents=True)
        (tmp / "data" / "images").mkdir(parents=True)
        (tmp / "static" / "images").mkdir(parents=True)
        (tmp / "static" / "js").mkdir(parents=True)
        (tmp / "layouts" / "_default").mkdir(parents=True)

        shutil.copy2(DEFAULT_REPO_ROOT / "static" / "_headers", tmp / "static" / "_headers")
        (tmp / "static" / "js" / "search.js").write_text("// ok\n", encoding="utf-8")
        (tmp / "static" / "images" / "test.jpg").write_bytes(b"imgbytes")
        (tmp / "data" / "images" / "test.jpg").write_bytes(b"imgbytes")
        (tmp / "data" / "posts" / "1.md").write_text("---\nid: 1\n---\nbody\n", encoding="utf-8")
        (tmp / "layouts" / "_default" / "baseof.html").write_text(
            '<!DOCTYPE html><html><head><script src="/js/search.js" defer></script></head><body>{{ .Content }}</body></html>\n',
            encoding="utf-8",
        )
        (tmp / "content" / "posts" / "2026-01-01-first.md").write_text(
            '---\ntitle: "Первая запись"\ndate: "2026-01-01T12:00:00"\nslug: first-post\naliases:\n  - /1.html\nid: 1\noriginal_url: https://g-edelstein.livejournal.com/1.html\n---\nТекст статьи.\n',
            encoding="utf-8",
        )
        return tmp

    def test_real_repository_passes_all_checks(self) -> None:
        errors = verify_repository(DEFAULT_REPO_ROOT)
        self.assertEqual(errors, [])

    def test_detects_duplicate_slugs(self) -> None:
        repo = self._make_minimal_repo()
        (repo / "content" / "posts" / "2026-01-02-second.md").write_text(
            '---\ntitle: "Вторая запись"\ndate: "2026-01-02T12:00:00"\nslug: first-post\nid: 2\n---\nТекст.\n',
            encoding="utf-8",
        )
        errors = verify_repository(repo, min_posts=1, min_data_posts=1, min_images=1)
        self.assertTrue(any("Коллизия URL/slug" in e for e in errors), errors)

    def test_detects_malformed_front_matter_opening(self) -> None:
        repo = self._make_minimal_repo()
        (repo / "content" / "posts" / "2026-01-02-bad.md").write_text(
            '---aliases:\n- /2.html\ntitle: "Тест"\ndate: "2026-01-02"\nslug: bad-fm\n---\nТекст.\n',
            encoding="utf-8",
        )
        errors = verify_repository(repo, min_posts=1, min_data_posts=1, min_images=1)
        self.assertTrue(any("Front Matter должен начинаться" in e for e in errors), errors)

    def test_detects_xss_vectors_in_content(self) -> None:
        repo = self._make_minimal_repo()
        (repo / "content" / "posts" / "2026-01-02-xss.md").write_text(
            '---\ntitle: "Тест"\ndate: "2026-01-02"\nslug: xss-check\n---\n'
            '<img src="/images/test.jpg" onerror="void(0)">'
            '<a href="javascript:void(0)">link</a>'
            '<form method="post"></form>\n',
            encoding="utf-8",
        )
        errors = verify_repository(repo, min_posts=1, min_data_posts=1, min_images=1)
        self.assertTrue(any("обработчик событий onerror" in e for e in errors), errors)
        self.assertTrue(any("Опасная URI-схема" in e for e in errors), errors)
        self.assertTrue(any("Запрещённый HTML-тег <form>" in e for e in errors), errors)

    def test_detects_unlisted_iframe_domain_and_inline_layout_script(self) -> None:
        repo = self._make_minimal_repo()
        (repo / "content" / "posts" / "2026-01-02-frame.md").write_text(
            '---\ntitle: "Тест"\ndate: "2026-01-02"\nslug: frame-check\n---\n'
            '<iframe src="https://untrusted-embed.example.org/embed"></iframe>\n',
            encoding="utf-8",
        )
        (repo / "layouts" / "_default" / "inline.html").write_text(
            "<script>console.log(1)</script>\n",
            encoding="utf-8",
        )
        errors = verify_repository(repo, min_posts=1, min_data_posts=1, min_images=1)
        self.assertTrue(any("не разрешён в CSP frame-src" in e for e in errors), errors)
        self.assertTrue(any("Inline <script> в шаблоне запрещён" in e for e in errors), errors)

    def test_detects_unsafe_inline_in_csp_script_src(self) -> None:
        repo = self._make_minimal_repo()
        headers = (repo / "static" / "_headers").read_text(encoding="utf-8")
        (repo / "static" / "_headers").write_text(
            headers.replace("script-src 'self'", "script-src 'self' 'unsafe-inline'"),
            encoding="utf-8",
        )
        errors = verify_repository(repo, min_posts=1, min_data_posts=1, min_images=1)
        self.assertTrue(any("не должна содержать 'unsafe-inline'" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
