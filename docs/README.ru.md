<h1 align="center">
  <a name="webtoapp" href="https://shiaho.sbs/WebToApp/"><img src="assets/readme/webtoapp.svg" alt="WebToApp" width="100%"></a>
</h1>

<div align="center">

### Создайте приложения для пяти платформ из одного сайта

Укажите адрес сайта или загрузите HTML или ZIP. Поделитесь одной ссылкой для всех платформ.

<p align="center">
  <a href="../README.md"><img src="assets/readme/languages.svg" alt="English" width="22" align="absmiddle"></a>&nbsp;<a href="../README.md">English</a>&nbsp;·&nbsp;<a href="README.zh.md">简体中文</a>&nbsp;·&nbsp;<a href="README.ja.md">日本語</a> &nbsp;
  <a href="README.ar.md">العربية</a>&nbsp;·&nbsp;<b>Русский</b>&nbsp;·&nbsp;<a href="README.es.md">Español</a> &nbsp;
  <a href="README.pt.md">Português</a>&nbsp;·&nbsp;<a href="README.fr.md">Français</a>&nbsp;·&nbsp;<a href="README.de.md">Deutsch</a>
</p>

<p align="center">
  <a href="https://github.com/shiaho777/WebToApp/stargazers"><img src="https://img.shields.io/github/stars/shiaho777/WebToApp?style=flat&amp;logo=github" alt="Stars" width="98" height="23"></a>
  <a href="https://github.com/shiaho777/WebToApp/network/members"><img src="https://img.shields.io/github/forks/shiaho777/WebToApp?style=flat" alt="Forks" width="69" height="23"></a>
  <a href="https://github.com/shiaho777/WebToApp/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/shiaho777/WebToApp/ci.yml?branch=main&amp;style=flat&amp;label=CI" alt="CI" width="85" height="23"></a>
  <a href="#developer"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&amp;logo=python&amp;logoColor=white" alt="Python 3.10+" width="125" height="23"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=flat" alt="MIT" width="94" height="23"></a>
</p>

<p align="center">
  <a href="https://shiaho.sbs/WebToApp/"><img src="assets/readme/create-ru.svg" alt="Создать приложение" width="304"></a>
  <a href="examples/daybreak.zip?raw=1"><img src="assets/readme/example-ru.svg" alt="Скачать пример · Daybreak.zip" width="304"></a>
</p>

<p align="center">
  <a href="#guide"><img src="assets/readme/guide.svg" alt="" width="23" align="absmiddle">&nbsp;<b>Инструкция</b></a> &nbsp;
  <a href="CLOUD-API.md"><img src="assets/readme/cloud.svg" alt="" width="23" align="absmiddle">&nbsp;<b>API</b></a> &nbsp;
  <a href="DEPLOY.ru.md"><img src="assets/readme/code.svg" alt="" width="23" align="absmiddle">&nbsp;<b>Сервер</b></a>
</p>

</div>

---

<p align="center">
  <a href="#android"><img src="assets/readme/android.svg" alt="Android" width="104"></a>
  <a href="#ios"><img src="assets/readme/ios.svg" alt="iOS" width="71"></a>
  <a href="#macos"><img src="assets/readme/macos.svg" alt="macOS" width="97"></a>
  <a href="#windows"><img src="assets/readme/windows.svg" alt="Windows" width="120"></a>
  <a href="#linux"><img src="assets/readme/linux.svg" alt="Linux" width="89"></a>
</p>

<a name="что-вы-получаете"></a><a name="скриншоты"></a><a name="guide"></a>

## Создайте первое приложение

[Daybreak](examples/daybreak) — таймер на 25 минут. Скачайте [daybreak.zip](examples/daybreak.zip) или создайте свой ZIP-архив с файлами `index.html` и `icon.png` в корне. Ссылки и статистика на снимках взяты с локального тестового сайта.

<p align="center">
  <a href="#share"><b>Ссылка&nbsp;и&nbsp;установка</b></a> &nbsp;
  <a href="#manage"><b>Управление&nbsp;приложениями</b></a> &nbsp;
  <a href="#packages"><b>Пакеты</b></a>
</p>

### 1. Начните со ссылки или файла

Вставьте ссылку в поле **Ссылка на сайт** и нажмите **Начать**. Для Daybreak выберите **HTML-файл** и загрузите ZIP. Также можно загрузить один HTML-файл.

<p align="center"><a href="assets/shots/landing.png"><img src="assets/shots/landing.png" alt="Вкладки URL и HTML на главной странице" width="820"></a></p>

### 2. Проверьте настройки приложения

Проверьте название, цвет и значок. Выберите от 1 до 5 тегов. На вкладках доступны настройки каждой платформы. Для Android можно включить **Полноэкранный режим** и оставить тему **Как в системе**. Если доступна опция **Включить облачное управление**, включите её до сборки, чтобы управлять приложением с первой версии.

<p align="center"><a href="assets/shots/config-platforms.png"><img src="assets/shots/config-platforms.png" alt="Значок Daybreak, теги, облачное управление и настройки Android" width="820"></a></p>

### 3. Добавьте описание и изображения

Откройте раздел **Описание и изображения (необязательно)**. Напишите короткое описание для маркета и более подробный текст для страницы загрузки. Можно добавить до трёх изображений. Версия и префикс имени пакета Android задаются в разделе **Расширенные настройки**. [Изображение для примера](examples/daybreak-preview.png)

<p align="center"><a href="assets/shots/config-about.png"><img src="assets/shots/config-about.png" alt="Описание, изображение и версия Android" width="820"></a></p>

### 4. Выберите видимость

По умолчанию выбран вариант **Всем**, и приложение появится в маркете. Вариант **По ссылке** скроет его из каталога, но страницу сможет открыть любой, у кого есть ссылка. Проверьте выбор и нажмите **Создать приложение**.

<p align="center"><a href="assets/shots/config-publish.png"><img src="assets/shots/config-publish.png" alt="Выбран публичный доступ рядом с кнопкой создания" width="820"></a></p>

<a name="share"></a>

## Ссылка и установка

### 5. Поделитесь страницей загрузки

Проверьте статус каждой платформы. В примере готовы все пять. Нажмите **Открыть страницу загрузки**, чтобы посмотреть результат, или **Копировать ссылку**, чтобы поделиться общей ссылкой.

<p align="center"><a href="assets/shots/generated.png"><img src="assets/shots/generated.png" alt="Все пять платформ готовы, показана общая ссылка" width="820"></a></p>

### 6. Выберите устройство

Сначала предлагается файл для текущего устройства. Остальные варианты доступны в разделе **Другие устройства**. На iPhone или iPad откройте страницу в Safari и следуйте инструкции по установке профиля.

<p align="center"><a href="assets/shots/download-page.png"><img src="assets/shots/download-page.png" alt="Загрузка для macOS и список четырёх других платформ" width="820"></a></p>

### 7. Проверьте описание

Откройте раздел **Об этой странице**, чтобы увидеть добавленные текст и изображения. Ниже посетители могут посмотреть профиль автора, оставить комментарий и при желании поставить оценку.

<p align="center"><a href="assets/shots/about-fold.png"><img src="assets/shots/about-fold.png" alt="Изображение таймера, карточка автора и пример отзыва" width="820"></a></p>

<a name="manage"></a>

## Управление приложениями

### 8. Найдите приложение в маркете

На странице создания прокрутите вниз до раздела **Маркет приложений**. Ищите по названию, фильтруйте по тегу или языку и сортируйте по рейтингу, загрузкам или посещениям.

<p align="center"><a href="assets/shots/market.png"><img src="assets/shots/market.png" alt="Daybreak в маркете, фильтры тегов и языков" width="820"></a></p>

### 9. Обновите приложение

В разделе **Мои приложения** нажмите на приложение, чтобы увидеть статистику. В меню **…** в строке приложения выберите **Обновить приложение** для изменения настроек. В отдельном меню **…** рядом с сортировкой находятся команды **Экспорт истории** и **Импорт истории**.

<p align="center"><a href="assets/shots/history.png"><img src="assets/shots/history.png" alt="Статистика и меню обновления Daybreak" width="820"></a></p>

<a name="packages"></a>

## Размер приложения

Размеры указаны для файлов Daybreak, собранных локально 27 декабря 2026 года без облачного управления. Они зависят от значка, подписи и настроек сборки.

<p align="center"><img src="assets/fig-sizes.svg" alt="Размеры файлов Daybreak" width="820"></p>

| Платформа | Пакет | Daybreak (KiB) | Содержимое |
| --- | --- | --- | --- |
| <a name="android"></a>Android | `Daybreak-android.apk` | **89.5** | Настоящий устанавливаемый WebView APK (подписан v1+v2+v3) |
| <a name="ios"></a>iOS / iPadOS | `Daybreak-ios.mobileconfig` | **15.4** | Профиль конфигурации Web Clip |
| <a name="macos"></a>macOS | `Daybreak-macos.zip` | **161.6** | Бандл `.app` (нативное окно WKWebView + иконка) |
| <a name="windows"></a>Windows | `Daybreak-windows.zip` | **20.6** | Лаунчер `.bat` + помощник ярлыка + иконка |
| <a name="linux"></a>Linux | `Daybreak-linux.tar.gz` | **10.5** | Запись `.desktop` + скрипт установки + иконка |

## Как это работает

<p align="center"><img src="assets/fig-pipeline.svg" alt="Конвейер: ввод URL или HTML → анализ + recipe → пять параллельных сборок → страница приложения с сообществом" width="820"></p>

1. **Ввод** — вставьте URL сайта или загрузите одиночный `.html` / `.zip` с `index.html` внутри. Загруженный HTML хостится на сервере под `/a/<id>/site/...` и упаковывается точно так же, как приложение по URL.
2. **Анализ + recipe** — анализатор загружает страницу и извлекает имя, цвет темы и иконку (мультикандидатный поиск, побеждает лучшее разрешение); всё необходимое для сборки фиксируется в `recipe.json`.
3. **Параллельные сборки** — пять пакетов строятся одновременно; сбой одного (например, отсутствие тулчейна Android) деградирует только эту платформу.
4. **Страница приложения** — страница загрузки рендерит записи установки по платформам, авторское содержимое «Об этой странице» и блок сообщества.

<a name="возможности"></a>

<details>
<summary><b>Возможности</b></summary>

- **Два режима ввода**: URL сайта или собственный HTML (одиночный `.html` или `.zip` с `index.html`) — хостится и упаковывается как любое приложение по URL.
- **Анализ сайта**: имя, цвет темы, иконка в лучшем разрешении и подсчёт рекламы/трекеров/попапов (оценки только для показа).
- **Мультиплатформенная упаковка**, одна сборка → пять артефактов:
  - **Android** — настоящий устанавливаемый WebView APK (подписан v1+v2+v3), у каждого приложения **свой собственный сертификат подписи**.
  - **iOS / iPadOS** — профиль Web Clip `.mobileconfig`, опционально CMS-подпись публичным CA-сертификатом (установка «без подписи»).
  - **macOS** — автономное окно `.app` на WKWebView (без адресной строки, без стороннего браузера).
  - **Windows / Linux** — лёгкие лаунчеры `.bat` / `.desktop`, открывающие системный браузер в режиме приложения.
- **Секция «Об этой странице» от автора**: rich text плюс до 3 изображений на каждой странице приложения. Загрузки проверяются декодированием, очищаются от EXIF и перекодируются в WebP — всё, что больше 800 КБ, сжимается на сервере практически без потерь.
- **Сообщество без аккаунтов**: отпечаток устройства становится постоянной публичной идентичностью (`?u=N`) — редактируемое имя, Markdown-био и аватар. Авторы указываются на своих приложениях и имеют публичную страницу профиля.
- **Комментарии и оценки**: на каждой странице приложения есть лента комментариев с опциональной оценкой 1–5 звёзд; средние значения видны на карточках маркета.
- **Публичный маркет приложений**: фильтры по тегам, поиск и сортировка по новизне, рейтингу (среднее → количество), загрузкам или посещениям — с относительным временем.
- **iPhone и iPad**. Веб-клип открывает целевой URL напрямую. Если адрес изменился, установите обновлённый профиль.
- **История**. Удаление записи из этого браузера сохраняет доступ по ссылке. При окончательном удалении приложения ссылки перестают работать, а файлы на сервере и ключ подписи удаляются.
- **Автоматическая очистка**: приложения без посещений 30 дней собираются автоматически.
- **Опциональный оффлоад на Cloudflare R2**: загрузки перенаправляются на CDN, экономя трафик origin.
- **Многоязычный UI**: 10 языков — English, 简体中文, 日本語, العربية (RTL), Русский, Español, Português, Français, Deutsch, 한국어 — сгенерированные страницы загрузки тоже локализованы.

</details>

<a name="сообщество-без-регистрации"></a>

<details>
<summary><b>Сообщество без регистрации</b></summary>

<p align="center"><img src="assets/fig-community.svg" alt="Отпечаток устройства становится последовательным публичным ID, открывающим атрибуцию автора, профили, комментарии и оценки" width="820"></p>

Регистрации нет: при первом появлении устройства его отпечаток получает последовательный публичный номер. Этот `#N` становится настоящим профилем — задайте отображаемое имя, Markdown-био и аватар, и каждое опубликованное приложение будет нести вашу карточку автора. Другие открывают `?u=N`, чтобы увидеть ваш публичный профиль и опубликованные приложения. Комментарии принимают опциональные звёздные оценки, отражающиеся на каждой карточке маркета.

</details>

<a name="developer"></a>

## Руководство разработчика

### Быстрый старт

Нужен Python 3.10 или новее. Для локальной сборки подписанных APK установите Android SDK, JDK и OpenSSL. См. [руководство по развёртыванию](DEPLOY.ru.md).

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r server/requirements.txt
cp -n .env.example .env
uvicorn server.main:app --host 127.0.0.1 --port 8000
```

Откройте http://127.0.0.1:8000.

> Для локальной разработки переменные окружения не нужны. При публичном развёртывании задайте `PUBLIC_BASE_URL`,
> иначе iPhone не сможет открыть `localhost`. Полный список — в [`.env.example`](../.env.example).

<a name="технологический-стек"></a>

<details>
<summary><b>Технологический стек</b></summary>

- Бэкенд: Python + FastAPI + Uvicorn · SQLite-хранилища (история, задачи, сообщество)
- Фронтенд: чистые HTML / CSS / JS — без шага сборки, отдаётся напрямую бэкендом
- Упаковка: Android SDK (aapt2 / d8 / apksigner / zipalign), JDK, Pillow, OpenSSL
- CI: `pytest tests/` на Python 3.10 / 3.11 / 3.12

</details>

<a name="структура-проекта"></a>

<details>
<summary><b>Структура проекта</b></summary>

```
.
├── index.html                 Главная страница + форма сборки
├── css/ js/ assets/           Статические ассеты фронтенда
│   ├── js/i18n.js             Лёгкий i18n-рантайм (10 языков)
│   ├── js/i18n.<lang>.js      Все переводы
│   ├── js/community.js        Комментарии / оценки / блок автора на страницах приложений
│   └── js/mdmini.js           Крошечный Markdown-рендерер для био
├── server/
│   ├── main.py                Приложение FastAPI и маршруты
│   ├── config.py              Конфигурация через переменные окружения
│   ├── html_site.py           Стейджинг / валидация / отдача HTML-загрузок
│   ├── history_store.py       История по устройству + статистика приложений/посещений (SQLite)
│   ├── community_store.py     Профили, авторы, комментарии, оценки (SQLite)
│   ├── task_store.py          Персистентность очереди сборок (SQLite)
│   └── engine/
│       ├── analyzer.py        Анализ сайта
│       ├── distiller.py       recipe → пакеты + страница загрузки (ядро)
│       ├── apk_builder.py     Сборка и подпись Android APK
│       ├── mobileconfig_signer.py  Подпись профилей iOS
│       ├── cache.py           Кэши загрузок/иконок
│       └── storage.py         Оффлоад на Cloudflare R2
├── certs/                     Материалы подписи (приватные ключи не коммитятся)
└── generated/                 Приложения и данные, генерируемые в рантайме (не коммитятся)
```

</details>

### Развёртывание

> Полное пошаговое руководство по продакшену (systemd, Nginx, HTTPS, Android/iOS, R2) — в **[DEPLOY.ru.md](DEPLOY.ru.md)**.

В продакшене обычно запускают под systemd за reverse-прокси Nginx:

<details>
<summary><b>/etc/systemd/system/webtoapp.service</b></summary>

```ini
[Unit]
Description=WebToApp
After=network.target

[Service]
WorkingDirectory=/path/to/web-to-app
Environment=PUBLIC_BASE_URL=https://your-domain.com
ExecStart=/path/to/web-to-app/venv/bin/uvicorn server.main:app --host 127.0.0.1 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

</details>

Для подписи профилей iOS (установка «без подписи») см. настройку сертификатов в [`certs/README.md`](../certs/README.md).

<a name="как-работает-оффлоад-на-cloudflare-r2"></a>

<details>
<summary><b>Как работает оффлоад на Cloudflare R2</b></summary>

Сгенерированные установщики могут быть большими, и отдавать каждую загрузку с origin тратит его трафик. С настроенным R2:

1. **После каждой сборки** каждый файл из `generated/<app_id>/downloads/` зеркалируется в R2 под ключом `<app_id>/downloads/<filename>` (`server/engine/storage.py`), а полученные публичные URL записываются в `recipe.json` приложения как карта `downloads_cdn`.
2. **При загрузке** `GET /a/<id>/download/<platform>` предпочитает CDN-URL из `downloads_cdn` и отдаёт **302-редирект** на R2; при его отсутствии — откат на локальную стриминговую отдачу. Origin тратит CPU на сборках, а не трафик на каждой пересылке или сканировании QR.
3. **При очистке** объекты приложения под `<app_id>/` удаляются из R2 вместе с локальными данными.

Если любая переменная `R2_*` не задана, функция неактивна и загрузки отдаются локально — ничего не ломается. Приложения, созданные до включения R2, можно мигрировать через `python -m server.scripts.backfill_r2`. Полные шаги (бакет, API-токен, публичный доступ, собственный домен, бэкфилл) — в [DEPLOY.ru.md §11](DEPLOY.ru.md#11-выгрузка-в-cloudflare-r2-опционально).

</details>

<a name="замечания-по-безопасности"></a>

<details>
<summary><b>Замечания по безопасности</b></summary>

- Все секреты (R2, Cloudflare, пароли подписи) читаются из переменных окружения; в репозитории нет реальных учётных данных.
- **Приватные ключи подписи (`certs/*.keystore`, `certs/app-keys/`) и данные рантайма (`generated/`) исключены через `.gitignore` по умолчанию — никогда их не коммитьте.**
- Каждое сгенерированное Android-приложение использует собственный независимый сертификат подписи — это предотвращает массовую маркировку отпечатка сертификата и позволяет обновлять приложение на месте.
- Загружаемые авторами изображения «Об этой странице» проверяются декодированием через Pillow, ограничены потолками сырого размера / пикселей / количества, очищаются от метаданных и перекодируются в WebP — они никогда не отдаются в том виде, в каком были загружены.
- Пользовательский текст HTML-экранируется при рендере; медиа-маршруты приложений разрешают только сгенерированные сервером имена файлов.

</details>

## Контакты

Группа QQ **947508787**

## Лицензия

[MIT](../LICENSE)
