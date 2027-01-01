# Передача текущей работы

**Обновлено:** 2026-12-31  
**Репозиторий:** webmenow/edelstein-archive  
**Основная ветка:** `main` (`8ee7909c72f4202b40c09a25d888f2e2778a2a1e`)  
**Рабочая ветка:** `security/comprehensive-hardening`

## Что выполнено в текущем этапе

Проведён комплексный аудит безопасности, контента, GitHub и Cloudflare Pages, а в ветке `security/comprehensive-hardening` подготовлены и проверены исправления:

1. **HTTP Security Headers и CSP:** создан `static/_headers`, скрипт поиска вынесен из `layouts/search/single.html` в `static/js/search.js` (`script-src 'self' https://cdn.tailwindcss.com` без `'unsafe-inline'` и `'unsafe-eval'`), скрыт `<meta name="generator">` в `config.toml`, внешние ссылки в шаблонах усилены до `rel="noopener noreferrer"`.
2. **Восстановление потерянных из-за коллизий статей и очистка HTML-артефакта:** устранены коллизии `slug` для записей `15555` (`/posts/eshliman-yakunin-letter-part1/`) и `18553` (`/posts/russia-and-sovdepia-2022/`), удалена ошибочно видимая форма репоста ЖЖ `updateForm` в `2011-06-21-form-and-content-roc.md`.
3. **Нормализация Front Matter и чистота репозитория:** восстановлен перевод строки после открывающего `---` в 143 файлах `content/posts/*.md`, исправлен и переведён в безопасный dry-run по умолчанию `clean_tags_and_dates.py`, удалены из индекса Git `public/` и `.hugo_build.lock`.
4. **Автоматический контроль целостности и безопасности:** добавлены `scripts/verify_archive.py`, модульные тесты `tests/test_verify_archive.py` и минимальный read-only workflow `.github/workflows/verify-archive.yml`.
5. **Проверка на Cloudflare Pages Preview:** через Cloudflare Pages API подтверждены успешная сборка Hugo `v0.147.7` с нуля, валидация `static/_headers` (`Parsed 1 valid header rule.`) и публикация всех 147 страниц статей и `/js/search.js`.

## Следующие действия для владельца

1. **Проверить Preview Deployment в обычном браузере** (из удалённой песочницы прямой HTTP-доступ к `*.pages.dev` закрыт):
   - открыть `https://security-comprehensive-harde.edelstein-archive.pages.dev/`;
   - убедиться в отсутствии ошибок CSP в консоли браузера на главной странице, на `/search/?q=письмо`, на страницах с `<iframe>` (`/posts/izhevsk-fathers-letter/`, `/posts/saints-rpc-rpcz/`, `/posts/you-want-songs/`) и с внешним изображением (`/posts/open-letter-patriarch-part2/`);
   - проверить открываемость восстановленных публикаций `/posts/eshliman-yakunin-letter-part1/` и `/posts/russia-and-sovdepia-2022/`, а также отсутствие лишнего поля ввода и кнопки «Опубликовать у себя в блоге...» на `/posts/form-and-content-roc/`.
2. **Слить подготовленный Pull Request** ветки `security/comprehensive-hardening` в `main` после визуальной проверки.
3. **Выровнять версию Hugo в Cloudflare Pages:** в `Cloudflare Dashboard → Pages → edelstein-archive → Settings → Environment variables` обновить `HUGO_VERSION` для Production с `0.111.3` до `0.147.7` и добавить `HUGO_VERSION = 0.147.7` для Preview.
4. **Включить защиту ветки `main` в GitHub:** в `Settings → Rules → Rulesets` (или Branch protection) включить запрет прямого push/force-push/удаления `main`, обязательный Pull Request и обязательное прохождение статуса `Security & Content Integrity`.
5. **Закрыть устаревший черновой PR №1** (`security/moderate-hardening`) и удалить неиспользуемые старые ветки (`docs/project-baseline`, `maintenance/disable-legacy-schedule`, `maintenance/remove-legacy-importer`, `security/moderate-hardening`).
6. **Отдельным плановым этапом (при желании):** заменить внешний runtime-скрипт `https://cdn.tailwindcss.com` и внешние Google Fonts на локально собранный статический CSS и локальные файлы шрифтов `woff2`, после чего убрать `https://cdn.tailwindcss.com` из `script-src`.

## Правила при дальнейшем добавлении публикаций

- Перед коммитом любой новой статьи локально запускать `python3 scripts/verify_archive.py`.
- Если в новой архивной публикации появляется `<iframe>` или внешнее изображение с нового домена, сначала проверить необходимость внешнего ресурса (по возможности локализовать изображения в `static/images/` и `data/images/`) либо осознанно добавить домен в `static/_headers`.
