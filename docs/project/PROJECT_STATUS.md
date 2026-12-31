# Состояние проекта

**Дата проверки:** 2026-12-31  
**Репозиторий:** webmenow/edelstein-archive  
**Основная ветка:** main (`8ee7909c72f4202b40c09a25d888f2e2778a2a1e`)  
**Рабочая ветка аудита и защиты:** `security/comprehensive-hardening`

## Кратко о проекте

Edelstein Archive — статический архив публикаций протоиерея Георгия Эдельштейна на Hugo с публикацией через Cloudflare Pages из GitHub. Старый импортёр LiveJournal (`fetch_new_posts.py` и `.github/workflows/sync_posts.yml`) удалён из `main` слиянием PR №3 (`8ee7909`).

## Состояние GitHub

Репозиторий публичный, не архивирован. Default branch — `main`.

| Объект | Подтверждённое состояние |
|---|---|
| `main` | HEAD `8ee7909`; содержит слияние документации PR №4 (`c2f8f98`) и удаление импортёра ЖЖ PR №3 (`8ee7909`) |
| PR №1 (`security/moderate-hardening`) | Открыт, Draft, устарел: содержит удалённый импортёр и дубликат записи LJ №38505; сливать нельзя |
| PR №2, PR №3, PR №4 | Закрыты и слиты в `main` |
| GitHub Actions Secrets / Variables | Подтверждено через GitHub API: `total_count: 0` (секрет `GEMINI_API_KEY` отсутствует, переменных нет) |
| Права Actions по умолчанию | `default_workflow_permissions: read`, `can_approve_pull_request_reviews: false` |
| Защита ветки `main` | Подтверждено через GitHub API: классическая branch protection отсутствует (`404 Branch not protected`), Rulesets пусты (`[]`) |
| GitHub Security & Analysis | `secret_scanning: enabled`, `secret_scanning_push_protection: enabled`, `dependabot_security_updates: disabled` |

## Состояние Cloudflare Pages

Подтверждено через Cloudflare Pages API для проекта `edelstein-archive` (`edelstein-archive.pages.dev`, кастомные домены не подключены):

- **Сборка:** `build_command = "hugo"`, `destination_dir = "public"`, `build_image_major_version = 3`.
- **Расхождение окружений:** в Production задана переменная `HUGO_VERSION = 0.111.3` (март 2023), тогда как в Preview `env_vars = null` и используется `Hugo v0.147.7` (май 2025). Из-за этого Production игнорирует блок `[pagination] pagerSize = 200` и использует устаревший бинарник Hugo.
- **Production на `main` (`8ee7909`, деплой `bfca1ccb`):** опубликовано 518 файлов и только **145** страниц `/posts/*/index.html` из 147 исходных статей из-за двух коллизий `slug`; файл `_headers` отсутствовал.
- **Preview ветки `security/comprehensive-hardening` (деплой `568e9ccf`):** чистовая сборка без отслеживаемого `public/` успешна (`Parsed 1 valid header rule.`), опубликовано 521 файл и все **147** страниц `/posts/*/index.html`.

## Сохранность публикаций и целостность контента

| Путь | Файлов | Статус |
|---|---:|---|
| `content/posts/` | 147 | Все 147 статей имеют валидный YAML Front Matter и уникальные URL `/posts/:slug/` |
| `data/posts/` | 143 | Архивные исходные копии (отсутствуют LJ `38001`, `38266`, `38505` и статья 1985 г. без LJ URL) |
| `data/images/` | 4 | Архивные копии локальных изображений |
| `static/images/` | 4 | Локальные изображения сайта (SHA-256 всех 4 пар совпадает с `data/images/`) |
| `public/` | 0 в Git | Исключён из индекса Git (`git rm -r --cached`); генерируется Cloudflare Pages при каждой сборке |

Исправленные дефекты контента в `security/comprehensive-hardening`:
1. Разрешены две коллизии `slug`, скрывавшие 2 статьи на сайте:
   - `2015-11-28-eshliman-yakunin-letter.md` (`id: 15555`, часть 1) получил `slug: eshliman-yakunin-letter-part1`;
   - `2022-02-13-russia-and-sovdepia.md` (`id: 18553`) получил `slug: russia-and-sovdepia-2022`.
   Существующие URL `/posts/eshliman-yakunin-letter/` и `/posts/russia-and-sovdepia/` сохранены за прежними страницами.
2. В `2011-06-21-form-and-content-roc.md` удалён неочищенный HTML-артефакт формы репоста ЖЖ (`<form method="post" name="updateForm">`), дублировавший текст статьи в `<textarea>`; текст статьи, комментарий и архивный снимок `data/posts/3020.md` сохранены полностью.
3. В 143 файлах `content/posts/*.md` восстановлен перевод строки после открывающего разделителя YAML (`---aliases:` → `---\naliases:`), а в `clean_tags_and_dates.py` исправлены этот баг, жёсткий локальный путь и добавлен безопасный режим dry-run по умолчанию.

## Состояние безопасности веб-приложения

- Полная инвентаризация 149 Markdown-файлов подтвердила отсутствие `<script>`, `<style>`, `<object>`, `<embed>`, обработчиков `on*` и `javascript:`/`data:`/`vbscript:` URI.
- В контенте присутствуют 3570 inline-атрибутов `style` (архивные комментарии ЖЖ), 8 внешних изображений (`l-stat.livejournal.net` — 7, `ic.pics.livejournal.com` — 1) и 6 исторических `<iframe>` (`l.lj-toys.com` — 3, `vk.com/video_ext.php` — 2, `n-ermak.livejournal.com` — 1). Поэтому `markup.goldmark.renderer.unsafe = true` сохранён осознанно.
- Поисковый JavaScript вынесен из `layouts/search/single.html` в `static/js/search.js`, что позволило задать в `static/_headers` строгую `Content-Security-Policy` **без `'unsafe-inline'` и `'unsafe-eval'` в `script-src`**, а также заголовки `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy` и `Strict-Transport-Security`.
- В `config.toml` включён `disableHugoGeneratorInject = true`.
- Добавлена автоматическая проверка `scripts/verify_archive.py` с тестами `tests/test_verify_archive.py` и минимальным read-only workflow `.github/workflows/verify-archive.yml`.

## Границы проверки и оставшиеся действия владельца

Из-за сетевых ограничений песочницы удалённой среды прямой HTTP/браузерный доступ к `*.pages.dev` недоступен (`ERR_TUNNEL_CONNECTION_FAILED`), поэтому сборка, парсинг `_headers` и манифест всех 521 файлов подтверждены через Cloudflare Pages API, но визуальный осмотр страниц и проверка фактической отдачи HTTP-заголовков в обычном браузере должны быть выполнены владельцем перед слиянием PR.

Действия, требующие решения владельца:
1. Открыть Preview URL нового PR в браузере, проверить главную страницу, поиск (`/search/?q=письмо`), восстановленные статьи и вставки `<iframe>`, а затем слить PR.
2. В Cloudflare Pages (`Settings → Environment variables`) обновить `HUGO_VERSION` в Production с `0.111.3` до `0.147.7` и задать ту же `HUGO_VERSION = 0.147.7` для Preview.
3. В GitHub (`Settings → Rules → Rulesets` или Branch protection для `main`) включить защиту `main`: запретить force-push и удаление ветки, требовать Pull Request и успешный статус проверки `Security & Content Integrity`.
4. Закрыть устаревший черновой PR №1 (`security/moderate-hardening`) и удалить слитые неактуальные ветки.
