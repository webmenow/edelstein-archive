#!/usr/bin/env python3
"""Проверка безопасности, целостности контента и конфигурации Edelstein Archive.

Использует только стандартную библиотеку Python 3.
Проверяет:
1. Отсутствие отслеживаемых сгенерированных файлов (public/, .hugo_build.lock) в Git.
2. Сохранность архива (количество статей, контрольные суммы локальных изображений).
3. Наличие и корректность Cloudflare Pages static/_headers и строгость CSP.
4. Валидность YAML Front Matter и уникальность URL / slug / aliases / id / original_url.
5. Отсутствие XSS-векторов (script, form, object, on*, javascript:, srcdoc и др.)
   в Markdown-контенте и inline-скриптов в шаблонах Hugo, а также соответствие
   внешних ресурсов (img/iframe/script) белому списку CSP.
"""

from __future__ import annotations

import argparse
import fnmatch
import glob
import hashlib
import os
import re
import subprocess
import sys
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_REPO_ROOT = Path(__file__).resolve().parent.parent

MIN_CONTENT_POSTS = 147
MIN_DATA_POSTS = 143
MIN_IMAGES = 4

CLOUDFLARE_MAX_HEADER_RULES = 100
CLOUDFLARE_MAX_HEADER_LINE_LEN = 2000

FORBIDDEN_CONTENT_TAGS = {
    "script",
    "style",
    "object",
    "embed",
    "applet",
    "base",
    "meta",
    "link",
    "form",
    "input",
    "textarea",
    "button",
    "select",
}

URI_ATTRS = {
    "href",
    "src",
    "action",
    "formaction",
    "data",
    "poster",
    "xlink:href",
    "srcset",
}

MD_LINK_RE = re.compile(r"(!?)\[([^\]]*)\]\(([^)]+)\)")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?)?$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def parse_yaml_front_matter(text: str, rel_path: str, errors: list[str]) -> tuple[dict | None, str]:
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        first_line = text.splitlines()[0] if text else ""
        errors.append(
            f"{rel_path}: Front Matter должен начинаться со строки '---' и перевода строки (найдено: {first_line!r})"
        )
        return None, text

    lines = text.splitlines(keepends=True)
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].rstrip("\r\n") == "---":
            end_idx = idx
            break

    if end_idx is None:
        errors.append(f"{rel_path}: Не найден закрывающий разделитель Front Matter '---'")
        return None, text

    fm_lines = [ln.rstrip("\r\n") for ln in lines[1:end_idx]]
    body = "".join(lines[end_idx + 1 :])

    data: dict[str, object] = {}
    current_list_key: str | None = None
    last_scalar_key: str | None = None

    for line_no, raw_line in enumerate(fm_lines, start=2):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        m_item = re.match(r"^\s*-\s*(.+)$", raw_line)
        if m_item and current_list_key is not None:
            val = _unquote(m_item.group(1).strip())
            lst = data.setdefault(current_list_key, [])
            if isinstance(lst, list):
                lst.append(val)
            continue

        if raw_line.startswith((" ", "\t")) and last_scalar_key is not None and current_list_key is None:
            prev = data.get(last_scalar_key, "")
            data[last_scalar_key] = f"{prev} {stripped}".strip()
            continue

        m_kv = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", raw_line)
        if not m_kv:
            errors.append(f"{rel_path}:{line_no}: Некорректная строка YAML Front Matter: {raw_line!r}")
            continue

        key, val = m_kv.group(1), m_kv.group(2).strip()
        if val == "":
            current_list_key = key
            last_scalar_key = None
            data[key] = []
        elif val.startswith("[") and val.endswith("]"):
            current_list_key = None
            last_scalar_key = None
            inner = val[1:-1].strip()
            data[key] = [_unquote(x.strip()) for x in inner.split(",") if x.strip()] if inner else []
        else:
            current_list_key = None
            last_scalar_key = key
            data[key] = _unquote(val)

    return data, body


def _unquote(val: str) -> str:
    if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
        return val[1:-1]
    return val


def host_allowed_by_csp(url_str: str, allowed_sources: list[str]) -> bool:
    u = url_str.strip()
    if u.startswith("//"):
        u = "https:" + u
    parsed = urlparse(u)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if not host:
        return False

    for src in allowed_sources:
        s = src.strip().lower()
        if s in ("'self'", "'none'", "'unsafe-inline'", "'unsafe-eval'", "data:", "blob:"):
            continue
        if s == "https:" and scheme == "https":
            return True
        src_scheme = ""
        src_host_pat = s
        if "://" in s:
            src_scheme, rest = s.split("://", 1)
            src_host_pat = rest.split("/", 1)[0]
        if src_scheme and src_scheme != scheme:
            continue
        if src_host_pat.startswith("*."):
            base = src_host_pat[2:]
            if host.endswith("." + base):
                return True
        elif fnmatch.fnmatch(host, src_host_pat):
            return True
    return False


class ContentHTMLAuditor(HTMLParser):
    def __init__(self, rel_path: str, repo_root: Path, csp_directives: dict[str, list[str]], errors: list[str]):
        super().__init__(convert_charrefs=False)
        self.rel_path = rel_path
        self.repo_root = repo_root
        self.csp = csp_directives
        self.errors = errors

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if tag_l in FORBIDDEN_CONTENT_TAGS:
            self.errors.append(f"{self.rel_path}: Запрещённый HTML-тег <{tag_l}> в контенте")

        for k, v in attrs:
            k_l = k.lower()
            val = (v or "").strip()
            val_low = re.sub(r"[\s\x00-\x1f]+", "", val).lower()

            if k_l.startswith("on"):
                self.errors.append(f"{self.rel_path}: Запрещённый обработчик событий {k_l} в <{tag_l}>")

            if k_l == "srcdoc":
                self.errors.append(f"{self.rel_path}: Запрещённый атрибут srcdoc в <{tag_l}>")

            if k_l == "style":
                st_low = val.lower()
                if "expression(" in st_low or "javascript:" in st_low or "@import" in st_low or "url(" in st_low:
                    self.errors.append(f"{self.rel_path}: Небезопасное CSS-выражение в style атрибуте <{tag_l}>")

            if k_l in URI_ATTRS:
                if val_low.startswith(("javascript:", "vbscript:", "data:")):
                    self.errors.append(f"{self.rel_path}: Опасная URI-схема в <{tag_l} {k_l}={val[:60]!r}>")
                elif val.startswith("/images/"):
                    local_img = self.repo_root / "static" / val.lstrip("/")
                    if not local_img.is_file():
                        self.errors.append(f"{self.rel_path}: Локальное изображение не найдено: {val}")
                elif tag_l == "img" and (val.startswith(("https://", "http://", "//"))):
                    if not host_allowed_by_csp(val, self.csp.get("img-src", [])):
                        self.errors.append(
                            f"{self.rel_path}: Внешнее изображение {val!r} не разрешено в CSP img-src"
                        )
                elif tag_l == "iframe" and (val.startswith(("https://", "http://", "//"))):
                    if not host_allowed_by_csp(val, self.csp.get("frame-src", [])):
                        self.errors.append(
                            f"{self.rel_path}: Внешний iframe {val!r} не разрешён в CSP frame-src"
                        )


class LayoutHTMLAuditor(HTMLParser):
    def __init__(self, rel_path: str, csp_directives: dict[str, list[str]], errors: list[str]):
        super().__init__(convert_charrefs=False)
        self.rel_path = rel_path
        self.csp = csp_directives
        self.errors = errors

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        attr_dict = {k.lower(): (v or "").strip() for k, v in attrs}

        for k in attr_dict:
            if k.startswith("on"):
                self.errors.append(f"{self.rel_path}: Запрещённый inline-обработчик {k} в шаблоне <{tag_l}>")

        if tag_l == "script":
            src = attr_dict.get("src", "")
            if not src:
                self.errors.append(
                    f"{self.rel_path}: Inline <script> в шаблоне запрещён (нарушает CSP script-src без 'unsafe-inline')"
                )
            elif src.startswith(("https://", "http://", "//")):
                if not host_allowed_by_csp(src, self.csp.get("script-src", [])):
                    self.errors.append(
                        f"{self.rel_path}: Внешний скрипт {src!r} не разрешён в CSP script-src"
                    )


def parse_and_check_headers(headers_path: Path, errors: list[str]) -> dict[str, list[str]]:
    csp_directives: dict[str, list[str]] = {}
    if not headers_path.is_file():
        errors.append("static/_headers отсутствует")
        return csp_directives

    raw_lines = headers_path.read_text(encoding="utf-8").splitlines()
    rules: dict[str, dict[str, str]] = {}
    current_rule: str | None = None

    for idx, line in enumerate(raw_lines, start=1):
        if len(line) > CLOUDFLARE_MAX_HEADER_LINE_LEN:
            errors.append(
                f"static/_headers:{idx}: Длина строки ({len(line)}) превышает лимит Cloudflare Pages ({CLOUDFLARE_MAX_HEADER_LINE_LEN})"
            )
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not line.startswith((" ", "\t")):
            current_rule = stripped
            rules.setdefault(current_rule, {})
        else:
            if current_rule is None or ":" not in stripped:
                errors.append(f"static/_headers:{idx}: Некорректный синтаксис заголовка: {line!r}")
                continue
            h_name, h_val = stripped.split(":", 1)
            rules[current_rule][h_name.strip().lower()] = h_val.strip()

    if len(rules) > CLOUDFLARE_MAX_HEADER_RULES:
        errors.append(f"static/_headers: Количество правил ({len(rules)}) превышает лимит {CLOUDFLARE_MAX_HEADER_RULES}")

    global_headers = rules.get("/*", {})
    required_headers = [
        "content-security-policy",
        "x-content-type-options",
        "x-frame-options",
        "referrer-policy",
        "permissions-policy",
        "cross-origin-opener-policy",
        "strict-transport-security",
    ]
    for req in required_headers:
        if req not in global_headers:
            errors.append(f"static/_headers: В правиле '/*' отсутствует обязательный заголовок {req}")

    if global_headers.get("x-content-type-options", "").lower() != "nosniff":
        errors.append("static/_headers: X-Content-Type-Options должен быть 'nosniff'")

    if global_headers.get("x-frame-options", "").upper() not in ("DENY", "SAMEORIGIN"):
        errors.append("static/_headers: X-Frame-Options должен быть 'DENY' или 'SAMEORIGIN'")

    csp_raw = global_headers.get("content-security-policy", "")
    if csp_raw:
        for part in csp_raw.split(";"):
            tokens = part.strip().split()
            if tokens:
                csp_directives[tokens[0].lower()] = tokens[1:]

        required_csp = {
            "default-src": "'self'",
            "object-src": "'none'",
            "base-uri": "'self'",
            "frame-ancestors": "'none'",
            "form-action": "'self'",
        }
        for d_name, expected in required_csp.items():
            vals = [x.lower() for x in csp_directives.get(d_name, [])]
            if expected not in vals:
                errors.append(f"static/_headers: CSP директива {d_name} должна содержать {expected}")

        script_src = [x.lower() for x in csp_directives.get("script-src", [])]
        if not script_src:
            errors.append("static/_headers: CSP должна явно задавать script-src")
        if "'unsafe-inline'" in script_src or "'unsafe-eval'" in script_src:
            errors.append("static/_headers: CSP script-src не должна содержать 'unsafe-inline' или 'unsafe-eval'")

    return csp_directives


def check_git_tracked_artifacts(repo_root: Path, errors: list[str]) -> None:
    git_dir = repo_root / ".git"
    if not git_dir.exists():
        return
    try:
        out = subprocess.check_output(
            ["git", "ls-files", "public", "dist", "resources", ".hugo_build.lock"],
            cwd=repo_root,
            text=True,
        )
    except Exception:
        return
    tracked = [ln for ln in out.splitlines() if ln.strip()]
    if tracked:
        errors.append(
            f"В индексе Git обнаружены сгенерированные артефакты ({len(tracked)} файлов, напр. {tracked[0]!r}); они должны быть исключены"
        )


def verify_repository(
    repo_root: Path,
    min_posts: int = MIN_CONTENT_POSTS,
    min_data_posts: int = MIN_DATA_POSTS,
    min_images: int = MIN_IMAGES,
) -> list[str]:
    errors: list[str] = []

    check_git_tracked_artifacts(repo_root, errors)

    # 1. Проверка заголовков безопасности и CSP
    csp_directives = parse_and_check_headers(repo_root / "static" / "_headers", errors)

    # 2. Проверка сохранности архива и изображений
    content_posts = sorted((repo_root / "content" / "posts").glob("*.md"))
    data_posts = sorted((repo_root / "data" / "posts").glob("*.md"))
    static_images = sorted(p for p in (repo_root / "static" / "images").glob("*") if p.is_file())
    data_images = sorted(p for p in (repo_root / "data" / "images").glob("*") if p.is_file())

    if len(content_posts) < min_posts:
        errors.append(f"Количество публикаций в content/posts/ ({len(content_posts)}) меньше ожидаемого минимума ({min_posts})")
    if len(data_posts) < min_data_posts:
        errors.append(f"Количество архивных копий в data/posts/ ({len(data_posts)}) меньше ожидаемого минимума ({min_data_posts})")
    if len(static_images) < min_images:
        errors.append(f"Количество изображений в static/images/ ({len(static_images)}) меньше ожидаемого минимума ({min_images})")
    if len(data_images) < min_images:
        errors.append(f"Количество изображений в data/images/ ({len(data_images)}) меньше ожидаемого минимума ({min_images})")

    for d_img in data_images:
        s_img = repo_root / "static" / "images" / d_img.name
        if not s_img.is_file():
            errors.append(f"Изображение {d_img.name} из data/images/ отсутствует в static/images/")
        elif sha256_file(d_img) != sha256_file(s_img):
            errors.append(f"Несовпадение SHA-256 для архивного изображения {d_img.name} между data/images/ и static/images/")

    # Проверка static/ на случайные служебные файлы или скрипты
    for st_file in (repo_root / "static").rglob("*"):
        if not st_file.is_file():
            continue
        rel_st = st_file.relative_to(repo_root).as_posix()
        if st_file.name.startswith(".") or st_file.suffix.lower() in {".py", ".sh", ".env", ".key", ".pem"}:
            errors.append(f"{rel_st}: Служебный или исполняемый файл не должен находиться в static/")

    # 3. Проверка всех Markdown-файлов (Front Matter, коллизии URL, HTML/XSS)
    all_md = sorted((repo_root / "content").rglob("*.md"))
    effective_urls: dict[str, list[str]] = defaultdict(list)
    aliases_map: dict[str, list[str]] = defaultdict(list)
    orig_urls: dict[str, list[str]] = defaultdict(list)
    post_ids: dict[str, list[str]] = defaultdict(list)

    for md_path in all_md:
        rel = md_path.relative_to(repo_root).as_posix()
        text = md_path.read_text(encoding="utf-8")
        fm, body = parse_yaml_front_matter(text, rel, errors)
        if fm is None:
            continue

        title = str(fm.get("title", "")).strip()
        if not title:
            errors.append(f"{rel}: Отсутствует непустой title в Front Matter")

        is_post = rel.startswith("content/posts/")
        if is_post:
            date_val = str(fm.get("date", "")).strip()
            if not date_val or not ISO_DATE_RE.match(date_val):
                errors.append(f"{rel}: Некорректный или отсутствующий date в Front Matter: {date_val!r}")

            slug = str(fm.get("slug", "")).strip() or md_path.stem
            if not re.match(r"^[a-z0-9][a-z0-9-]*$", slug):
                errors.append(f"{rel}: Некорректный slug {slug!r} (допустимы строчные латинские буквы, цифры и дефис)")

            eff_url = str(fm.get("url", "")).strip() or f"/posts/{slug}/"
            effective_urls[eff_url].append(rel)

            if "id" in fm and str(fm["id"]).strip():
                post_ids[str(fm["id"]).strip()].append(rel)

            if "original_url" in fm and str(fm["original_url"]).strip():
                orig = str(fm["original_url"]).strip()
                if not orig.startswith(("https://", "http://")) or any(c in orig for c in ('"', "'", " ", "<", ">")):
                    errors.append(f"{rel}: Небезопасный или некорректный original_url: {orig!r}")
                orig_urls[orig].append(rel)

            aliases_val = fm.get("aliases", [])
            if isinstance(aliases_val, str):
                aliases_val = [aliases_val]
            if isinstance(aliases_val, list):
                for alias in aliases_val:
                    a_str = str(alias).strip()
                    if a_str:
                        aliases_map[a_str].append(rel)
        else:
            if "url" in fm and str(fm["url"]).strip():
                effective_urls[str(fm["url"]).strip()].append(rel)

        # Проверка Markdown-ссылок и изображений
        for m in MD_LINK_RE.finditer(body):
            bang, _label, raw_target = m.groups()
            target = raw_target.strip().split()[0]
            target_clean = re.sub(r"[\s\x00-\x1f]+", "", target).lower()
            if target_clean.startswith(("javascript:", "vbscript:", "data:")):
                errors.append(f"{rel}: Опасная URI-схема в Markdown-ссылке: {target[:60]!r}")
            elif bang == "!":
                if target.startswith("/"):
                    if not (repo_root / "static" / target.lstrip("/")).is_file():
                        errors.append(f"{rel}: Локальное Markdown-изображение не найдено: {target}")
                elif target.startswith(("https://", "http://", "//")):
                    if not host_allowed_by_csp(target, csp_directives.get("img-src", [])):
                        errors.append(f"{rel}: Внешнее Markdown-изображение {target!r} не разрешено в CSP img-src")

        # Проверка HTML внутри Markdown
        auditor = ContentHTMLAuditor(rel, repo_root, csp_directives, errors)
        auditor.feed(body)

    for url, files in sorted(effective_urls.items()):
        if len(files) > 1:
            errors.append(f"Коллизия URL/slug {url!r} между файлами: {files}")
    for alias, files in sorted(aliases_map.items()):
        if len(files) > 1:
            errors.append(f"Коллизия alias {alias!r} между файлами: {files}")
    for orig, files in sorted(orig_urls.items()):
        if len(files) > 1:
            errors.append(f"Дублирование original_url {orig!r} между файлами: {files}")
    for pid, files in sorted(post_ids.items()):
        if len(files) > 1:
            errors.append(f"Дублирование id {pid!r} между файлами: {files}")

    # 4. Проверка Hugo-шаблонов
    for layout_path in sorted((repo_root / "layouts").rglob("*.html")):
        rel = layout_path.relative_to(repo_root).as_posix()
        raw_tpl = layout_path.read_text(encoding="utf-8")
        # Убираем блоки Go-шаблонов {{ ... }} перед HTML-парсингом
        cleaned_tpl = re.sub(r"\{\{.*?\}\}", "TPL", raw_tpl, flags=re.DOTALL)
        tpl_auditor = LayoutHTMLAuditor(rel, csp_directives, errors)
        tpl_auditor.feed(cleaned_tpl)

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Проверка безопасности и целостности Edelstein Archive.")
    parser.add_argument("--repo-root", default=str(DEFAULT_REPO_ROOT), help="Путь к корню репозитория.")
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve()
    errors = verify_repository(repo_root)

    if errors:
        print(f"ОШИБКА ПРОВЕРКИ АРХИВА ({len(errors)}):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    posts_cnt = len(list((repo_root / "content" / "posts").glob("*.md")))
    layouts_cnt = len(list((repo_root / "layouts").rglob("*.html")))
    print(
        f"OK: Проверено публикаций: {posts_cnt}, шаблонов: {layouts_cnt}, "
        "коллизий URL/slug/alias нет, опасных HTML/XSS-конструкций нет, static/_headers и CSP корректны."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
