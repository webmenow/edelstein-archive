# Состояние проекта

**Дата проверки:** 2027-01-01  
**Репозиторий:** webmenow/edelstein-archive  
**Основная ветка:** `main` (после слияния PR №5, commit `e18e458`)

## Кратко о проекте

Edelstein Archive — статический архив публикаций протоиерея Георгия Эдельштейна на Hugo с публикацией через Cloudflare Pages из GitHub. Старый импортёр LiveJournal (`fetch_new_posts.py` и `.github/workflows/sync_posts.yml`) удалён в PR №3, а комплексное усиление безопасности, CSP, восстановление перезаписанных статей и автоматическая верификация архива слиты в `main` (PR №5).

## Состояние GitHub

Репозиторий публичный, не архивирован. Default branch — `main`.

| Объект | Подтверждённое состояние |
|---|---|
| `main` | Содержит PR №2, №3, №4, №5; единственная постоянная ветка |
| Открытые PR | Нет (PR №1 закрыт как устаревший, PR №5 слит) |
| Защита ветки `main` | Активный Ruleset `Protect main` (`id: 31045111`): запрет удаления и force-push, обязательный Pull Request (`required_approving_review_count: 0`), обязательная проверка `Security & Content Integrity` |
| Настройки слияния | `delete_branch_on_merge: true` |
| GitHub Actions Secrets / Variables | `total_count: 0` (секрет `GEMINI_API_KEY` отсутствует, переменных нет) |
| Права Actions по умолчанию | `default_workflow_permissions: read`, `can_approve_pull_request_reviews: false` |
| GitHub Security & Analysis | `secret_scanning: enabled`, `secret_scanning_push_protection: enabled` |

## Состояние Cloudflare Pages

Подтверждено через Cloudflare Pages API для проекта `edelstein-archive` (`https://edelstein-archive.pages.dev`, кастомные домены не подключены):

- **Сборка:** `build_command = "hugo"`, `destination_dir = "public"`, `build_image_major_version = 3`.
- **Единая версия Hugo:** `HUGO_VERSION = 0.147.7` задана для обоих окружений (**Production** и **Preview**).
- **Production-деплой (`fdabdadb`):** успешная чистовая сборка на `hugo v0.147.7+extended`, подтверждён парсинг правил заголовков (`Parsed 1 valid header rule.`), опубликован 521 файл, включая все **147** страниц `/posts/*/index.html` и `/js/search.js`.

## Сохранность публикаций и целостность контента

| Путь | Файлов | Статус |
|---|---:|---|
| `content/posts/` | 147 | Все 147 статей имеют валидный YAML Front Matter и уникальные URL `/posts/:slug/` |
| `data/posts/` | 143 | Архивные исходные копии (отсутствуют LJ `38001`, `38266`, `38505` и статья 1985 г. без LJ URL) |
| `data/images/` | 4 | Архивные копии локальных изображений |
| `static/images/` | 4 | Локальные изображения сайта (SHA-256 всех 4 пар совпадает с `data/images/`) |
| `public/` | 0 в Git | Исключён из индекса Git; генерируется Cloudflare Pages при каждой сборке |

## Безопасность веб-приложения

- `static/_headers` задаёт строгую `Content-Security-Policy` без `'unsafe-inline'` и `'unsafe-eval'` в `script-src`, а также `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Resource-Policy: same-origin` и `Strict-Transport-Security`.
- Клиентский поиск вынесен в `static/js/search.js`; `disableHugoGeneratorInject = true` в `config.toml`; внешние ссылки в шаблонах используют `rel="noopener noreferrer"`.
- `scripts/verify_archive.py` и `tests/test_verify_archive.py` запускаются автоматически в `.github/workflows/verify-archive.yml` на каждый PR и push в `main`.
- Известное архитектурное ограничение: в `layouts/_default/baseof.html` сохраняется подключение `https://cdn.tailwindcss.com` (runtime JS без SRI) и Google Fonts — их перенос на локальные статические ассеты выделен в отдельную задачу без смешивания с текущим этапом.

## Границы проверки

Из-за сетевых ограничений удалённой песочницы прямой клиентский браузерный доступ к `edelstein-archive.pages.dev` недоступен; сборка, парсинг `_headers` и манифест всех 521 опубликованных файлов подтверждены напрямую через Cloudflare Pages API.
