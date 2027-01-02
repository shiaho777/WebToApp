import json
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = ("en", "zh", "ja", "ko", "ar", "ru", "es", "pt", "fr", "de")
NEW_KEYS = (
    "config.appearanceTitle",
    "config.appearanceSystem",
    "config.appearanceLight",
    "config.appearanceDark",
    "config.appearanceHint",
    "cloud.enableManagement",
    "cloud.claimDaily",
    "cloud.claimLimit",
    "cloud.claimDenied",
    "cloud.createHint",
    "cloud.createUnavailable",
    "ui.close",
    "ui.cancel",
    "ui.confirm",
    "analysis.statusFailed",
    "analysis.iconLoading",
    "analysis.waiting",
    "analysis.statusPartial",
    "analysis.partialNotice",
    "analysis.failed.generic",
    "analysis.failed.network",
    "analysis.failed.hint",
    "market.loadFailed",
    "market.retry",
    "stats.generated",
    "stats.downloads",
    "stats.views",
    "profile.saveFailed",
)


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _strings_src() -> str:
    return "\n".join(_read(f"js/i18n.{lang}.js") for lang in LANGS)


class FrontendFeedbackTests(unittest.TestCase):
    def test_index_loads_ui_helpers_before_app(self):
        html = _read("index.html")
        self.assertIn("js/ui.js?v=", html)
        self.assertLess(html.index("js/ui.js"), html.index("js/app.v5.js"))

    def test_ui_helpers_expose_toast_and_confirm(self):
        src = _read("js/ui.js")
        self.assertIn("window.WtaUI", src)
        self.assertIn("aria-live", src)

    def test_no_unguarded_native_dialogs(self):
        pattern = re.compile(r"(?<![\w.])(?:window\.)?(alert|confirm)\(")
        for rel in ("js/app.v5.js", "js/community.js", "js/market.js", "js/board.js", "js/profile.js"):
            lines = _read(rel).splitlines()
            for no, line in enumerate(lines, 1):
                if not pattern.search(line):
                    continue
                context = "\n".join(lines[max(0, no - 3):no])
                self.assertIn(
                    "WtaUI", context,
                    f"{rel}:{no} uses a native dialog without a WtaUI fallback guard",
                )

    def test_new_strings_exist_in_every_language(self):
        src = _strings_src()
        blocks = {lang: "" for lang in LANGS}
        for match in re.finditer(r"R\('(\w+)',\s*\{(.*?)\}\);", src, re.S):
            lang, body = match.group(1), match.group(2)
            if lang in blocks:
                blocks[lang] += body
        for lang in LANGS:
            for key in NEW_KEYS:
                self.assertIn(f"'{key}'", blocks[lang], f"{key} missing for {lang}")

    def test_failed_analysis_has_warn_styles(self):
        css = _read("css/style.css")
        self.assertIn(".status-badge.warn", css)
        self.assertIn(".analysis-item .value.warn", css)


class AnnouncementTests(unittest.TestCase):

    TITLES = {
        "en": "A calmer homepage, cleaner market and no ads",
        "zh": "首页更简洁，市场信息更完整，广告已移除",
        "ja": "ホームを整理、マーケットを充実、広告を廃止",
        "ar": "صفحة رئيسية أهدأ وسوق أوضح وبلا إعلانات",
        "ru": "Спокойнее главная, понятнее рынок, без рекламы",
        "es": "Inicio más limpio, mercado más claro y sin anuncios",
        "pt": "Início mais limpo, mercado mais claro e sem anúncios",
        "fr": "Accueil plus sobre, marché plus clair, sans publicité",
        "de": "Ruhigere Startseite, klarerer Markt, keine Werbung",
        "ko": "홈을 정리하고 마켓을 보강했으며 광고를 없앴습니다",
    }

    PERF_TITLES = {
        "en": "Faster homepage, Korean support and market language filters",
        "zh": "首页更快、韩语上线、市场支持语言筛选",
        "ja": "ホーム高速化、韓国語対応、マーケットの言語フィルター",
        "ko": "홈 속도 개선, 한국어 지원, 마켓 언어 필터",
        "ar": "صفحة أسرع ودعم الكورية ومرشح لغة السوق",
        "ru": "Быстрее главная, корейский язык и фильтр рынка по языку",
        "es": "Portada más rápida, coreano y filtro de idioma del mercado",
        "pt": "Início mais rápido, coreano e filtro de idioma do mercado",
        "fr": "Accueil plus rapide, coréen et filtre de langue du marché",
        "de": "Schnellere Startseite, Koreanisch und Sprachfilter im Markt",
    }

    def test_notice_is_published_in_every_language(self):
        src = _read("js/announcements.js")
        self.assertIn("2026-11-05-site-refresh", src)
        self.assertIn("2026-11-05T16:30:00Z", src)
        for lang, title in self.TITLES.items():
            self.assertIn(f'"{lang}": "{title}"', src, lang)

    def test_progressive_loading_notice_is_newest_and_translated(self):
        src = _read("js/announcements.js")
        self.assertIn("2026-11-06-faster-homepage", src)
        self.assertIn("2026-11-06T06:20:00Z", src)
        self.assertLess(
            src.index("2026-11-06-faster-homepage"),
            src.index("2026-11-05-site-refresh"),
        )
        for lang, title in self.PERF_TITLES.items():
            self.assertIn(f'"{lang}": "{title}"', src, lang)

    def test_progressive_loading_notice_covers_all_recent_changes(self):
        src = _read("js/announcements.js")
        block = src[
            src.index('"id": "2026-11-06-faster-homepage"'):
            src.index('"id": "2026-11-05-site-refresh"')
        ]
        for marker in (
            "Korean is now available",
            "language categories and a language filter",
            "first screen is faster",
            "start loading before the main script",
            "next page automatically",
            "cached on this device",
            "for 24 hours",
            "24 小时",
        ):
            self.assertIn(marker, block)
        for lang in ("en", "zh", "ja", "ko", "ar", "ru", "es", "pt", "fr", "de"):
            match = re.search(rf'"{lang}": \[\n(.*?)\n\s+\]', block, re.S)
            self.assertIsNotNone(match, lang)
            self.assertEqual(len(re.findall(r'^\s+"', match.group(1), re.M)), 6, lang)

    SPEED_ICON_TITLES = {
        "en": "Faster builds, full market search and a new icon policy",
        "zh": "构建提速、市场搜索补全，图标新规上线",
        "ja": "ビルド高速化、マーケット検索の完全対応、アイコン新ルール",
        "ko": "빌드 속도 개선, 마켓 검색 완전 지원, 새 아이콘 정책",
        "ar": "بناء أسرع وبحث شامل في السوق وسياسة أيقونات جديدة",
        "ru": "Быстрее сборка, полный поиск по рынку и новая политика значков",
        "es": "Generación más rápida, búsqueda completa y nueva política de iconos",
        "pt": "Geração mais rápida, busca completa e nova política de ícones",
        "fr": "Génération plus rapide, recherche complète et nouvelle politique d’icônes",
        "de": "Schnellere Builds, vollständige Marktsuche und neue Symbol-Regeln",
    }

    def test_speed_and_icons_notice_is_newest_and_translated(self):
        src = _read("js/announcements.js")
        self.assertIn("2026-11-16-speed-and-icons", src)
        self.assertIn("2026-11-16T14:30:00Z", src)
        self.assertLess(
            src.index("2026-11-16-speed-and-icons"),
            src.index("2026-11-06-faster-homepage"),
        )
        for lang, title in self.SPEED_ICON_TITLES.items():
            self.assertIn(f'"{lang}": "{title}"', src, lang)

    def test_speed_and_icons_notice_covers_the_round(self):
        src = _read("js/announcements.js")
        block = src[
            src.index('"id": "2026-11-16-speed-and-icons"'):
            src.index('"id": "2026-11-06-faster-homepage"')
        ]
        for marker in (
            "publishing to the market now requires a usable icon",
            "48 hours",
            "7-day window is gone",
            "every public app",
            "only your language",
            "48 小时",
            "7 天窗口已取消",
        ):
            self.assertIn(marker, block)
        for lang in ("en", "zh", "ja", "ko", "ar", "ru", "es", "pt", "fr", "de"):
            match = re.search(rf'"{lang}": \[\n(.*?)\n\s+\]', block, re.S)
            self.assertIsNotNone(match, lang)
            self.assertEqual(len(re.findall(r'^\s+"', match.group(1), re.M)), 6, lang)

    def test_korean_is_available_everywhere(self):
        self.assertIn("'ko'", _read("js/i18n.js"))
        self.assertIn("ko: '한국어'", _read("js/i18n.js"))
        self.assertIn("'ko'", _read("js/community.js"))
        self.assertIn('"ko": {', _read("server/engine/page_strings.py"))

    def test_notice_script_is_cache_busted(self):
        html = _read("index.html")
        self.assertIn("js/announcements.js?v=20261227-builds-fullscreen", html)

    def test_build_recovery_and_fullscreen_notice(self):
        src = _read("js/announcements.js").split("var NOTICES = [", 1)[1].lstrip()
        notice, end = json.JSONDecoder().raw_decode(src)
        previous, _ = json.JSONDecoder().raw_decode(src[end:].lstrip(", \r\n"))
        self.assertEqual(notice["id"], "2026-12-27-build-recovery-and-fullscreen")
        self.assertEqual(src.count(notice["id"]), 1)
        self.assertEqual(previous["id"], "2026-12-27-local-icons-and-downloads")
        self.assertGreater(notice["publishedAt"], previous["publishedAt"])
        self.assertTrue(notice["publishedAt"].endswith("Z"))
        self.assertEqual(set(notice["title"]), set(LANGS))
        self.assertEqual(set(notice["paragraphs"]), set(LANGS))
        labels = (
            ("build.step.queued",),
            ("HTML", "ZIP", "build.resumeUpload", "build.verifyAgain"),
            ("6", "build.checkSubmission"),
            ("Android", "config.immersiveTitle"),
            ("APK", "history.title", "update.action"),
        )
        for lang in LANGS:
            with self.subTest(lang=lang):
                self.assertIn("Android", notice["title"][lang])
                paragraphs = notice["paragraphs"][lang]
                self.assertEqual(len(paragraphs), len(labels))
                strings = _read(f"js/i18n.{lang}.js")
                for paragraph, keys in zip(paragraphs, labels):
                    for key in keys:
                        if "." not in key:
                            self.assertIn(key, paragraph)
                            continue
                        match = re.search(rf"""'{re.escape(key)}':\s*(['"])(.*?)\1""", strings)
                        self.assertIsNotNone(match, key)
                        self.assertIn(match.group(2), paragraph)

    def test_local_icons_and_downloads_notice(self):
        src = _read("js/announcements.js")
        start = src.index('"id": "2026-12-27-local-icons-and-downloads"')
        src = src[src.rindex("{", 0, start):]
        notice, end = json.JSONDecoder().raw_decode(src)
        previous, _ = json.JSONDecoder().raw_decode(src[end:].lstrip(", \r\n"))
        self.assertEqual(notice["id"], "2026-12-27-local-icons-and-downloads")
        self.assertEqual(src.count(notice["id"]), 1)
        self.assertEqual(previous["id"], "2026-12-26-android-appearance-and-layout")
        self.assertGreater(notice["publishedAt"], previous["publishedAt"])
        self.assertTrue(notice["publishedAt"].endswith("Z"))
        self.assertEqual(set(notice["title"]), set(LANGS))
        self.assertEqual(set(notice["paragraphs"]), set(LANGS))
        for lang in LANGS:
            with self.subTest(lang=lang):
                self.assertTrue(notice["title"][lang].strip())
                paragraphs = notice["paragraphs"][lang]
                self.assertEqual(len(paragraphs), 4)
                self.assertTrue(all(p.strip() for p in paragraphs))
                self.assertIn("512 × 512", paragraphs[0])
                for count in ("297", "18"):
                    self.assertIn(count, paragraphs[1])
                self.assertIn("PWA", paragraphs[2])
                for platform in ("Android", "iOS", "Windows", "macOS", "Linux"):
                    self.assertIn(platform, paragraphs[3])

    def test_android_appearance_and_layout_notice(self):
        src = _read("js/announcements.js")
        start = src.index('"id": "2026-12-26-android-appearance-and-layout"')
        src = src[src.rindex("{", 0, start):]
        notice, end = json.JSONDecoder().raw_decode(src)
        previous, _ = json.JSONDecoder().raw_decode(src[end:].lstrip(", \r\n"))
        self.assertEqual(notice["id"], "2026-12-26-android-appearance-and-layout")
        self.assertEqual(src.count(notice["id"]), 1)
        self.assertEqual(previous["id"], "2026-12-26-cloud-and-market")
        self.assertGreater(notice["publishedAt"], previous["publishedAt"])
        self.assertTrue(notice["publishedAt"].endswith("Z"))
        self.assertEqual(set(notice["title"]), set(LANGS))
        self.assertEqual(set(notice["paragraphs"]), set(LANGS))
        for lang in LANGS:
            with self.subTest(lang=lang):
                self.assertIn("Android", notice["title"][lang])
                paragraphs = notice["paragraphs"][lang]
                self.assertEqual(len(paragraphs), 6)
                self.assertTrue(all(p.strip() for p in paragraphs))
                self.assertIn("APK", paragraphs[1])
                self.assertIn("HTML", paragraphs[2])
                self.assertIn("ZIP", paragraphs[2])
                strings = _read(f"js/i18n.{lang}.js")
                for key in ("config.appearanceTitle", "config.appearanceLight", "config.appearanceDark",
                            "history.title", "update.action"):
                    match = re.search(rf"""'{re.escape(key)}':\s*(['"])(.*?)\1""", strings)
                    self.assertIsNotNone(match, key)
                    self.assertIn(match.group(2), " ".join(paragraphs[:2]))

    def test_cloud_and_market_notice(self):
        src = _read("js/announcements.js")
        start = src.index('"id": "2026-12-26-cloud-and-market"')
        src = src[src.rindex("{", 0, start):]
        notice, end = json.JSONDecoder().raw_decode(src)
        previous, _ = json.JSONDecoder().raw_decode(src[end:].lstrip(", \r\n"))
        self.assertEqual(notice["id"], "2026-12-26-cloud-and-market")
        self.assertEqual(src.count(notice["id"]), 1)
        self.assertEqual(previous["id"], "2026-12-26-web-interface")
        self.assertGreater(notice["publishedAt"], previous["publishedAt"])
        self.assertTrue(notice["publishedAt"].endswith("Z"))
        self.assertEqual(set(notice["title"]), set(LANGS))
        self.assertEqual(set(notice["paragraphs"]), set(LANGS))
        for lang in LANGS:
            self.assertTrue(notice["title"][lang].strip(), lang)
            paragraphs = notice["paragraphs"][lang]
            self.assertEqual(len(paragraphs), 6, lang)
            self.assertTrue(all(p.strip() for p in paragraphs), lang)
            for keyword in ("Android", "Windows", "Linux", "iOS", "iPadOS", "macOS", "RGB", "HEX"):
                self.assertIn(keyword, " ".join(paragraphs), lang)
        for label in ("启用云管理", "启用管理应用", "管理应用", "构建更新", "全量发布", "网格", "列表"):
            self.assertIn(label, " ".join(notice["paragraphs"]["zh"]))

    def test_web_interface_notice(self):
        src = _read("js/announcements.js")
        start = src.index('"id": "2026-12-26-web-interface"')
        src = src[src.rindex("{", 0, start):]
        notice, end = json.JSONDecoder().raw_decode(src)
        previous, _ = json.JSONDecoder().raw_decode(src[end:].lstrip(", \r\n"))
        self.assertEqual(notice["id"], "2026-12-26-web-interface")
        self.assertEqual(src.count(notice["id"]), 1)
        self.assertEqual(previous["id"], "2026-12-24-builds-and-downloads")
        self.assertGreater(notice["publishedAt"], previous["publishedAt"])
        self.assertTrue(notice["publishedAt"].endswith("Z"))
        self.assertEqual(set(notice["title"]), set(LANGS))
        self.assertEqual(set(notice["paragraphs"]), set(LANGS))
        for lang in LANGS:
            self.assertTrue(notice["title"][lang].strip(), lang)
            paragraphs = notice["paragraphs"][lang]
            self.assertEqual(len(paragraphs), 5, lang)
            self.assertTrue(all(p.strip() for p in paragraphs), lang)
            for keyword in ("HTML", "ZIP", "iOS"):
                self.assertIn(keyword, " ".join(paragraphs), lang)

    def test_builds_and_downloads_notice(self):
        src = _read("js/announcements.js")
        start = src.index('"id": "2026-12-24-builds-and-downloads"')
        self.assertLess(start, src.index("2026-12-09-create-page-restored"))
        notice, _ = json.JSONDecoder().raw_decode(src[src.rindex("{", 0, start):])
        self.assertEqual(set(notice["title"]), set(LANGS))
        self.assertEqual(set(notice["paragraphs"]), set(LANGS))
        for lang in LANGS:
            self.assertTrue(notice["title"][lang].strip())
            paragraphs = notice["paragraphs"][lang]
            self.assertEqual(len(paragraphs), 9)
            self.assertTrue(all(p.strip() for p in paragraphs))
            for keyword in ("HTML", "Android", "macOS"):
                self.assertIn(keyword, " ".join(paragraphs))

    DECEMBER_TITLES = {
        "en": "The create page is back, and uploads are bigger and faster",
        "zh": "创建页恢复熟悉的样子，上传更大更快",
        "ja": "作成画面を元のレイアウトに戻し、アップロードはより大きく速く",
        "ko": "생성 화면이 익숙한 모습으로 돌아왔고, 업로드는 더 크고 빠르게",
        "ar": "عادت صفحة الإنشاء إلى شكلها المألوف، والرفع أكبر وأسرع",
        "ru": "Страница создания вернулась к привычному виду, загрузка стала больше и быстрее",
        "es": "La página de creación vuelve a su forma habitual y las subidas son mayores y más rápidas",
        "pt": "A página de criação voltou ao formato de sempre, e os envios ficaram maiores e mais rápidos",
        "fr": "La page de création retrouve sa forme habituelle, les envois sont plus grands et plus rapides",
        "de": "Die Erstellungsseite ist zurück im gewohnten Look, Uploads sind größer und schneller",
    }

    def test_december_notice_is_newest_and_translated(self):
        src = _read("js/announcements.js")
        self.assertIn("2026-12-09-create-page-restored", src)
        self.assertIn("2026-12-09T14:00:00Z", src)
        self.assertLess(
            src.index("2026-12-09-create-page-restored"),
            src.index("2026-12-07-workspace-and-cloud"),
        )
        for lang, title in self.DECEMBER_TITLES.items():
            self.assertIn(f'"{lang}": "{title}"', src, lang)

    def test_december_notice_covers_the_round(self):
        src = _read("js/announcements.js")
        block = src[
            src.index('"id": "2026-12-09-create-page-restored"'):
            src.index('"id": "2026-12-07-workspace-and-cloud"')
        ]
        for marker in (
            "Finish creating",
            "expanded by default",
            "50 MB",
            "in chunks",
            "three HTML apps over 50 MB",
            "service worker",
            "we were careless",
            "完成创建",
            "默认展开",
            "分片上传",
            "疏忽",
        ):
            self.assertIn(marker, block)
        for lang in ("en", "zh", "ja", "ko", "ar", "ru", "es", "pt", "fr", "de"):
            match = re.search(rf'"{lang}": \[\n(.*?)\n\s+\]', block, re.S)
            self.assertIsNotNone(match, lang)
            self.assertEqual(len(re.findall(r'^\s+"', match.group(1), re.M)), 8, lang)

    WORKSPACE_TITLES = {
        "en": "A new workspace, in-place updates and managed apps",
        "zh": "工作台改版、应用可原地更新，云管理上线",
        "ja": "ワークスペース刷新、アプリの内包更新、マネージドアプリ",
        "ko": "새 작업 공간, 앱 제자리 업데이트, 관리형 앱",
        "ar": "مساحة عمل جديدة وتحديثات في المكان وتطبيقات مُدارة",
        "ru": "Новое рабочее пространство, обновления на месте и управляемые приложения",
        "es": "Nuevo espacio de trabajo, actualizaciones en el sitio y apps gestionadas",
        "pt": "Novo espaço de trabalho, atualizações no lugar e apps gerenciados",
        "fr": "Nouvel espace de travail, mises à jour sur place et apps gérées",
        "de": "Neuer Arbeitsbereich, Updates an Ort und Stelle und verwaltete Apps",
    }

    def test_workspace_notice_is_newest_and_translated(self):
        src = _read("js/announcements.js")
        self.assertIn("2026-12-07-workspace-and-cloud", src)
        self.assertIn("2026-12-07T12:30:00Z", src)
        self.assertLess(
            src.index("2026-12-07-workspace-and-cloud"),
            src.index("2026-11-18-anti-abuse"),
        )
        for lang, title in self.WORKSPACE_TITLES.items():
            self.assertIn(f'"{lang}": "{title}"', src, lang)

    def test_workspace_notice_covers_the_round(self):
        src = _read("js/announcements.js")
        block = src[
            src.index('"id": "2026-12-07-workspace-and-cloud"'):
            src.index('"id": "2026-11-18-anti-abuse"')
        ]
        for marker in (
            "/WebToApp/",
            "update an existing app in place",
            "feedback board",
            "Dark mode",
            "fill the whole square",
            "activation codes",
            "原地更新",
            "反馈区",
            "暗色模式",
        ):
            self.assertIn(marker, block)
        for lang in ("en", "zh", "ja", "ko", "ar", "ru", "es", "pt", "fr", "de"):
            match = re.search(rf'"{lang}": \[\n(.*?)\n\s+\]', block, re.S)
            self.assertIsNotNone(match, lang)
            self.assertEqual(len(re.findall(r'^\s+"', match.group(1), re.M)), 9, lang)

    ANTI_ABUSE_TITLES = {
        "en": "Staying fast and free: new anti-abuse defenses",
        "zh": "更快更稳的免费服务：反滥用加固上线",
        "ja": "速さと無料を守る：不正利用対策を強化",
        "ko": "빠르고 무료로 유지: 악용 방지 강화",
        "ar": "أسرع ومجاني دائماً: دفاعات جديدة ضد إساءة الاستخدام",
        "ru": "Быстро и бесплатно: новая защита от злоупотреблений",
        "es": "Rápido y gratis: nuevas defensas contra el abuso",
        "pt": "Rápido e grátis: novas defesas contra abuso",
        "fr": "Rapide et gratuit : nouvelles défenses anti-abus",
        "de": "Schnell und kostenlos: neue Schutzmaßnahmen gegen Missbrauch",
    }

    def test_anti_abuse_notice_is_newest_and_translated(self):
        src = _read("js/announcements.js")
        self.assertIn("2026-11-18-anti-abuse", src)
        self.assertIn("2026-11-18T01:30:00Z", src)
        self.assertLess(
            src.index("2026-11-18-anti-abuse"),
            src.index("2026-11-16-speed-and-icons"),
        )
        for lang, title in self.ANTI_ABUSE_TITLES.items():
            self.assertIn(f'"{lang}": "{title}"', src, lang)

    def test_anti_abuse_notice_covers_the_defenses(self):
        src = _read("js/announcements.js")
        block = src[
            src.index('"id": "2026-11-18-anti-abuse"'):
            src.index('"id": "2026-11-16-speed-and-icons"')
        ]
        for marker in (
            "invisible proof-of-work",
            "no accounts and no captchas",
            "per IP per day",
            "无账号、无验证码",
        ):
            self.assertIn(marker, block)
        self.assertNotIn("72 hours", block)
        self.assertNotIn("72 小时", block)
        for lang in ("en", "zh", "ja", "ko", "ar", "ru", "es", "pt", "fr", "de"):
            match = re.search(rf'"{lang}": \[\n(.*?)\n\s+\]', block, re.S)
            self.assertIsNotNone(match, lang)
            self.assertEqual(len(re.findall(r'^\s+"', match.group(1), re.M)), 5, lang)


class FrontendResilienceTests(unittest.TestCase):

    def test_market_error_state_is_distinct_from_empty(self):
        html = _read("index.html")
        self.assertIn('id="market-error"', html)
        self.assertIn('id="market-retry"', html)
        self.assertIn('id="market-empty"', html)

    def test_market_ignores_stale_responses(self):
        src = _read("js/market.js")
        self.assertIn("marketRequestSeq", src)
        self.assertIn("seq !== marketRequestSeq", src)

    def test_workspace_navigation_has_shareable_pages_and_focus(self):
        html = _read("index.html")
        pages = _read("js/pages.js")
        for view in ("history", "board", "profile"):
            self.assertIn(f'href="?view={view}"', html)
            self.assertIn(f'data-screen="{view}" hidden', html)
        nav = html.split('<nav class="workspace-nav"', 1)[1].split('</nav>', 1)[0]
        self.assertEqual(re.findall(r'data-page="([^"]+)"', nav), ["create", "history", "board"])
        self.assertIn('id="market-section"', html.split('data-screen="create"', 1)[1].split('data-screen="cloud"', 1)[0])
        self.assertIn("params.get('u')", pages)
        self.assertIn("addEventListener('popstate'", pages)
        self.assertIn("heading.focus(", pages)
        self.assertIn("link.setAttribute('aria-current', 'page')", pages)

    def test_nav_scroll_uses_class_not_inline_style(self):
        src = _read("js/app.v5.js")
        self.assertNotIn("nav.style.background", src)
        self.assertIn("is-scrolled", src)
        self.assertIn("#nav.is-scrolled", _read("css/style.css"))

    def test_chinese_market_empty_text_typo_fixed(self):
        self.assertNotIn("公链应用", _strings_src())


class FrontendPerformanceTests(unittest.TestCase):

    def _font_urls(self):
        pattern = re.compile(r'https://fonts\.googleapis\.com/css2\?[^"]+')
        return {
            rel: pattern.findall(_read(rel))
            for rel in ("index.html", "server/engine/distiller.py")
        }

    def test_font_request_skips_unused_weights(self):
        for rel, urls in self._font_urls().items():
            self.assertTrue(urls, f"{rel} has no font link")
            for url in urls:
                self.assertNotIn("900", url, rel)
                self.assertNotIn("Spectral:wght@400", url, rel)

    def test_nav_logo_uses_small_asset_with_dimensions(self):
        self.assertTrue((ROOT / "assets/site-logo-96.png").is_file())
        for rel in ("index.html", "server/engine/distiller.py"):
            src = _read(rel)
            self.assertRegex(
                src,
                r'<img src="/?assets/site-logo-96\.png\?v=[\w-]+" alt="WebToApp" width="28" height="28">',
                rel,
            )
            self.assertNotIn('src="assets/site-logo.jpg"', src, rel)
            self.assertNotIn('src="/assets/site-logo.jpg"', src, rel)

    def test_web_brand_icons_have_white_backgrounds_and_dark_gray_marks(self):
        from PIL import Image

        css = _read("css/theme.css")
        for rule in re.finditer(r"[^{}]*\.(?:logo|brand)[^{}]*> img\s*\{([^}]*)\}", css):
            self.assertNotRegex(rule.group(1), r"(?:filter|mix-blend-mode):")
        for name in ("site-logo-96", "apple-touch-icon", "icon-192", "icon-512"):
            with self.subTest(icon=name), Image.open(ROOT / f"assets/{name}.png") as icon:
                colors = sorted(icon.convert("RGB").getcolors(icon.width * icon.height), reverse=True)
                self.assertEqual([rgb for _, rgb in colors[:2]], [(255, 255, 255), (44, 44, 46)])

    def test_web_brand_icon_versions_match(self):
        version = "?v=20270102-white"
        for source in ("index.html", "server/engine/distiller.py"):
            self.assertEqual(_read(source).count("/assets/site-logo-96.png" + version), 2)
        self.assertIn("/assets/apple-touch-icon.png" + version, _read("index.html"))
        self.assertIn("/manifest.webmanifest" + version, _read("index.html"))
        for icon in json.loads(_read("manifest.webmanifest"))["icons"]:
            self.assertTrue(icon["src"].endswith(version), icon["src"])

    def test_ios_browser_and_install_colors(self):
        manifest = json.loads(_read("manifest.webmanifest"))
        self.assertEqual(manifest["background_color"], "#f2f2f7")
        self.assertEqual(manifest["theme_color"], "#f2f2f7")
        self.assertIn('name="theme-color" content="#f2f2f7"', _read("index.html"))
        self.assertIn("dark ? '#000000'", _read("js/theme.js"))

    def test_dynamic_images_are_lazy(self):
        src = _read("js/app.v5.js")
        for line in src.splitlines():
            if "<img " in line:
                self.assertIn('loading="lazy"', line, line.strip())

    def test_count_up_respects_reduced_motion(self):
        src = _read("js/app.v5.js")
        self.assertIn("prefers-reduced-motion: reduce", src)
        self.assertRegex(src, r"function animateCount[\s\S]{0,200}reducedMotionQuery")

    def test_no_stale_repository_links(self):
        for rel in ["index.html", *sorted(str(p.relative_to(ROOT)) for p in (ROOT / "docs").glob("DEPLOY*.md"))]:
            self.assertNotIn("shiahonb777", _read(rel), rel)

    def test_compression_middleware_is_installed(self):
        src = _read("server/main.py")
        self.assertIn("app.add_middleware(TextCompressionMiddleware)", src)


class FrontendDesignSystemTests(unittest.TestCase):

    def setUp(self):
        self.css = _read("css/style.css") + _read("css/library.css") + _read("css/workspace.css")

    def test_dark_palette_is_defined(self):
        theme_css = _read("css/theme.css")
        self.assertIn(':root[data-theme="dark"]', theme_css)
        self.assertRegex(theme_css, r"color-scheme:\s*dark")
        for token in ("paper", "surface", "ink", "primary"):
            self.assertRegex(theme_css, rf"--{token}:\s*[^;]+;")

    def test_no_hard_coded_ink_channels(self):
        root_end = self.css.index("}")
        body = self.css[root_end:]
        self.assertNotRegex(body, r"rgba\(\s*30\s*,\s*25\s*,\s*20\s*,")

    def test_every_custom_property_is_defined(self):
        styles = self.css + _read("css/theme.css")
        css = re.sub(r"/\*[\s\S]*?\*/", "", styles)
        used = set(re.findall(r"var\(\s*(--[\w-]+)", css))
        defined = set(re.findall(r"(--[\w-]+)\s*:", css))
        self.assertEqual(sorted(used - defined), [])

    def test_hero_is_not_forced_to_full_viewport(self):
        match = re.search(r"#hero\s*\{([^}]*)\}", self.css)
        self.assertIsNotNone(match)
        self.assertNotIn("100vh", match.group(1))

    def test_url_validation_uses_state_class(self):
        src = _read("js/app.v5.js")
        self.assertNotIn("urlInput.style.boxShadow", src)
        self.assertIn("classList.add('is-invalid')", src)
        self.assertIn(".url-input-wrap.is-invalid", self.css)

    def test_ui_helpers_follow_tokens_with_light_fallbacks(self):
        src = _read("js/ui.js")
        css_lines = [line for line in src.splitlines() if line.strip().startswith("'.wta-")]
        self.assertTrue(css_lines)
        for line in css_lines:
            stripped = re.sub(r"var\([^()]*(?:\([^()]*\)[^()]*)*\)", "", line)
            self.assertNotRegex(stripped, r"#[0-9a-fA-F]{3,6}\b", line.strip())


def _hex_luminance(value):
    value = value.lstrip("#")
    channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a, b):
    hi, lo = sorted((_hex_luminance(a), _hex_luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class BrandAndComponentSystemTests(unittest.TestCase):

    ICONS = (
        "assets/site-logo.jpg",
        "assets/site-logo-96.png",
        "assets/apple-touch-icon.png",
        "assets/icon-192.png",
        "assets/icon-512.png",
    )

    def setUp(self):
        self.css = _read("css/style.css") + _read("css/library.css") + _read("css/workspace.css")
        self.root = _read("css/theme.css").split("}", 1)[0]

    def test_icon_files_exist(self):
        for rel in self.ICONS:
            self.assertTrue((ROOT / rel).is_file(), rel)

    def test_pages_reference_new_icon_set(self):
        html = _read("index.html")
        self.assertIn('href="/assets/site-logo-96.png', html)
        self.assertIn('rel="apple-touch-icon"', html)
        self.assertIn('rel="manifest"', html)
        self.assertIn("/assets/site-logo-96.png", _read("server/engine/distiller.py"))
        for rel in ("index.html", "server/engine/distiller.py", "manifest.webmanifest"):
            self.assertNotIn("logo.svg", _read(rel), rel)

    def test_no_ads_or_privacy_page(self):
        html = _read("index.html")
        self.assertNotIn("googlesyndication", html)
        self.assertNotIn("adsbygoogle", html)
        self.assertNotIn("/privacy.html", html)
        self.assertFalse((ROOT / "privacy.html").exists())
        self.assertFalse((ROOT / "ads.txt").exists())

    def test_manifest_declares_installable_icons(self):
        import json

        manifest = json.loads(_read("manifest.webmanifest"))
        sizes = {icon.get("sizes") for icon in manifest.get("icons", [])}
        self.assertTrue({"192x192", "512x512"} <= sizes)
        for icon in manifest["icons"]:
            self.assertTrue((ROOT / icon["src"].lstrip("/").split("?")[0]).is_file(), icon["src"])

    def test_manifest_mime_type_is_registered(self):
        self.assertIn("application/manifest+json", _read("server/main.py"))

    def test_ios_palettes_and_contrast(self):
        dark = _read("css/theme.css").split(':root[data-theme="dark"] {', 1)[1].split("}", 1)[0]
        palettes = (
            (self.root, "#000000", "#f2f2f7", "#ffffff", "#34c759", "#e9e9ea", "#0088ff"),
            (dark, "#ffffff", "#000000", "#1c1c1e", "#30d158", "#39393d", "#0091ff"),
        )
        for theme, action, background, panel, enabled, disabled, tint in palettes:
            colors = dict(re.findall(r"--([a-z-]+): (#[0-9a-f]{6});", theme))
            channels = re.search(r"--accent-rgb: ([0-9, ]+);", theme).group(1)
            primary = bytes(map(int, channels.split(","))).hex()
            self.assertEqual("#" + primary, action)
            self.assertEqual(colors["switch-on"], enabled)
            self.assertEqual(colors["switch-off"], disabled)
            self.assertEqual(colors["tint"], tint)
            self.assertEqual(colors["primary-action"], action)
            self.assertEqual(colors["paper"], background)
            self.assertEqual(colors["hero"], panel)
            self.assertGreaterEqual(_contrast(colors["on-accent"], action), 4.5)
            for role in ("primary-container", "secondary-container"):
                self.assertGreaterEqual(_contrast(colors["on-" + role], colors[role]), 4.5)
            for role in ("paper", "paper-deep", "paper-strong", "paper-sunk", "hero"):
                for label in ("ink-faint", "success", "danger"):
                    self.assertGreaterEqual(_contrast(colors[label], colors[role]), 4.5, (label, role))
                self.assertGreaterEqual(_contrast(primary, colors[role]), 4.5, role)

    def test_ios_assets_on_app_and_managed_pages(self):
        html = _read("index.html")
        self.assertTrue((ROOT / "js/ios.js").is_file())
        self.assertIn("js/ui.js?v=20261226-ios2", html)
        self.assertIn("css/create.css?v=20261226-ios3", html)
        self.assertIn("css/ios.css?v=20261226-layout", html)
        for path in ("js/ios.js", "js/market.js", "js/pages.js"):
            self.assertIn(path + "?v=20261226-mochi", html)
        for path in ("css/theme.css", "js/theme.js"):
            for source in (html, _read("server/runtime.html"), _read("server/cloud_runtime.py")):
                self.assertIn(path + "?v=20261226-mochi", source)
        self.assertLess(html.index("css/cloud.css"), html.index("css/ios.css"))
        self.assertLess(html.index("js/ios.js"), html.index("js/app.v5.js"))
        self.assertEqual(html.count('role="switch"'), html.count('class="switch-ui"'))

    def test_catalog_layout_and_search_controls(self):
        html = _read("index.html")
        self.assertEqual(html.count('class="search-clear"'), 2)
        self.assertEqual(html.count('aria-controls="market-list"'), 2)
        self.assertIn("webtoapp-market-view", _read("js/market.js"))
        for path in ("js/i18n.js", "js/i18n.en.js"):
            for source in (html, _read("server/runtime.html")):
                self.assertIn(path + "?v=20261227-build-recovery", source)
        self.assertIn("var LANG_VERSION = '20261227-build-recovery'", _read("js/i18n.js"))
        for lang in LANGS:
            src = _read(f"js/i18n.{lang}.js")
            for key in ("market.layout", "market.grid", "market.list", "search.clear"):
                self.assertIn(f"'{key}':", src, lang)
                self.assertIn(f'data-i18n-aria-label="{key}"', html)

    def test_color_sheet_keeps_the_native_color_field(self):
        html = _read("index.html")
        self.assertIn('id="app-color" type="color"', html)
        self.assertIn('<dialog id="color-sheet" aria-labelledby="color-title">', html)
        self.assertIn('id="color-draft" type="color"', html)
        self.assertIn('pattern="#?[0-9a-fA-F]{6}"', html)
        self.assertIn('id="color-cancel"', html)
        self.assertIn('id="color-apply"', html)

    def test_ios_motion_accessibility(self):
        for path in ("js/ios.js", "css/theme.css", "css/ios.css"):
            self.assertIn("prefers-reduced-motion: reduce" if path != "css/ios.css" else "prefers-reduced-motion: no-preference", _read(path))
        self.assertIn("forced-colors: active", _read("css/ios.css"))
        self.assertIn("lostpointercapture", _read("js/ios.js"))
        self.assertIn("pointercancel", _read("js/ios.js"))
        theme = _read("css/theme.css")
        self.assertIn("@supports ((backdrop-filter: blur(", theme)
        self.assertIn("prefers-reduced-transparency: reduce", theme)
        self.assertIn("backdrop-filter: var(--glass-filter)", theme)
        self.assertNotIn("material-ripple", _read("js/theme.js"))
        self.assertIn(".source-mode:dir(rtl)", _read("css/create.css"))

    def test_text_colors_do_not_use_translucent_ink(self):
        self.assertNotRegex(self.css, r"\n\s+color: rgba\(var\(--ink-rgb\), 0\.[3-5]\d*\);")


class FrontendBuildFlowTests(unittest.TestCase):

    BUILD_KEYS = (
        "build.title",
        "build.failedTitle",
        "build.retry",
        "build.busy",
        "build.buttonBusy",
        "build.platformFailed",
        "build.platformStatus",
        "build.ready",
        "build.pending",
        "build.packing",
        "build.checking",
        "build.stopped",
        "build.step.preparing",
        "build.step.uploading",
        "build.step.assets",
        "build.step.verifying",
        "build.step.submitting",
        "build.failed.preparing",
        "build.failed.uploading",
        "build.failed.verifying",
        "build.failed.submitting",
        "build.resumeUpload",
        "build.verifyAgain",
        "build.checkSubmission",
        "build.verifyTimeout",
        "build.unconfirmed",
        "submission.conflict",
        "build.step.queued",
        "build.step.icon",
        "build.step.shell",
        "build.step.platforms",
        "build.step.publish",
    )

    def setUp(self):
        self.html = _read("index.html")
        self.js = _read("js/app.v5.js")
        self.css = _read("css/style.css") + _read("css/library.css") + _read("css/workspace.css")

    def test_queue_label_requires_an_acknowledged_task(self):
        self.assertLess(self.html.index('js/build-submit.js?v='), self.html.index('js/app.v5.js?v='))
        start = self.js.split('function startBuildProgress()')[1].split('function finishBuildProgress()')[0]
        self.assertIn("updateBuildProgress('preparing'", start)
        self.assertNotIn("updateBuildProgress('queued'", start)
        build = self.js.split('async function runBuildRequest()')[1].split('await trackBuild(')[0]
        self.assertLess(build.index('await submitBuild('), build.index("updateBuildProgress('queued'"))
        submit = self.js.split('async function submitBuild(')[1].split('async function runBuildRequest()')[0]
        self.assertNotIn("updateBuildProgress('queued'", submit)
        for stage in ('uploading', 'verifying', 'submitting'):
            self.assertIn(f"stage('{stage}')", submit)

    def test_progress_panel_lists_every_step_and_platform(self):
        for step in ("queued", "fetching_icon", "writing_shell", "building_platforms", "uploading_cdn"):
            self.assertIn(f'data-step="{step}"', self.html)
        for platform in ("android", "ios", "windows", "macos", "linux"):
            self.assertIn(f'data-platform="{platform}"', self.html)

    def test_live_region_is_separate_from_ticking_timer(self):
        self.assertIn('id="build-progress-live"', self.html)
        self.assertNotRegex(self.html, r'id="build-progress"[^>]*aria-live')

    def test_build_and_result_share_one_platform_list(self):
        output = self.html.split('id="build-output"', 1)[1].split("</section>", 1)[0]
        self.assertIn('id="build-progress"', output)
        self.assertIn('id="result-panel"', output)
        self.assertEqual(output.count('class="platform-tag"'), 5)
        self.assertEqual(output.count('id="platform-count"'), 1)
        start = self.js.split("function startBuildProgress()", 1)[1].split("function finishBuildProgress()", 1)[0]
        self.assertIn("lastPlatformStatus = {}", start)
        self.assertIn("resultPanel.classList.add('hidden')", start)
        self.assertIn("previewFrame.removeAttribute('src')", start)

    def test_inline_error_has_retry(self):
        self.assertIn('id="build-error"', self.html)
        self.assertIn('id="build-retry-btn"', self.html)
        self.assertIn("buildRetryBtn.addEventListener('click', handleGenerateClick)", self.js)

    def test_progress_no_longer_written_into_button_text(self):
        self.assertNotIn("stageLabel(", self.js)
        self.assertNotIn("config.generateBtnEmoji", self.js)

    def test_concurrent_builds_are_blocked(self):
        self.assertIn("if (buildInFlight || analysisPending) throw new Error(t('build.busy'))", self.js)
        regen = self.js[self.js.index("if (target.dataset.regenerate)"):]
        self.assertLess(regen.index("buildInFlight"), regen.index("applyHistoryItemToForm"))

    def test_result_platforms_reflect_platform_errors(self):
        self.assertIn('id="result-platforms"', self.html)
        self.assertIn("renderResultPlatforms(data && data.platform_errors)", self.js)
        for cls in (".platform-tag.is-ready", ".platform-tag.is-error"):
            self.assertIn(cls, self.css)

    def test_progress_styles_exist(self):
        for cls in (".build-progress", ".build-steps", ".build-platforms", ".build-error", ".is-locked"):
            self.assertIn(cls, self.css)

    def test_build_strings_exist_in_every_language(self):
        for lang in LANGS:
            block = _read(f"js/i18n.{lang}.js")
            self.assertIn(f"R('{lang}',", block, lang)
            for key in self.BUILD_KEYS:
                self.assertEqual(block.count(f"'{key}'"), 1, f"{lang}: {key}")


class AppUpdateOutcomeTests(unittest.TestCase):

    OUTCOME_KEYS = (
        "update.outcome.applied",
        "update.outcome.same",
        "update.outcome.kept",
        "update.outcome.url",
    )

    def setUp(self):
        self.html = _read("index.html")
        self.js = _read("js/app.v5.js")
        self.server = _read("server/main.py")

    def test_only_one_file_picker_is_reachable_while_updating(self):
        self.assertIn("const formFile = sourceType === 'html' ? (update ? updateHtml.files[0] : htmlFile) : null;", self.js)
        self.assertIn("resetHtmlFile();", self.js)
        self.assertIn('id="app-update-html-field"', self.html)

    def test_update_reports_the_real_outcome(self):
        self.assertIn("note.id = 'update-outcome-note';", self.js)
        self.assertIn("renderUpdateOutcome()", self.js)
        for outcome in ("'kept'", "'same'", "'applied'", "'url'"):
            self.assertIn(f"outcome = {outcome}", self.js)
        self.assertIn("update.contentHash && nextHash && update.contentHash === nextHash", self.js)
        self.assertIn("contentHash: String(recipe.content_hash || item.content_hash || '')", self.js)

    def test_outcome_strings_exist_in_every_language(self):
        for lang in LANGS:
            block = _read(f"js/i18n.{lang}.js")
            for key in self.OUTCOME_KEYS:
                self.assertEqual(block.count(f"'{key}'"), 1, f"{lang}: {key}")

    def test_hosted_content_revalidates_so_an_update_shows_up(self):
        self.assertIn('_SITE_CACHE_CONTROL = "no-cache"', self.server)
        self.assertNotIn('"Cache-Control": "public, max-age=3600"', self.server)
        self.assertIn("def _site_etag(path: Path) -> str:", self.server)
        self.assertIn("if _matches_etag(request, etag):", self.server)
        self.assertIn("status_code=304", self.server)


class CreationDoneButtonTests(unittest.TestCase):

    def setUp(self):
        self.html = _read("index.html")
        self.js = _read("js/app.v5.js")

    def test_button_becomes_finish_once_a_build_is_done(self):
        self.assertIn('<span data-i18n="hero.startBtn">', self.html)
        self.assertIn("const key = done ? 'hero.doneBtn' : 'hero.startBtn';", self.js)
        self.assertIn("distillBtnLabel.dataset.i18n = key;", self.js)
        build = self.js[self.js.index("async function runBuildRequest()"):]
        self.assertIn("resultPanel.classList.remove('hidden');\n    setCreationDone(true);", build)

    def test_finish_resets_the_page_in_place(self):
        reset = self.js[
            self.js.index("function resetCreationWorkspace()"):
            self.js.index("distillBtn.addEventListener('click'")
        ]
        self.assertNotIn("location.reload", reset)
        for cleared in (
            "urlInput.value = '';",
            "currentUrl = '';",
            "editingApp = null;",
            "resetHtmlFile();",
            "syncInputValue(appNameInput, '');",
            "syncInputValue(aboutTextInput, '');",
            "aboutImageDataUrls = null;",
            "detectedIconDataUrl = '';",
            "applyFeatureOptionsToForm({});",
            "selectedTags.clear();",
            "resultApp = null;",
            "lastUpdateOutcome = null;",
            "resultPanel.classList.add('hidden');",
            "workspace.classList.add('hidden');",
            "setCreationDone(false);",
        ):
            self.assertIn(cleared, reset)

    def test_editing_the_url_or_switching_mode_reverts_the_label(self):
        self.assertIn(
            "urlInput.addEventListener('input', () => {\n    clearUrlInvalid();\n    setCreationDone(false);\n  });",
            self.js,
        )
        self.assertIn("function setInputMode(mode) {\n    clearAppUpdate();\n    setCreationDone(false);", self.js)
        self.assertIn("if (creationDone) {\n      resetCreationWorkspace();\n      return;\n    }", self.js)

    def test_done_strings_exist_in_every_language(self):
        for lang in LANGS:
            block = _read(f"js/i18n.{lang}.js")
            self.assertEqual(block.count("'hero.doneBtn'"), 1, f"{lang}: hero.doneBtn")


class HtmlModeCreateButtonTests(unittest.TestCase):

    ERROR_KEYS = (
        "htmlUpload.err.noIndex",
        "htmlUpload.err.type",
        "htmlUpload.err.empty",
        "htmlUpload.err.notZip",
        "htmlUpload.err.emptyArchive",
        "htmlUpload.err.tooLarge",
        "htmlUpload.hint",
    )

    def setUp(self):
        self.html = _read("index.html")
        self.js = _read("js/app.v5.js")
        self.css = _read("css/style.css")

    def test_revealed_workspace_scrolls_unless_it_is_fully_visible(self):
        self.assertIn("const WORKSPACE_REVEAL_VISIBILITY = 0.9;", self.js)
        self.assertNotIn("scheduleGentleScroll(workspace, { block: 'start', threshold: 0.55", self.js)
        self.assertIn("function scheduleWorkspaceReveal(delay = 120) {", self.js)
        reveals = self.js.count("scheduleWorkspaceReveal(120);") + self.js.count("scheduleWorkspaceReveal(80);")
        self.assertEqual(reveals, 3, "every workspace reveal must use the shared helper")

    def test_short_windows_still_show_the_generate_button(self):
        reveal = self.js[self.js.index("function scheduleWorkspaceReveal"):]
        reveal = reveal[:reveal.index("function sanitizeAndroidVersionName")]
        self.assertIn("const buttonNeedsScroll = button.height > 0 && button.bottom > viewportH - 8;", reveal)
        self.assertIn("const target = Math.max(panelTop, buttonTarget);", reveal)
        self.assertIn("if (!panelNeedsScroll && !buttonNeedsScroll) return;", reveal)

    def test_failed_upload_keeps_the_file_and_explains_itself(self):
        self.assertIn('id="html-file-error"', self.html)
        self.assertIn('id="html-file-error-reason"', self.html)
        self.assertIn(".html-file-error", self.css)
        failed = self.js[self.js.index("if (uploadFailure) {"):self.js.index("function showHtmlAnalysisResults")]
        self.assertIn("setHtmlFileError(uploadFailure.message, { hint: uploadFailure.hint });", failed)
        self.assertNotIn("resetHtmlFile()", failed)
        self.assertNotIn("notify(", failed)

    def test_upload_error_is_cleared_on_the_next_pick(self):
        self.assertIn("function resetHtmlFile() {", self.js)
        reset = self.js[self.js.index("function resetHtmlFile() {"):self.js.index("async function attachHistoryItem")]
        self.assertIn("setHtmlFileError('');", reset)
        self.assertIn("function selectHtmlFile(file) {\n    if (buildInFlight) return;\n    clearAppUpdate();\n    setCreationDone(false);\n    setHtmlFileError('');", self.js)

    def test_server_upload_errors_are_translated(self):
        self.assertIn("function htmlUploadFailure(detail, status) {", self.js)
        for message in (
            "Archive must contain index.html at its root",
            "Only .html, .htm and .zip uploads are supported",
            "Uploaded file is empty",
            "Uploaded file is too large",
            "File is not a valid zip archive",
            "Archive is empty",
        ):
            self.assertIn(f"'{message}'", self.js)

    def test_upload_error_strings_exist_in_every_language(self):
        for lang in LANGS:
            block = _read(f"js/i18n.{lang}.js")
            for key in self.ERROR_KEYS:
                self.assertEqual(block.count(f"'{key}'"), 1, f"{lang}: {key}")


class HtmlUploadSizeErrorTests(unittest.TestCase):

    def setUp(self):
        self.html = _read("index.html")
        self.js = _read("js/app.v5.js")
        self.server = _read("server/main.py")

    def test_server_reports_the_limit_with_the_413(self):
        self.assertIn('"code": "htmlUpload.tooLarge", "message": "Uploaded file is too large", "limit": cap', self.server)

    def test_bare_413_and_gateway_failures_get_their_own_messages(self):
        failure = self.js[self.js.index("function htmlUploadFailure(detail, status) {"):]
        failure = failure[:failure.index("function setHtmlFileError")]
        self.assertIn("if (status === 413) return { message: t('htmlUpload.err.tooLarge'), hint: false };", failure)
        self.assertIn("return { message: t('err.network'), hint: false };", failure)
        self.assertIn("t('htmlUpload.tooLarge', { limit: formatBytes(limit) })", failure)

    def test_size_errors_hide_the_shape_hint(self):
        self.assertIn("document.getElementById('html-file-error-reason')", self.js)
        self.assertIn("hint.classList.toggle('hidden', !message || options.hint === false);", self.js)
        self.assertIn("setHtmlFileError(uploadFailure.message, { hint: uploadFailure.hint });", self.js)

    def test_size_strings_exist_in_every_language(self):
        for lang in LANGS:
            block = _read(f"js/i18n.{lang}.js")
            self.assertEqual(block.count("'htmlUpload.tooLarge'"), 1, lang)
            self.assertEqual(block.count("'htmlUpload.err.tooLarge'"), 1, lang)
            self.assertIn("{limit}", block, lang)


class LargeHtmlAppQuotaTests(unittest.TestCase):

    def setUp(self):
        self.js = _read("js/app.v5.js")
        self.server = _read("server/main.py")

    def test_server_sends_the_quota_numbers(self):
        self.assertIn('"code": "htmlUpload.largeQuota"', self.server)
        self.assertIn('"limit": limit', self.server)
        self.assertIn('"threshold": threshold', self.server)
        self.assertIn("def _enforce_large_html_quota(identity: str, size_bytes: int, exclude: str = \"\") -> None:", self.server)
        staging = self.server[self.server.index("staged = await asyncio.to_thread("):]
        self.assertIn("html_site.stage_html_app, data, filename, name, APPS_DIR, _quota_check", staging)

    def test_api_errors_render_the_quota_params(self):
        self.assertIn("params.limit = detail.limit;", self.js)
        self.assertIn("params.size = formatBytes(Number(detail.threshold) || 0);", self.js)

    def test_quota_error_hides_the_shape_hint(self):
        failure = self.js[self.js.index("function htmlUploadFailure(detail, status) {"):]
        failure = failure[:failure.index("function setHtmlFileError")]
        self.assertIn("detail.code === 'htmlUpload.largeQuota'", failure)
        self.assertIn("hint: false", failure)

    def test_quota_strings_exist_in_every_language(self):
        for lang in LANGS:
            block = _read(f"js/i18n.{lang}.js")
            self.assertEqual(block.count("'htmlUpload.largeQuota'"), 1, lang)
            self.assertIn("{limit}", block, lang)
            self.assertIn("{size}", block, lang)


class ChunkedHtmlUploadTests(unittest.TestCase):

    def setUp(self):
        self.js = _read("js/app.v5.js")

    def test_small_files_are_staged_and_large_files_use_parallel_chunks(self):
        self.assertIn("const HTML_CHUNK_BYTES = 128 * 1024;", self.js)
        self.assertIn("const HTML_CHUNK_THRESHOLD = 32 * 1024;", self.js)
        self.assertIn("if (file.size <= HTML_CHUNK_THRESHOLD) return 0;", self.js)
        self.assertIn("gzip && start.gzip_chunks === true", self.js)
        self.assertIn("session.pendingSizes.add(rawBytes)", self.js)
        self.assertIn("ack.received !== received + rawBytes", self.js)
        self.assertIn("await htmlRequest(`/api/upload/html/${uploadId}/${index}`", self.js)

    def test_analysis_and_build_share_one_upload(self):
        self.assertIn("const uploadId = await prepareHtmlUpload(file);", self.js)
        self.assertIn(
            "if (file) uploadId = await prepareHtmlUpload(file);", self.js
        )
        self.assertIn("if (inputs.uploadId) body.append('upload_id', inputs.uploadId);", self.js)
        self.assertIn("form.append('upload_id', uploadId);", self.js)

    def test_sessions_are_dropped_when_the_file_changes(self):
        reset = self.js[self.js.index("function resetHtmlFile() {"):self.js.index("async function attachHistoryItem")]
        self.assertIn("discardHtmlUpload();", reset)
        pick = self.js[self.js.index("function selectHtmlFile(file) {"):self.js.index("async function startHtmlAnalyze")]
        self.assertIn("discardHtmlUpload();", pick)
        self.assertIn("uploads[kind] = null;", self.js.split("function discardHtmlUpload() {")[1].split("function htmlRequest")[0])

    def test_interrupted_upload_retries_the_last_unconfirmed_chunk(self):
        self.assertIn("xhr.upload.onprogress", self.js)
        self.assertIn("xhr.timeout = timeout", self.js)
        self.assertIn("attempt >= 2", self.js)
        self.assertIn("status.next_index === index + 1", self.js)
        self.assertIn("session.chunkBytes = shrink()", self.js)
        self.assertNotIn("setTimeout(() => xhr.abort(), 20000)", self.js)
        self.assertIn("session.received = ack.received", self.js)
        self.assertIn("htmlUploadRetry.addEventListener('click'", self.js)

    def test_parallel_retries_only_resend_missing_parts(self):
        parallel = self.js.split("async function uploadParallelParts")[1].split("async function prepareHtmlUpload")[0]
        self.assertIn("indices.filter(i => !confirmed.has(i))", parallel)
        self.assertIn("if (confirmed.size < total) await sync(", parallel)
        self.assertIn("alternate && attempt === 1", parallel)
        self.assertNotIn("Promise.any", parallel)
        self.assertIn("ack.received === file.size && ack.next_index === total", parallel)
        self.assertIn("if (!error.transient || timeout === 15000) throw error", parallel)
        self.assertNotIn("confirmed.clear()", parallel)

    def test_expired_sessions_are_forgotten(self):
        self.assertIn(
            "uploads[detail.asset ? 'assets' : 'html'] = null;", self.js
        )

    def test_upload_strings_exist_in_every_language(self):
        for lang in LANGS:
            block = _read(f"js/i18n.{lang}.js")
            self.assertEqual(block.count("'mode.htmlUploading'"), 1, lang)
            self.assertIn("{percent}", block, lang)
            self.assertEqual(block.count("'upload.expired'"), 1, lang)
            for key in ("upload.retrying", "upload.saved", "upload.busy"):
                self.assertEqual(block.count(f"'{key}'"), 1, lang)


class HtmlIconEmptyStateTests(unittest.TestCase):

    KEYS = ("icon.notUploaded", "config.iconNone", "config.iconMissing")

    def setUp(self):
        self.html = _read("index.html")
        self.js = _read("js/app.v5.js")

    def _function(self, name):
        start = self.js.index(name)
        end = self.js.index("function ", start + len(name))
        return self.js[start:end]

    def test_icon_picker_says_icon_not_file(self):
        self.assertIn('id="custom-icon-file-name" class="file-picker-name" data-i18n="icon.notUploaded"', self.html)
        self.assertIn("customIconFileName.textContent = t('icon.notUploaded');", self.js)

    def test_html_bundle_without_icon_explains_itself(self):
        self.assertIn('id="icon-missing-note"', self.html)
        self.assertIn('data-i18n="config.iconMissing"', self.html)
        html_flow = self._function("function showHtmlAnalysisResults")
        self.assertIn("fillIconPreview('', '', t('config.iconNone'));", html_flow)
        self.assertIn("setIconMissingNote(true);", html_flow)
        self.assertNotIn("config.iconAutoFetch", html_flow)

    def test_note_clears_outside_the_html_empty_state(self):
        self.assertIn("setIconMissingNote(false);", self._function("function showAnalysisResults"))
        reset = self.js[self.js.index("function resetCreationWorkspace"):]
        reset = reset[:reset.index("distillBtn.addEventListener('click'")]
        self.assertIn("setIconMissingNote(false);", reset)
        picker = self.js[self.js.index("customIconInput.addEventListener('change'"):]
        picker = picker[:picker.index("customIconClearBtn.addEventListener")]
        self.assertIn("setIconMissingNote(false);", picker)

    def test_icon_empty_state_strings_exist_in_every_language(self):
        for lang in LANGS:
            block = _read(f"js/i18n.{lang}.js")
            for key in self.KEYS:
                self.assertEqual(block.count(f"'{key}'"), 1, f"{lang}: {key}")


class HtmlAutoAnalyzeTests(unittest.TestCase):

    def setUp(self):
        self.html = _read("index.html")
        self.js = _read("js/app.v5.js")

    def test_picking_a_file_starts_the_analysis(self):
        pick = self.js[self.js.index("async function selectHtmlFile(file) {"):]
        pick = pick[:pick.index("async function startHtmlAnalyze")]
        self.assertIn("await startHtmlAnalyze(file);", pick)
        self.assertNotIn('id="html-start-btn"', self.html)

    def test_switching_back_to_html_reanalyses_a_picked_file(self):
        self.assertIn("if (switched && htmlFile) startHtmlAnalyze(htmlFile);", self.js)


class NavAndMarketLayoutTests(unittest.TestCase):

    def setUp(self):
        self.html = _read("index.html")
        self.style = _read("css/style.css")
        self.workspace = _read("css/workspace.css")
        self.market_js = _read("js/market.js")

    def test_market_tags_do_not_clear_history_filters(self):
        self.assertIn("querySelectorAll('[data-market-tag]')", self.market_js)
        self.assertNotIn("querySelectorAll('.market-tab')", self.market_js)
        self.assertNotIn("querySelector('.market-tab.active')", self.market_js)

    def test_nav_is_three_columns_on_the_content_edges(self):
        self.assertIn("grid-template-columns: auto minmax(0, 1fr) auto;", _read("css/ios.css"))
        self.assertNotRegex(self.style, r"#nav\s*\{[^}]*justify-content:\s*space-between")
        self.assertIn("--nav-edge: max(var(--nav-gutter), calc((100% - 1232px) / 2 + var(--nav-gutter)))", self.style)
        self.assertIn("#nav > .logo {\n  justify-self: start;", self.style)
        self.assertIn("#nav > .nav-actions {\n  justify-self: end;", self.style)

    def test_pill_drops_to_its_own_row_before_the_actions_can_reach_it(self):
        self.assertRegex(self.workspace, r"@media \(max-width: 1180px\)\s*\{\s*#nav \{")
        self.assertRegex(self.style, r"@media \(max-width: 1180px\)\s*\{\s*\.workspace-grid \{")
        self.assertNotIn("1.45fr", self.workspace + self.style)
        self.assertNotIn("1100px", self.style + self.workspace)

    def test_market_heading_and_filters_wrap_from_the_start(self):
        ios = _read("css/ios.css")
        self.assertRegex(ios, r"#market-section \.section-head\s*\{[^}]*flex-flow: row wrap")
        self.assertRegex(ios, r"#market-section \.market-tabs[^{}]*\{[^}]*justify-content: flex-start")
        self.assertRegex(ios, r"#market-section \.market-tabs\s*\{[^}]*flex-wrap: wrap")
        self.assertRegex(_read("css/library.css"), r"\.market-tabs\s*\{[^}]*overflow-x: auto")

    def test_market_and_profile_cards_align_optional_rows(self):
        css = _read("css/ios.css")
        cards = css.split("@supports (grid-template-rows: subgrid)", 1)[1].split("\n}", 1)[0]
        self.assertIn("#market-list[data-layout=grid]", cards)
        self.assertIn("#profile-apps", cards)
        self.assertIn("container-type: normal", cards)
        self.assertIn("grid-template-rows: subgrid", cards)
        for row, name in enumerate(("tags", "foot", "open"), 3):
            self.assertRegex(cards, rf"\.market-card-{name}\s*\{{[^}}]*grid-row: {row}")

    def test_clear_filters_is_a_real_control_in_the_tool_row(self):
        tools = self.html[self.html.index('class="section-tools"'):]
        tools = tools[:tools.index("</div>")]
        self.assertIn('id="market-reset"', tools)
        self.assertIn('type="button"', tools)
        empty = self.html[self.html.index('id="market-empty"'):]
        empty = empty[:empty.index("</div>")]
        self.assertNotIn("market-reset", empty)
        for marker in (
            "marketResetBtn.addEventListener('click'",
            "marketSearchInput.value = '';",
            "selectMarketTab(marketTabs[0]);",
            "function syncMarketReset()",
        ):
            self.assertIn(marker, self.market_js)


class OpenButtonLabelCentringTests(unittest.TestCase):

    def setUp(self):
        self.html = _read("index.html")
        self.library = _read("css/library.css")
        self.workspace = _read("css/workspace.css")

    def test_workspace_override_keeps_the_label_on_the_midline(self):
        self.assertLess(
            self.html.index("css/library.css"),
            self.html.index("css/workspace.css"),
        )
        rule = self.workspace[self.workspace.index(".market-card-open {"):]
        rule = rule[:rule.index("}")]
        self.assertIn("display: flex", rule)
        self.assertIn("align-items: center", rule)
        self.assertIn("justify-content: center", rule)
        self.assertNotIn("display: block", rule)

    def test_library_base_rule_still_centres_the_label(self):
        rule = self.library[self.library.index(".market-card-open {"):]
        rule = rule[:rule.index("}")]
        self.assertIn("display: inline-flex", rule)
        self.assertIn("align-items: center", rule)
        self.assertIn("min-height: 36px", rule)


class ToolSelectChevronTests(unittest.TestCase):

    def setUp(self):
        self.library = _read("css/library.css")
        self.theme = _read("css/theme.css")

    def test_tool_select_draws_its_own_chevron(self):
        rule = self.library[self.library.index(".tool-select {"):]
        rule = rule[:rule.index("}")]
        self.assertIn("appearance: none", rule)
        self.assertIn("background-image: var(--select-chevron)", rule)
        self.assertIn("background-repeat: no-repeat", rule)
        self.assertIn("background-position: right var(--space-3) center", rule)

    def test_chevron_is_defined_for_both_themes(self):
        self.assertIn("--select-chevron:", self.theme)
        light = self.theme[:self.theme.index(':root[data-theme="dark"]')]
        dark = self.theme[self.theme.index(':root[data-theme="dark"]'):]
        self.assertIn("--select-chevron:", light)
        self.assertIn("--select-chevron:", dark)

    def test_rtl_moves_the_chevron_to_the_leading_edge(self):
        rule = self.library[self.library.index('[dir="rtl"] .tool-select {'):]
        rule = rule[:rule.index("}")]
        self.assertIn("background-position: left var(--space-3) center", rule)


class DownloadPageCentringTests(unittest.TestCase):

    def setUp(self):
        self.css = _read("css/download.css")
        self.js = _read("js/community.js")

    def test_desktop_does_not_push_the_hero_off_centre(self):
        for override in ("text-align: start", "justify-content: flex-start", "margin-inline: 0"):
            self.assertNotRegex(
                self.css, rf"\.app-hero[^{{]*\{{[^}}]*{re.escape(override)}",
                f".app-hero must stay centred, found '{override}'")

    def test_columns_mirror_each_other_around_the_midline(self):
        self.assertIn("grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);", self.css)

    def test_extra_devices_expand_outside_the_two_column_header(self):
        from server.engine.distiller import Distiller

        with tempfile.TemporaryDirectory() as tmp:
            page = Distiller().render_download_page(Path(tmp), {
                "id": "abcd1234", "name": "Sample", "url": "https://example.org",
            })
        main = page.split('<main class="download-page">', 1)[1].split("</main>", 1)[0]
        panel = main.split('<section class="hero-panel">', 1)[1].split("</section>", 1)[0]
        self.assertIn('id="recommended-device"', panel)
        self.assertIn('id="device-list"', panel)
        self.assertNotIn('id="other-devices"', panel)
        self.assertEqual(main.count('id="other-devices"'), 1)
        self.assertLess(main.index('class="app-actions"'), main.index('id="other-devices"'))
        self.assertIn('other.appendChild(document.getElementById("device-list"))', page)
        self.assertIn(f'css/download.css?v={Distiller.DOWNLOAD_PAGE_VERSION}', page)

    def test_ios_guide_title_keeps_one_line(self):
        rule = self.css[self.css.index(".plat .ios-fold > summary {"):]
        rule = rule[:rule.index("}")]
        self.assertIn("flex-wrap: wrap", rule)
        self.assertIn(".plat .ios-fold > summary > span:first-child", self.css)

    def test_creator_number_is_printed_once(self):
        self.assertNotIn("t('anonymous')", self.js)
        self.assertNotIn("'#' + profile.user_num", self.js)
        self.assertIn("var named = !!c.name;", self.js)
        self.assertIn("var named = !!cm.name;", self.js)


class HomeHistoryMarketRedesignTests(unittest.TestCase):

    REDESIGN_KEYS = (
        "hero.pointFree",
        "hero.pointPlatforms",
        "hero.pointSize",
        "history.searchPlaceholder",
        "history.sortVisits",
        "history.delete",
        "history.confirmDelete",
        "history.makePublic",
        "history.noMatches",
        "market.noMatches",
        "market.loadMore",
        "config.languageLabel",
        "config.languagePrimary",
        "config.languageMultilingual",
        "config.languageAdditional",
        "config.languageNote",
        "err.languageRequired",
        "language.other",
        "language.und",
        "language.mul",
        "market.languageFilter",
        "market.allLanguages",
    )

    def setUp(self):
        self.html = _read("index.html")
        self.js = "\n".join(_read(path) for path in ("js/app.v5.js", "js/market.js", "js/profile.js"))
        self.css = _read("css/style.css") + _read("css/library.css") + _read("css/workspace.css")
        self.strings = _strings_src()
        self.server = _read("server/main.py") + _read("server/market.py")

    def test_create_page_shows_supported_outputs(self):
        self.assertIn('class="hero-card"', self.html)
        self.assertIn('<div class="platform-overview">', self.html)
        self.assertIn('data-i18n="platforms.title"', self.html)
        self.assertNotIn('hero-preview', self.html)
        self.assertNotIn('/api/live-preview', self.html + self.js)
        self.assertIn(".hero-card", _read("css/create.css"))

    def test_hero_is_the_badge_card_design(self):
        for marker in ('class="badge"', 'class="hero-card"', 'class="hero-kicker"', 'class="hero-stats"'):
            self.assertIn(marker, self.html)
        self.assertNotIn('class="creator-art"', self.html)
        self.assertNotIn('class="hero-grid"', self.html)
        self.assertNotIn('class="create-layout"', self.html)

    def test_history_has_search_sort_and_overflow_menu(self):
        for marker in (
            'id="history-search"',
            'id="history-sort"',
            'id="history-more-btn"',
            'id="history-more-panel"',
        ):
            self.assertIn(marker, self.html)
        self.assertIn("function visibleHistoryItems()", self.js)
        self.assertIn("data-row-menu", self.js)
        self.assertIn("historyQuery", self.js)

    def test_single_history_delete_uses_existing_endpoint(self):
        self.assertIn("data-delete=", self.js)
        self.assertIn("method: 'DELETE'", self.js)
        self.assertIn("/api/history/${encodeURIComponent(appId)}", self.js)
        self.assertIn('@app.delete("/api/history/{app_id}")', self.server)
        self.assertIn("history.confirmDelete", self.strings)
        self.assertIn("history.confirmPurge", self.strings)
        self.assertIn("history.removeLocal", self.strings)
        self.assertIn("headers['X-Edit-Token'] = token", self.js)
        self.assertIn("?purge=true", self.js)
        self.assertIn("JSON.stringify({ app_ids: ids, edit_tokens })", self.js)

    def test_history_select_all_respects_active_filter(self):
        self.assertIn("const visible = visibleHistoryItems();", self.js)
        self.assertIn("visible.every((entry) => historySelected.has(entry.app_id || ''))", self.js)

    def test_history_is_a_centred_column_of_cards(self):
        for marker in ('id="history-stats"', 'data-history-vis="public"', 'data-history-vis="private"'):
            self.assertIn(marker, self.html)
        for marker in ("renderHistoryStats", "historyVisibility", "app-row-desc", "app-row-tags"):
            self.assertIn(marker, self.js + self.css)
        self.assertRegex(self.css, r"#history-section\s*\{[^}]*margin-inline:\s*auto")
        self.assertIn("item.description", self.js)
        self.assertIn("market-card-rating", self.js)
        self.assertIn("_decorate_ratings(items)", self.server)
        for lang in LANGS:
            block = _read(f"js/i18n.{lang}.js")
            self.assertIn("'history.statPublic'", block, lang)
            self.assertIn("'history.filterLabel'", block, lang)

    def test_market_has_load_more_pagination(self):
        self.assertIn('id="market-load-more"', self.html)
        self.assertIn("marketHasMore", self.js)
        self.assertIn("params.set('offset'", self.js)
        self.assertIn("data.has_more", self.js)

    def test_market_api_reports_pagination(self):
        self.assertIn("MARKET_PAGE_MAX = 60", self.server)
        for marker in (
            '"offset": page_offset',
            '"limit": page_limit',
            '"has_more": page_offset + len(page) < total',
        ):
            self.assertIn(marker, self.server)

    def test_redesign_strings_exist_in_every_language(self):
        blocks = {lang: "" for lang in LANGS}
        for match in re.finditer(r"R\('(\w+)',\s*\{(.*?)\}\);", self.strings, re.S):
            if match.group(1) in blocks:
                blocks[match.group(1)] += match.group(2)
        for lang in LANGS:
            for key in self.REDESIGN_KEYS:
                self.assertIn(f"'{key}'", blocks[lang], f"{key} missing for {lang}")

    def test_market_cards_restore_publish_time_and_visits(self):
        for marker in (
            "market-card-host-name",
            "market-card-time",
            "market-card-stats",
            "market-card-stat",
            "relTime(createdIso)",
            "absoluteTime(createdIso)",
            "market.visits",
        ):
            self.assertIn(marker, self.js)
        for cls in (".market-card-time", ".market-card-stat", ".market-card-stats"):
            self.assertIn(cls, self.css)

    def test_market_filter_and_build_languages_are_wired(self):
        self.assertIn('id="market-language"', self.html)
        self.assertIn("options['language'] = primaryLanguage;", self.js)
        self.assertIn("options['languages'] = currentLanguages();", self.js)
        self.assertIn("marketLanguageSelect", self.js)
        self.assertIn("params.set('language'", self.js)

    def test_create_form_owns_visibility_and_tags(self):
        create_start = self.html.index('id="config-panel"')
        generate = self.html.index('id="generate-btn"', create_start)
        self.assertLess(self.html.index('id="app-name"', create_start), generate)
        self.assertLess(self.html.index('id="visibility-public-btn"'), generate)
        self.assertLess(self.html.index('id="tags-picker"'), generate)
        self.assertNotIn('id="publish-dialog"', self.html)
        self.assertIn("options['visibility'] = currentVisibility;", self.js)
        self.assertIn("if (selectedTags.size > 0) options['tags'] = Array.from(selectedTags);", self.js)
        self.assertIn("data-visibility-toggle", self.js)
        self.assertIn('id="result-download"', self.html)
        self.assertIn('id="pending-builds"', self.html)

    def test_config_controls_are_wired(self):
        self.assertIn('id="page-content" data-motion-fold', self.html)
        self.assertIn('aria-describedby="visibility-hint"', self.html)
        self.assertIn("tagAdd.addEventListener('click', commitCustomTag)", self.js)
        self.assertIn("event.isComposing", self.js)
        self.assertIn("pageContent.open = !!(appDescInput.value || aboutTextInput.value || storedImgs.length)", self.js)
        for lang in ("en", "zh", "ja", "ko", "ar", "ru", "es", "pt", "fr", "de"):
            strings = _read(f"js/i18n.{lang}.js")
            for key in ("config.pageContent", "config.publicHint", "config.privateHint", "config.addTag"):
                self.assertIn(f"'{key}'", strings)

    def test_analysis_panel_is_always_open(self):
        self.assertIn('<div class="panel" id="analysis-panel">', self.html)
        self.assertNotIn('<details class="panel" id="analysis-panel"', self.html)
        self.assertIn('id="analysis-status"', self.html)

    def test_desktop_workspace_shares_configuration_footer(self):
        desktop = _read("css/ios.css").split("@media (min-width: 1181px) {")[1:]
        layout = "\n".join(block.split("\n}", 1)[0] for block in desktop)
        self.assertIn("#workspace .workspace-grid { grid-template-columns: minmax(0, 1fr); }", layout)
        self.assertRegex(layout, r"#config-panel > \.panel-body\s*\{[^}]*repeat\(2, minmax\(0, 1fr\)\)")
        self.assertIn(".config-actions, .create-note) { grid-column: 1 / -1; }", layout)
        self.assertIn("analysisStatus.dataset.i18n = key", self.js)

    def test_new_components_have_styles(self):
        for cls in (
            ".app-row",
            ".row-menu",
            ".market-card-head",
            ".section-panel",
        ):
            self.assertIn(cls, self.css)


class StreamingFirstLoadTests(unittest.TestCase):

    def setUp(self):
        self.html = _read("index.html")
        self.js = "\n".join(_read(path) for path in ("js/app.v5.js", "js/market.js", "js/profile.js"))
        self.css = _read("css/style.css") + _read("css/library.css") + _read("css/workspace.css")

    def test_api_requests_start_in_head_before_app_js(self):
        self.assertIn("window.__wtaPrefetch", self.html)
        for endpoint in ("/api/stats", "/api/history", "/api/me", "/api/market"):
            self.assertIn(endpoint, self.html)
        self.assertLess(self.html.index("window.__wtaPrefetch"), self.html.index("css/style.css"))
        self.assertLess(self.html.index("window.__wtaPrefetch"), self.html.index("js/app.v5.js"))

    def test_app_consumes_prefetched_promises(self):
        self.assertIn("function takePrefetch(name)", self.js)
        for name in ("stats", "history", "me", "market"):
            self.assertIn(f"takePrefetch('{name}')", self.js)

    def test_skeletons_render_before_the_api_answers(self):
        self.assertIn('id="history-list" class="app-rows" aria-busy="true"', self.html)
        self.assertIn('id="market-list" class="market-grid" aria-busy="true"', self.html)
        self.assertIn('class="skeleton-row"', self.html)
        self.assertIn('class="skeleton-card"', self.html)
        self.assertIn('id="history-empty" class="empty-state hidden"', self.html)
        self.assertIn("@keyframes skeleton-shimmer", self.css)

    def test_market_auto_loads_the_next_page_near_the_bottom(self):
        self.assertIn("IntersectionObserver", self.js)
        self.assertIn("marketMoreObserver", self.js)
        self.assertIn("rootMargin: '320px'", self.js)
        self.assertIn("loadMarket({ append: true })", self.js)

    def test_last_render_is_painted_from_a_short_lived_cache(self):
        for marker in (
            "RENDER_CACHE_PREFIX",
            "RENDER_CACHE_TTL_MS",
            "readRenderCache('stats')",
            "readRenderCache('history')",
            "readRenderCache('market')",
            "writeRenderCache('stats'",
            "writeRenderCache('history'",
            "writeRenderCache('market'",
            "24 * 60 * 60 * 1000",
        ):
            self.assertIn(marker, self.js)

    def test_prefetch_rejections_are_handled(self):
        self.assertIn("promise.catch(function () {})", self.html)

    def test_streaming_assets_are_cache_busted(self):
        self.assertIn("css/style.css?v=20261213-build1", self.html)
        self.assertIn("js/cloud.js?v=20261226-layout", self.html)
        self.assertIn("js/app.v5.js?v=20261227-build-recovery", self.html)
        self.assertIn("css/motion.css?v=20261201-workspace", self.html)
        self.assertLess(self.html.index("/js/motion.js?v=20261130-motion1"), self.html.index("/js/ui.js?v="))

    def test_home_initializes_shared_appearance_before_styles(self):
        theme = _read("js/theme.js")
        self.assertLess(self.html.index("/js/theme.js?v="), self.html.index("/css/style.css?v="))
        self.assertIn("/css/theme.css?v=", self.html)
        for choice in ("system", "light", "dark"):
            self.assertIn(f'data-theme-choice="{choice}"', self.html)
        self.assertIn("prefers-color-scheme: dark", theme)
        self.assertIn("localStorage.setItem(key, preference)", theme)

    def test_feedback_replies_and_posts_share_image_picker_and_upload(self):
        board = _read("js/board.js")
        self.assertIn('accept="image/png,image/jpeg,image/webp" multiple', self.html)
        for target in ("form", "rf"):
            self.assertIn(f"setupImages({target})", board)
            self.assertIn(f"submitBoard({target}, body", board)
        self.assertIn("fd.append('image_tokens', entry.token)", board)
        self.assertIn("imagesHtml(reply.images)", board)

    def test_feedback_file_drops_share_picker_validation(self):
        board = _read("js/board.js")
        self.assertIn("addFiles(input.files)", board)
        self.assertIn("picker.addFiles(transfer.files)", board)
        self.assertIn("transfer.types.includes('Files')", board)
        self.assertIn("document.addEventListener('drop', handleFileDrag)", board)
        self.assertIn(".is-dragging", _read("css/board.css"))

    def test_feedback_board_is_wired(self):
        self.assertIn('id="board-btn"', self.html)
        self.assertIn('id="board-page"', self.html)
        self.assertIn('id="board-form"', self.html)
        self.assertIn('aria-controls="board-form"', self.html)
        self.assertIn('data-i18n="board.close"', self.html)
        self.assertIn('data-board-filter="suggestion"', self.html)
        self.assertIn('data-board-filter="question"', self.html)
        self.assertIn('data-board-filter="help"', self.html)
        self.assertIn("window.WtaBoard(pageServices)", self.js)
        self.assertIn("/api/board/topics", _read("js/board.js"))
        self.assertIn(".board-form", _read("css/board.css"))
        board_keys = [
            "board.title", "board.tag.suggestion", "board.tag.question", "board.tag.help",
            "board.tagHint.suggestion", "board.tagHint.question", "board.tagHint.help",
            "board.post", "board.like", "board.reply", "board.delete", "board.confirmDeleteTopic",
            "board.waiting", "board.sending", "board.uploadNotice", "board.uploadExpired",
            "board.hourlyLimit", "board.imagesTooLarge", "board.admin", "board.loadMore", "board.dropImages",
        ]
        for lang in LANGS:
            src = _read(f"js/i18n.{lang}.js")
            for key in board_keys:
                self.assertIn(f"'{key}'", src, f"{lang}: {key}")

    def test_pow_solver_loads_before_app(self):
        self.assertIn("js/pow.js?v=", self.html)
        self.assertLess(self.html.index("js/pow.js"), self.html.index("js/app.v5.js"))
        self.assertIn("window.WtaPow", _read("js/pow.js"))
        self.assertIn("WtaPow.solve()", self.js)

    def test_icon_review_gate_is_removed(self):
        self.assertNotIn('id="icon-required-note"', self.html)
        self.assertNotIn("setIconRequiredNote", self.js)
        self.assertNotIn("icon_review_deadline", self.js)
        self.assertNotIn("market.iconReview", _read("js/market.js"))
        self.assertNotIn("icon_review_deadline", _read("js/market.js"))
        self.assertIn("image.hidden = true", _read("js/market.js"))
        for lang in LANGS:
            src = _read(f"js/i18n.{lang}.js")
            for key in ("publish.iconRequired", "config.iconRequiredNote", "market.iconReview", "history.iconReview"):
                self.assertNotIn(f"'{key}'", src, f"{lang}: {key}")

    def test_translations_load_per_language_on_demand(self):
        self.assertFalse((ROOT / "js/i18n.strings.js").exists())
        self.assertIn("js/i18n.en.js?v=", self.html)
        self.assertNotIn("js/i18n.strings.js", self.html)
        for lang in LANGS:
            self.assertTrue((ROOT / f"js/i18n.{lang}.js").is_file(), lang)
        runtime = _read("js/i18n.js")
        self.assertIn("function loadLanguage(lang)", runtime)
        self.assertIn("js/i18n.' + lang + '.js?v=", runtime)


class ServiceWorkerTests(unittest.TestCase):

    def setUp(self):
        self.sw = _read("WebToApp/sw.js")
        self.html = _read("index.html")

    def test_worker_caches_the_shell_and_assets(self):
        for marker in (
            "CACHE_NAME",
            "SHELL_KEY",
            "addEventListener('install'",
            "addEventListener('activate'",
            "addEventListener('fetch'",
            "staleWhileRevalidate",
            "shellAssetUrls",
            "refreshShell",
            "if (cached) return cached",
        ):
            self.assertIn(marker, self.sw)

    def test_worker_never_touches_api_or_generated_apps(self):
        for marker in ("'/api/'", "'/a/'", "'/generated/'", "'/sw.js'"):
            self.assertIn(marker, self.sw)

    def test_shell_navigation_waits_for_the_network_before_the_cache(self):
        body = self.sw[self.sw.index("function navigationResponse"):]
        body = body[:body.index("\nfunction ")]
        self.assertLess(
            body.index("await network"),
            body.index("cache.match(SHELL_KEY)"),
            "a cache-first shell pins returning visitors to the ?v= tokens of an "
            "old deploy until sw.js itself changes",
        )

    def test_page_registers_the_worker_without_http_cache(self):
        self.assertIn("navigator.serviceWorker.register('/WebToApp/sw.js'", self.html)
        self.assertIn("updateViaCache: 'none'", self.html)


class TypeAndSpacingScaleTests(unittest.TestCase):

    TYPE_STEPS_REM = ("0.6875", "0.75", "0.8125", "0.875", "1", "1.25", "1.625", "2.25")

    def setUp(self):
        self.files = sorted((ROOT / "css").glob("*.css"))
        self.stripped = re.sub(
            r"/\*[\s\S]*?\*/", "",
            "\n".join(path.read_text(encoding="utf-8") for path in self.files),
        )

    def test_type_scale_steps_are_whole_pixels(self):
        for step in self.TYPE_STEPS_REM:
            self.assertEqual(float(step) * 16, int(float(step) * 16), step)

    def test_theme_declares_every_scale_step(self):
        theme = _read("css/theme.css")
        for name in ("2xs", "xs", "sm", "md", "lg", "xl", "2xl", "3xl"):
            self.assertRegex(theme, rf"--text-{name}:\s*[^;]+;")
        for name in range(0, 9):
            self.assertRegex(theme, rf"--space-{name}:\s*[^;]+;")

    def test_font_sizes_use_the_scale(self):
        relative_em = re.compile(r"[\d.]+em")
        offenders = [
            match.group(1).strip()
            for match in re.finditer(r"font-size:\s*([^;{}]+);", self.stripped)
            if not match.group(1).strip().startswith(("var(", "clamp(", "calc("))
            and not relative_em.fullmatch(match.group(1).strip())
        ]
        self.assertEqual(offenders, [], "font-size must use --text-*, clamp() or em")

    def test_gap_and_padding_use_the_scale(self):
        pattern = re.compile(r"(?<![-\w])(?:gap|row-gap|column-gap|padding(?:-[\w-]+)?)\s*:\s*([^;{}]+);")
        allowed = re.compile(r"(?:0|var\(--space-\d+\))(?: (?:0|var\(--space-\d+\)))*")
        offenders = [
            match.group(1).strip()
            for match in pattern.finditer(self.stripped)
            if not match.group(1).strip().startswith(("var(", "clamp(", "calc("))
            and not allowed.fullmatch(match.group(1).strip())
        ]
        self.assertEqual(offenders, [], "gap/padding must use --space-*, clamp() or calc()")

    def test_border_colors_use_the_line_tokens(self):
        pattern = re.compile(r"(?<![-\w])(?:border(?:-[\w-]+)?|outline-color)\s*:\s*([^;{}]+);")
        offenders = [
            match.group(1).strip()
            for match in pattern.finditer(self.stripped)
            if "rgba(var(--ink-rgb)" in match.group(1)
        ]
        self.assertEqual(offenders, [], "borders must use --line / --line-strong / --line-emphasis")

    def test_every_custom_property_is_defined_across_all_stylesheets(self):
        used = set(re.findall(r"var\(\s*(--[\w-]+)", self.stripped))
        defined = set(re.findall(r"(--[\w-]+)\s*:", self.stripped))
        self.assertEqual(sorted(used - defined), [])


if __name__ == "__main__":
    unittest.main()
