# 🎬 AI Cinema YT — Lampa Plugin (`yt_aicinema.js` v2.12.1)

<p align="center">
  <a href="https://github.com/Sophiedevops/lampa-yt-aicinema"><img src="https://img.shields.io/badge/Version-2.12.1-722ED1?style=for-the-badge" alt="Version 2.12.1"></a>
  <img src="https://img.shields.io/badge/Lampa-Plugin-0066DC?style=for-the-badge" alt="Lampa Plugin">
  <img src="https://img.shields.io/badge/ES5-Strict-ff69b4?style=for-the-badge" alt="ES5 Strict">
  <img src="https://img.shields.io/badge/Shelves-26-13C2C2?style=for-the-badge" alt="26 Shelves">
  <img src="https://img.shields.io/badge/Platform-Smart%20TV%20%7C%20Android%20TV%20%7C%20Web-52C41A?style=for-the-badge" alt="Platform">
  <img src="https://img.shields.io/badge/Languages-RU%20%7C%20UK%20%7C%20BE%20%7C%20EN-FA8C16?style=for-the-badge" alt="Languages">
  <img src="https://img.shields.io/badge/Catalog-Daily%20Auto--Update-E62117?style=for-the-badge" alt="Daily Auto-Update">
</p>

<p align="center">
  <b><a href="#-русский">🇷🇺 Русский</a> &nbsp;|&nbsp; <a href="#-english">🇬🇧 English</a></b>
</p>

---

## 🇷🇺 Русский

**AI Cinema YT** — самостоятельный **ES5-плагин** для медиацентра [Lampa](https://github.com/yumata/lampa), превращающий YouTube в чистый, курируемый кинотеатр **ИИ-фильмов, анимации и музыкальных ИИ-клипов** без сторонних агрегаторов, без API-ключа YouTube и без собственного сервера.

### ⚡ Быстрая установка в Lampa

> ⚠️ **Важно:** в современных браузерах и Android WebView **всегда используйте `cdn.jsdelivr.net`** — `raw.githubusercontent.com` отдаёт `Content-Type: text/plain` с заголовком `X-Content-Type-Options: nosniff`, из-за чего Chromium блокирует выполнение скрипта (`ERR_BLOCKED_BY_ORB`).

| Вариант | Ссылка для подключения | Статус |
| :--- | :--- | :--- |
| **🥇 jsDelivr CDN (рекомендуется)** | `https://cdn.jsdelivr.net/gh/Sophiedevops/lampa-yt-aicinema@main/yt_aicinema.js` | `application/javascript`, быстро и надёжно |
| **🥈 Githack CDN (резерв)** | `https://raw.githack.com/Sophiedevops/lampa-yt-aicinema/main/yt_aicinema.js` | Зеркало на случай недоступности jsDelivr |
| **📄 GitHub Raw (только просмотр/старые клиенты)** | `https://raw.githubusercontent.com/Sophiedevops/lampa-yt-aicinema/main/yt_aicinema.js` | `text/plain` + `nosniff` |

1. Откройте в Lampa: **Настройки ⚙️ → Расширения → Добавить плагин**.
2. Вставьте ссылку **`cdn.jsdelivr.net`** из таблицы выше.
3. Перезапустите Lampa — в меню появится раздел **«AI Cinema YT»**.

---

### ✨ Ключевые возможности (`v2.12.1`)

- ⚡ **Мгновенный старт (~0.8 с) через CDN-каталог:** витрина открывается из статического [`yt_aicinema_catalog.json`](yt_aicinema_catalog.json) (jsDelivr + Raw fallback, кэш 2 ч), который **ежедневно обновляется в `04:00 UTC`** через GitHub Actions ([`update-yt-aicinema-catalog.yml`](.github/workflows/update-yt-aicinema-catalog.yml) → [`scripts/build_yt_aicinema_catalog.py`](scripts/build_yt_aicinema_catalog.py)) с предварительной проверкой встраиваемости `oEmbed` (отсев ошибки `151/101/150`) и мягким скользящим перепроверением банов в [`yt_aicinema_state.json`](yt_aicinema_state.json).
- 🎯 **Precision-first фильтр происхождения ИИ (`hasStrongAiProvenance`):** в каталоге остаются именно *сгенерированные* ИИ работы (Runway, Sora, Kling, Veo, Seedance, Higgsfield, Luma, Midjourney, Stable Diffusion, формулы создания, технические подписи `Prompt:/Seed:` и проверенные студии), а обучалки, обзоры, научные конференции, панели, реакции, Shorts (`< 90с`) и обычные фильмы *про* ИИ отсеиваются.
- 🛡️ **Автоматический динамический чёрный список каналов:** канал, дважды попавшийся на туториалах/обзорах/конференциях, автоматически скрывается во всех разделах (`yt_aic_dyn_bl_v1`).
- 🗂️ **Лаконичный интерфейс:** в верхней строке — **только кнопка «Поиск»**, на каждой полке справа сразу доступна кнопка **«Еще»**, а под каждой карточкой выводятся ровное 2-строчное описание и метаданные (`Автор · Длительность`, строго через `textContent`).
- ∞ **Глубокий скролл 1000+ карточек и `UULF`/`PL` browse:** потоковый курсор по расширенным генератор-запросам (`continuation` на TV / многостраничный Invidious JSON API `?page=1..8` в браузере) + поддержка чтения лент каналов `VLUULF...` (без Shorts) и плейлистов `VLPL...`.
- 📺 **Clean YouTube Overlay + адаптивная ширина HD/4K + восстановление при ошибке `151`:** на экранах `≥ 1920px` и старых Smart TV 2013 (`isLegacySmartTv()`) работает `1:1`, на узких окнах и смартфонах (`< 1920px`) автоматически задаётся виртуальная ширина `1920px`/`1280px` для разблокировки `1080p`/`4K`, в HUD отображается лаконичный бейдж текущего качества (`1080p` / `720p` / `4K`), нативная буферизация YouTube, **watchdog `6 с` на `onReady`** (+ `12 с` на зависшем буфере), при ошибке `101 / 150 / 151` — каскад (`Android YouTube` / `yt-dlp` / прямой поток).
- 🎞️ **Без автопроигрывания + выбор серий (`Lampa.Select.show`):** автозапуск следующего случайного ролика **отключён** (по окончании видео плеер закрывается); многосерийные ИИ-фильмы (`Episode / Part / Ep. / Серия / Часть / S01E01`) помечаются бейджем **`СЕРИАЛ`** и открывают меню выбора серий (если найдено ≥2 серий).
- 🌍 **Честные субтитры `CC` для 4 языков (`ru / uk / be / en`):** автоматическая привязка к языку интерфейса Lampa; дорожки `kind === 'descriptions'` не вызывают ложный бейдж `CC`, при отсутствии дорожки вызывается `unloadModule('captions')`.
- 🪶 **Бережный Low-RAM профиль для старых Smart TV 2013–2016 + жёсткий фильтр прямого HLS и авто-даунгрейд налету:** автоматическое распознавание LG `webOS` / `NetCast` / `Tizen` / `Orsay` / старых WebView (`Профиль устройства: Авто / Бережный / Полный`) переключает постеры на лёгкие `mqdefault.jpg` (`320×180`, в 3 раза меньше RAM), ограничивает кэш в ОЗУ и очищает `iframe.src = 'about:blank'` / `img.src` при выходе. Для прямого HLS-потока на Smart TV (`playDirect`) мастер-манифест фильтруется строго до выбранного потолка качества (`480p` / `720p` / `1080p` с учётом киноформата 21:9), оставляет **только аппаратный H.264 (`avc1`, ≤ 30 fps в бережном режиме, без `VP9/AV1/HEVC`)**, привязывает аудиодорожку и субтитры к языку Lampa, страхует `hls.js` (`autoLevelCapping`) и Samsung `AVPlay` (`ADAPTIVE_INFO`), а при реальных дропах кадров или рывках декодера `DirectVideoWatchdog` автоматически снижает качество на ступень (`1080p → 720p → 480p → 360p MP4`) с продолжением с той же секунды.
- 🛡️ **Авто-изоляция от сторонних буферных плагинов (`BufferPluginShield`):** автоматически защищает воспроизведение YouTube / `yt-dlp` от вмешательства сторонних плагинов управления буфером Lampa (микро-перемоток `currentTime` и фоновых `watchdog`-таймеров) только на время просмотра в `AI Cinema YT` — без записи в `localStorage` и с полным сохранением их работы для обычных фильмов, HLS и торрентов.
- 🌙 **Защита от скринсейвера Lampa и сна смартфона:** во время воспроизведения автоматически отключается `Lampa.Screensaver` (keepalive каждые 25 с) и удерживается экран активным через **Screen Wake Lock API** (с перезахватом при возврате на вкладку); на паузе Wake Lock отпускается, при закрытии всё восстанавливается.
- 🕓 **Изолированная история (локально + защита от синхронизации аккаунта CUB):** перехват `Lampa.Favorite` (`add`/`toggle`/`change`), `Lampa.Account.Bookmarks`, `Lampa.Timeline.update` и `Lampa.Storage.set` (`favorite`/`account_bookmarks`) не даёт карточкам плагина попадать в общую историю ни на текущем, ни на других устройствах аккаунта Lampa; недавние хранятся только в `yt_aic_recent_v1`.

> ⏱️ **Почему глубокая подгрузка карточек намеренно замедлена?**
> Хотя стартовая витрина открывается мгновенно (~0.8 с) из CDN-каталога, при глубокой прокрутке разделов и живом поиске плагин **намеренно выдерживает паузы** (`500 мс` между запросами в очереди + `500–650 мс` при скролле + экспоненциальный бэкофф при `429`/`403`). Это сделано специально:
> 1. **Антифрод YouTube / Invidious** — защищает ваш IP-адрес от временных блокировок (`429`/`403`) при пролистывании 1000+ карточек без API-ключа.
> 2. **Плавность на слабых Smart TV** — не перегружает память и процессор старых телевизоров и Android-приставок.

---

### 🗂️ 26 тематических полок

| Группа | Полки |
| :--- | :--- |
| **Витрина и хронометраж (5)** | Фестивали и студии · Топ ИИ-кино · Новинки · Короткометражки (4.5+ мин) · Полные фильмы (10+ мин) |
| **Музыка (3)** | **Музыка** *(первой)* · Female Vocal Trance · Электроника (Deep House / Trance / Techno / Progressive) *(внизу списка)* |
| **Жанры (18)** | Sci-Fi · Стимпанк · Киберпанк · Фэнтези · **Анимация** · **Аниме** · ASMR / Без слов · Ужасы и мистика · Триллер / Нуар · Драма · Экшен · **История** · **Космос** · **Документальный** · Комедия · Постапокалипсис и катастрофы · Романтика и мелодрама · Приключения и вестерн |

---

### ⚙️ Настройки в Lampa

| Параметр | Значения | Описание |
| :--- | :--- | :--- |
| **Режим отбора** | `Широкий` *(по умолчанию)* / `Строгий` | Широкий показывает больше результатов; Строгий требует сильный маркер ИИ-генерации |
| **Профиль устройства (память)** | `Авто` *(по умолчанию)* / `Бережный` / `Полный` | На старых Smart TV включает экономию RAM (`mqdefault`, очистка `iframe`/текстур) и безопасный потолок качества |
| **Качество видео (YouTube)** | `480p` / `720p` / `1080p` *(по умолчанию)* / `1440p` / `2160p (4K)` / `Max` | Форсирование целевого качества через виртуальный viewport (`854–3840px`) + авто-даунгрейд при зависании старта |
| **Язык субтитров** | `Авто (Lampa)` / `RU` / `UK` / `BE` / `EN` / `Выкл` | На музыкальных клипах по умолчанию отключены |
| **Сервер `yt-dlp`** | URL *(опционально)* | Только если в глобальных настройках Lampa выбран внешний плеер |
| **CORS-прокси (Web)** | URL *(опционально)* | Только для Desktop Web (на Android TV запросы идут напрямую) |

> ℹ️ **О качестве видео:** настройка `480p`–`4K` задаёт целевой виртуальный viewport и подсказку через YouTube IFrame API, но итоговым битрейтом и разрешением всё равно управляет сам YouTube (ABR). В условиях неавторизованного (непремиального) встроенного просмотра YouTube может сам ограничивать или плавно подбирать поток под канал связи, устройство и политику платформы — плагин работает с тем качеством, которое отдаёт YouTube.

---

### 🔒 Безопасность и архитектура

- **Строгий ES5:** полная совместимость со старыми WebView (Android 7.x, Smart TV).
- **Защита от XSS и инъекций:** единственный `innerHTML` во всём файле — статическая SVG-иконка поиска; все заголовки, каналы и описания вставляются только через `textContent` после `stripTags` и удаления управляющих символов. `eval`, `document.write`, `new Function` отсутствуют.
- **Prototype Pollution & SSRF:** проверка `isSafeKey` + `Object.prototype.hasOwnProperty.call`, отклонение `@` userinfo и локальных/приватных IPv4/IPv6, канонические превью `https://i.ytimg.com/vi/<id>/hqdefault.jpg`.
- **Индексатор [`scripts/build_yt_aicinema_catalog.py`](scripts/build_yt_aicinema_catalog.py):** только Python stdlib, гейт чистоты канала **≥ 85% ИИ-контента и 0 slop**, `ipaddress` + запрет авто-редиректов, блокировка `DOCTYPE`/`ENTITY`, атомарная запись `.tmp` + `os.replace` (не перезаписывает каталог при `< 50` видео).

### 🏗️ Структура репозитория

```text
lampa-yt-aicinema/
├── yt_aicinema.js                              # ES5-плагин Lampa (v2.12.1)
├── yt_bridge.html                              # Чистый 1:1 HTTPS YouTube-мост для LG webOS / Smart TV (GitHub Pages)
├── yt_aicinema_catalog.json                    # Статический каталог (обновляется ежедневно)
├── yt_aicinema_state.json                      # Состояние oEmbed-проверок и мягких сбросов
├── scripts/
│   └── build_yt_aicinema_catalog.py            # Офлайн-индексатор (Python stdlib, RSS + Invidious + oEmbed)
├── .github/
│   └── workflows/
│       └── update-yt-aicinema-catalog.yml      # Ежедневный cron (04:00 UTC) + валидация JSON
└── README.md                                   # Документация (RU + EN)
```

---

## 🇬🇧 English

**AI Cinema YT** is a standalone **strict ES5 plugin** for the [Lampa](https://github.com/yumata/lampa) media center that turns YouTube into a clean, curated cinema of **AI-generated films, animation, and music videos** — with no third-party aggregator websites, no YouTube API key, and no custom backend.

### ⚡ Quick Install in Lampa

> ⚠️ **Important:** on modern browsers and Android WebView, **always use `cdn.jsdelivr.net`** — `raw.githubusercontent.com` responds with `Content-Type: text/plain` and `X-Content-Type-Options: nosniff`, causing Chromium to block script execution (`ERR_BLOCKED_BY_ORB`).

| Option | Plugin URL | Notes |
| :--- | :--- | :--- |
| **🥇 jsDelivr CDN (recommended)** | `https://cdn.jsdelivr.net/gh/Sophiedevops/lampa-yt-aicinema@main/yt_aicinema.js` | `application/javascript`, fast & reliable |
| **🥈 Githack CDN (backup)** | `https://raw.githack.com/Sophiedevops/lampa-yt-aicinema/main/yt_aicinema.js` | Fallback mirror if jsDelivr is unreachable |
| **📄 GitHub Raw (view / legacy only)** | `https://raw.githubusercontent.com/Sophiedevops/lampa-yt-aicinema/main/yt_aicinema.js` | `text/plain` + `nosniff` |

1. Open Lampa: **Settings ⚙️ → Extensions → Add plugin**.
2. Paste the **`cdn.jsdelivr.net`** URL above.
3. Restart Lampa — **AI Cinema YT** will appear in the main menu.

---

### ✨ Highlights (`v2.12.1`)

- ⚡ **Instant startup (~0.8s) via CDN catalog:** loads the showcase from static [`yt_aicinema_catalog.json`](yt_aicinema_catalog.json) (jsDelivr + Raw fallback, 2h cache), **automatically rebuilt daily at `04:00 UTC`** via GitHub Actions ([`update-yt-aicinema-catalog.yml`](.github/workflows/update-yt-aicinema-catalog.yml) → [`scripts/build_yt_aicinema_catalog.py`](scripts/build_yt_aicinema_catalog.py)) with `oEmbed` embeddability verification (filtering Error `151/101/150`) and soft rolling ban rechecks persisted in [`yt_aicinema_state.json`](yt_aicinema_state.json).
- 🎯 **Precision-first AI provenance gate (`hasStrongAiProvenance`):** keeps videos *created with* AI (Sora, Runway, Kling, Veo, Seedance, Higgsfield, Luma, Midjourney, Stable Diffusion, creation formulas, author signatures like `Prompt:/Seed:`, verified studios) while filtering out tutorials, reviews, academic conferences, panels, reactions, Shorts (`< 90s`), and ordinary films *about* AI.
- 🛡️ **Dynamic channel blacklist:** any channel flagged twice for tutorials/reviews/conferences is automatically hidden across every shelf (`yt_aic_dyn_bl_v1`).
- 🗂️ **Clean, clutter-free UI:** Row 1 contains **only the Search button**, every catalog shelf displays the **"More"** button immediately on the right, and cards show aligned 2-line descriptions/metadata (`Author · Duration`, rendered strictly via `textContent`).
- ∞ **1000+ deep scroll & `UULF`/`PL` browse:** stateful streaming cursor with generator-oriented query expansion (`continuation` tokens on TV / multi-page Invidious JSON API `?page=1..8` on Web) + native channel upload feeds `VLUULF...` (Shorts excluded) and playlists `VLPL...`.
- 📺 **Clean YouTube Overlay + Adaptive HD/4K Width + Error `151` recovery:** runs `1:1` on `≥ 1920px` displays and 2013 Smart TVs (`isLegacySmartTv()`), automatically scales virtual iframe width (`1920px`/`1280px`) on narrow viewports/phones to unlock `1080p`/`4K`, displays a clean live quality badge (`1080p` / `720p` / `4K`) in HUD, uses native YouTube buffering, **6s `onReady` watchdog** (+ 12s stuck-buffer fallback), and cascades embed-blocked errors (`101 / 150 / 151`) to Android YouTube / `yt-dlp` / direct stream.
- 🎞️ **No auto-next + Series Episode Picker (`Lampa.Select.show`):** random next-video auto-play is **disabled globally** (closes overlay on end); multi-part AI series (`Episode / Part / Ep. / Серия / Часть / S01E01`) display a **`SERIES`** badge and open an episode selector when ≥2 episodes are found.
- 🌍 **Honest 4-language `CC` (`ru / uk / be / en`):** follows Lampa's UI language automatically; ignores `kind === 'descriptions'` tracks to prevent false `CC` badges and calls `unloadModule('captions')` when no matching track exists.
- 🪶 **Smart TV Low-RAM Profile + Direct HLS H.264 Ceiling & Live Stutter Watchdog:** auto-detects legacy/low-RAM Smart TVs (LG `webOS` / `NetCast` / `Tizen` / `Orsay` / older WebViews) to use `mqdefault.jpg` posters, cap in-memory caches, and flush `iframe.src = 'about:blank'` / `img.src` on destroy. On Smart TV direct HLS playback (`playDirect`), filters the master `.m3u8` strictly to the chosen quality ceiling (`480p` / `720p` / `1080p`, 21:9 cinema-aware), strips `VP9/AV1/HEVC` and `60fps` in Low-RAM mode (**hardware H.264 `avc1` only**), enforces `hls.js` `autoLevelCapping` and Samsung `AVPlay` `ADAPTIVE_INFO`, and runs `DirectVideoWatchdog` to step down (`1080p → 720p → 480p → 360p MP4`) at the current timestamp if frame drops or decoder stutters occur.
- 🛡️ **Third-party buffer plugin isolation (`BufferPluginShield`):** automatically shields YouTube / `yt-dlp` playback from external Lampa buffer-management plugins (preventing micro-seek `currentTime` kicks and stray background watchdogs) exclusively during `AI Cinema YT` sessions — with zero `localStorage` writes and seamless restoration for regular VOD/HLS/torrent playback.
- 🌙 **Screensaver & mobile Wake Lock guard:** disables `Lampa.Screensaver` (25s keepalive) and acquires the **Screen Wake Lock API** during active playback (re-acquired on `visibilitychange`), releasing Wake Lock on pause and cleanly restoring everything on close.
- 🕓 **Isolated watch history (local + CUB account sync guard):** wraps `Lampa.Favorite` (`add`/`toggle`/`change`), `Lampa.Account.Bookmarks`, `Lampa.Timeline.update`, and `Lampa.Storage.set` (`favorite`/`account_bookmarks`) so watched videos stay strictly in `yt_aic_recent_v1` and never leak to synced devices.

> ⏱️ **Why is deep card loading intentionally throttled?**
> While the initial showcase loads almost instantly (~0.8s) from the CDN catalog, live browsing and deep pagination are **intentionally paced** (`500 ms` request queue interval + `500–650 ms` scroll delay + exponential backoff on `429`/`403`). This is by design to:
> 1. **Avoid YouTube / Invidious anti-fraud limits** — protects your IP from `429`/`403` rate-limiting when scrolling 1000+ cards without an API key.
> 2. **Keep low-RAM Smart TVs smooth** — prevents UI freezes on older TVs and Android TV boxes.

---

### 🗂️ 26 Curated Shelves

| Group | Shelves |
| :--- | :--- |
| **Showcase & Length (5)** | Festivals & Studios · Top AI Cinema · New Releases · Short Films (4.5+ min) · Full Movies (10+ min) |
| **Music (3)** | **Music** *(first)* · Female Vocal Trance · Electronic (Deep House / Trance / Techno / Progressive) *(at the bottom)* |
| **Genres (18)** | Sci-Fi · Steampunk · Cyberpunk · Fantasy · **Animation** · **Anime** · ASMR / No Talking · Horror & Mystery · Thriller / Noir · Drama · Action · **History** · **Space** · **Documentary** · Comedy · Post-Apocalyptic & Disaster · Romance & Melodrama · Adventure & Western |

> ℹ️ **About video quality:** the `480p`–`4K` setting defines a target virtual viewport and hint via the YouTube IFrame API, but final resolution and bitrate are still controlled by YouTube (ABR). In unauthenticated (non-Premium) embedded playback, YouTube may cap or smoothly adapt the stream based on bandwidth, device capabilities, and platform policy — the plugin works with whatever quality YouTube delivers.

---

### 🔒 Security & Compatibility

- **Strict ES5:** runs smoothly on older WebViews (Android 7.x, legacy Smart TVs).
- **XSS-safe DOM:** the single `innerHTML` usage in the entire plugin is the static `ICON_SEARCH` SVG constant; all dynamic text goes through `textContent` after tag and control-character stripping. Zero `eval`, `document.write`, or `new Function`.
- **Prototype Pollution & SSRF hardening:** `isSafeKey` + `Object.prototype.hasOwnProperty.call`, fail-closed `@` userinfo and private IPv4/IPv6 checks, canonical `https://i.ytimg.com/vi/<id>/hqdefault.jpg` thumbnails.
- **Indexer ([`scripts/build_yt_aicinema_catalog.py`](scripts/build_yt_aicinema_catalog.py)):** Python stdlib only, **≥ 85% AI purity / 0 slop** channel gate, `ipaddress` DNS validation + redirect re-validation, XML `DOCTYPE`/`ENTITY` blocking, atomic `.tmp` + `os.replace` writes (refuses to overwrite with `< 50` videos).

### 🏗️ Repository Layout

```text
lampa-yt-aicinema/
├── yt_aicinema.js                              # Lampa ES5 plugin (v2.12.1)
├── yt_bridge.html                              # Clean 1:1 HTTPS YouTube bridge for LG webOS / Smart TV (GitHub Pages)
├── yt_aicinema_catalog.json                    # Daily static CDN catalog
├── yt_aicinema_state.json                      # Persisted oEmbed & soft-reset state
├── scripts/
│   └── build_yt_aicinema_catalog.py            # Offline indexer (Python stdlib, RSS + Invidious + oEmbed)
├── .github/
│   └── workflows/
│       └── update-yt-aicinema-catalog.yml      # Daily cron (04:00 UTC) + JSON validation
└── README.md                                   # Bilingual docs (RU + EN)
```

---

<p align="center">
  Made for <a href="https://github.com/yumata/lampa">Lampa</a> · Standalone release extracted from <a href="https://github.com/Sophiedevops/lampa-ai-video-plugins">lampa-ai-video-plugins</a>
</p>
