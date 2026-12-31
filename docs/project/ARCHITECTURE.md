# Архитектура Edelstein Archive

## Общая схема

Edelstein Archive — статический сайт без серверной CMS и базы данных. GitHub хранит исходные Markdown-публикации, шаблоны Hugo, статические ресурсы и автоматические проверки целостности. Cloudflare Pages собирает сайт командой `hugo` в каталог `public` и публикует статические файлы на граничной сети Cloudflare (включая Preview Deployments для веток и Pull Requests).

Поток сборки и проверки:
- GitHub PR / push → GitHub Actions (`verify-archive.yml`, только `contents: read`) запускает `python3 scripts/verify_archive.py` и модульные тесты без повторной сборки Hugo.
- GitHub PR / push → Cloudflare Pages запускает `hugo`, валидирует `public/_headers` и публикует статические файлы.

## Hugo

### Конфигурация (`config.toml`)

- `baseURL`: `https://edelstein-archive.pages.dev/`
- `languageCode`: `ru-ru`
- `disableHugoGeneratorInject = true` (скрывает версию Hugo в `<meta name="generator">`)
- `[pagination] pagerSize = 200` (требует Hugo ≥ 0.128; в Cloudflare Preview используется `v0.147.7`, тогда как в Production до обновления переменной окружения остаётся `HUGO_VERSION = 0.111.3`)
- `[permalinks] posts = '/posts/:slug/'`
- `[taxonomies] tag = 'tags'`
- `[markup.goldmark.renderer] unsafe = true` — требуется для рендеринга архивных HTML-комментариев (`<details>`, `<article>`, inline `style`) и 6 исторических `<iframe>`.

### Шаблоны и клиентские скрипты

- `layouts/_default/baseof.html` — общий каркас, фиксированная шапка, форма GET-поиска `/search/`, навигация и подвал. Подключает Tailwind Play CDN (`https://cdn.tailwindcss.com`) и Google Fonts (`Inter`, `Lora`).
- `layouts/index.html` — главная страница со всеми карточками публикаций.
- `layouts/_default/list.html` — страницы тегов/рубрик.
- `layouts/_default/single.html` — страница отдельной публикации (ссылка `original_url` рендерится только для схем `http://` и `https://` с `rel="noopener noreferrer"`).
- `layouts/page/single.html` — статические страницы (`content/author.md`).
- `layouts/search/single.html` + `static/js/search.js` — клиентский поиск со стеммингом русского языка. Вынос скрипта во внешний файл `/js/search.js` исключает необходимость `'unsafe-inline'` в `script-src`.

## Содержание и статические ресурсы

- `content/posts/` — 147 основных публикаций Hugo с уникальными `slug` и редиректами `aliases` вида `/<lj_id>.html`.
- `content/author.md`, `content/search.md` — служебные страницы «Об авторе» и «Поиск».
- `data/posts/` (143 файла) и `data/images/` (4 файла) — неизменяемые архивные копии исходных материалов, не участвующие в сборке Hugo.
- `static/images/` — 4 локальных изображения, идентичных `data/images/` по SHA-256.
- `static/js/search.js` — клиентский скрипт поиска.
- `static/_headers` — правила HTTP-заголовков безопасности и `Content-Security-Policy` для Cloudflare Pages (парсится платформой и не раздаётся как публичный файл).
- `static/robots.txt`, `static/llms.txt`, проверочные HTML-файлы Google и Yandex.

Сгенерированный каталог `public/` и `.hugo_build.lock` исключены из `.gitignore` и удалены из индекса Git, чтобы Cloudflare Pages не накладывал новую сборку поверх устаревших HTML-файлов.

## Вспомогательные скрипты

- `scripts/verify_archive.py` — проверка безопасности и целостности на стандартной библиотеке Python 3 (валидность YAML Front Matter, отсутствие дубликатов `slug`/`url`/`aliases`/`id`/`original_url`, запрет опасных HTML-тегов и `on*`/`javascript:` векторов, запрет inline-скриптов в `layouts/`, проверка лимитов `static/_headers` и синхронизация доменов `img-src`/`frame-src`/`script-src` с фактическим контентом, контроль контрольных сумм изображений и отсутствия `public/` в Git).
- `clean_tags_and_dates.py` — локальная утилита нормализации тегов и удаления дублирующихся дат ЖЖ; по умолчанию работает в безопасном режиме dry-run (запись только с флагом `--apply`).

## Модель защиты и границы доверия

1. **Защита от XSS при `unsafe = true`:** обеспечивается двухуровнево — на этапе CI/коммита (`scripts/verify_archive.py` блокирует `<script>`, `<form>`, `<object>`, `on*`, `javascript:`, `srcdoc` и неразрешённые внешние домены) и в браузере читателя через `Content-Security-Policy` (`script-src 'self' https://cdn.tailwindcss.com` без `'unsafe-inline'` и `'unsafe-eval'`, `object-src 'none'`, `base-uri 'self'`, `frame-ancestors 'none'`, `form-action 'self'`).
2. **Внешние ресурсы в белом списке CSP:**
   - скрипты: `'self'` и `https://cdn.tailwindcss.com` (остаётся внешней runtime-зависимостью без SRI до отдельной миграции на локальную сборку CSS);
   - стили и шрифты: `'self'`, `'unsafe-inline'` (для архивных комментариев и runtime-стилей Tailwind CDN), `https://fonts.googleapis.com`, `https://fonts.gstatic.com`;
   - изображения: `'self'`, `data:`, `https://ic.pics.livejournal.com`, `https://l-stat.livejournal.net`;
   - фреймы: `l.lj-toys.com`, `*.livejournal.com`, `vk.com` / `*.vk.com` / `vkvideo.ru` / `*.vkvideo.ru`, `www.youtube.com` / `www.youtube-nocookie.com`.
3. **Изоляция переходов и защита от кликджекинга:** `X-Frame-Options: DENY`, `frame-ancestors 'none'`, `Cross-Origin-Opener-Policy: same-origin` (защищает все 77 архивных ссылок с `target="_blank"`), `Referrer-Policy: strict-origin-when-cross-origin`, `X-Content-Type-Options: nosniff`, `Strict-Transport-Security`.
