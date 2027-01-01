# Передача текущей работы

**Обновлено:** 2027-01-01  
**Репозиторий:** webmenow/edelstein-archive  
**Основная ветка:** `main` (защищена Ruleset `Protect main`, `id: 31045111`)

## Текущее состояние

Этап комплексного аудита и усиления безопасности завершён и полностью применён в production:

1. **PR №5 слит в `main` (`e18e458`):** применены `static/_headers` (строгая CSP без `'unsafe-inline'` в `script-src` + защитные HTTP-заголовки), вынесен `static/js/search.js`, восстановлены 2 перезаписанные статьи (`/posts/eshliman-yakunin-letter-part1/` и `/posts/russia-and-sovdepia-2022/`), удалена артефактная форма `updateForm`, восстановлен разделитель `---\n` в 143 файлах, `public/` убран из индекса Git, добавлены `scripts/verify_archive.py`, `tests/test_verify_archive.py` и read-only workflow `.github/workflows/verify-archive.yml`.
2. **Cloudflare Pages Production обновлён:** переменная `HUGO_VERSION = 0.147.7` задана для Production и Preview; Production-деплой `fdabdadb` успешно пересобран на `Hugo v0.147.7`, подтверждены `Parsed 1 valid header rule.` и публикация всех 147 страниц статей (521 файл).
3. **GitHub приведён в порядок:** закрыт устаревший черновой PR №1, удалены все неактуальные ветки, включено автоудаление веток `delete_branch_on_merge: true`, активирован Ruleset `Protect main` (запрет удаления и force-push, обязательный PR, обязательное прохождение `Security & Content Integrity`).

## Опциональные следующие шаги

1. При удобном случае открыть `https://edelstein-archive.pages.dev/` в обычном браузере и визуально убедиться в отсутствии ошибок CSP в DevTools Console на главной странице, `/search/?q=письмо`, страницах с `<iframe>` (`/posts/izhevsk-fathers-letter/`, `/posts/saints-rpc-rpcz/`, `/posts/you-want-songs/`) и восстановленных публикациях (`/posts/eshliman-yakunin-letter-part1/`, `/posts/russia-and-sovdepia-2022/`).
2. Отдельным плановым этапом рассмотреть замену внешнего `https://cdn.tailwindcss.com` и Google Fonts на локально скомпилированный CSS и локальные шрифты `woff2` с последующим удалением `https://cdn.tailwindcss.com` из `script-src` в `static/_headers`.

## Правила при добавлении новых публикаций

- Изменения в `main` вносятся только через отдельную ветку и Pull Request (контролируется Ruleset `Protect main`).
- Перед коммитом новой статьи запускать `python3 scripts/verify_archive.py`.
- Новые локальные изображения сохранять синхронно в `static/images/` и `data/images/`.
