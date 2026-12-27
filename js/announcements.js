(function () {
  'use strict';

  var LANGS = ['en', 'zh', 'ja', 'ko', 'ar', 'ru', 'es', 'pt', 'fr', 'de'];

  var CHROME = {
    en: { kicker: 'Notices', heading: 'What changed' },
    zh: { kicker: '公告', heading: '站点通知' },
    ja: { kicker: 'お知らせ', heading: '変更のお知らせ' },
    ko: { kicker: '공지', heading: '변경 사항' },
    ar: { kicker: 'إعلانات', heading: 'ما الذي تغيّر' },
    ru: { kicker: 'Объявления', heading: 'Что изменилось' },
    es: { kicker: 'Avisos', heading: 'Qué cambió' },
    pt: { kicker: 'Avisos', heading: 'O que mudou' },
    fr: { kicker: 'Annonces', heading: 'Ce qui a changé' },
    de: { kicker: 'Hinweise', heading: 'Was sich geändert hat' }
  };

  var NOTICES = [
    {
      "id": "2026-12-27-build-recovery-and-fullscreen",
      "publishedAt": "2026-12-27T09:38:39Z",
      "title": {
        "en": "Resume interrupted uploads and use the full screen on Android",
        "zh": "上传中断可续传，修复 Android 横屏灰边",
        "ja": "中断した送信の再開と Android の全画面表示の改善",
        "ko": "전송 중단 시 이어서 진행하고 Android 가로 화면을 빈틈없이 사용하세요",
        "ar": "استئناف الإرسال بعد انقطاعه وتحسين ملء الشاشة على Android",
        "ru": "Возобновление отправки и полноэкранный режим на Android",
        "es": "Recupera los envíos interrumpidos y aprovecha toda la pantalla en Android",
        "pt": "Retome envios interrompidos e aproveite a tela inteira no Android",
        "fr": "Reprise des envois interrompus et plein écran sur Android",
        "de": "Unterbrochene Übertragungen fortsetzen und den Vollbildmodus auf Android nutzen"
      },
      "paragraphs": {
        "en": [
          "Whether you start with a URL or a file, you can now see when files are being prepared or uploaded, verification is running, and the request is being sent. “Queued” appears only after the server accepts the job.",
          "Choose “Resume upload” if an HTML file, ZIP archive, custom icon or app description image stops uploading. Expired uploads restart with the files you selected. If verification times out, choose “Verify again” without redoing your settings.",
          "No confirmation? Choose “Check status”. If you reload the same tab within 6 hours, WebToApp also checks for the original job. Automatic retries won’t create a second job or use another build credit.",
          "On Android, “Immersive fullscreen” now lets the page fill the area around the camera cutout, removing the gray strip in landscape. Bottom input fields still move above the keyboard. Normal mode keeps its margins.",
          "For an existing app, open “My apps” → “…” → “Update this app”, rebuild and install the new APK. The website improvements are already live."
        ],
        "zh": [
          "用网址或文件生成应用时，可以看到文件准备、上传、安全验证和提交各个阶段的进度。服务器确认接收任务后，才会显示「排队中」。",
          "上传 HTML、ZIP、自定义图标或应用介绍图片时断网，可点「继续上传」。上传过期后会重新上传已选文件。验证超时可点「重新验证」，当前页面的配置会保留。",
          "提交后没收到确认，先点「查询提交状态」。6 小时内在原标签页刷新，系统也会尝试找回已接收的任务。自动重试不会重复排队或多扣生成额度。",
          "Android 应用开启「沉浸全屏」后，横屏时网页可铺满摄像头周围的区域，消除挖孔侧的灰边。底部输入框仍会随软键盘弹出而上移，普通模式继续保留安全边距。",
          "已安装的应用如需修复灰边，请在「我的应用」中点「…」→「更新此应用」，重新生成并安装新版 APK。网页端的改进已直接生效。"
        ],
        "ja": [
          "URL からでもファイルからでも、準備、アップロード、認証、送信の進み具合がわかります。サーバーが作成依頼を受け付けてから「待機中」と表示されます。",
          "HTML、ZIP、カスタムアイコン、アプリ紹介画像のアップロードが中断したら「送信を再開」を選んでください。期限切れの場合は選択済みのファイルを再送します。認証がタイムアウトした場合は、設定を保ったまま「再確認」できます。",
          "受け付けの確認が届かない場合は「送信状況を確認」を選んでください。6 時間以内に同じタブを再読み込みしても、受け付け済みの依頼を自動で探します。自動再試行で依頼が重複したり、作成回数が余分に消費されたりすることはありません。",
          "Android の「没入フルスクリーン」で横向きにしたとき、カメラの周囲までページが広がり、灰色の帯が残らなくなりました。画面下の入力欄は引き続きキーボードの上に移動します。通常モードの余白は変わりません。",
          "インストール済みのアプリに反映するには、「マイアプリ」→「…」→「このアプリを更新」から再作成し、新しい APK をインストールしてください。サイトの改善はすでに反映されています。"
        ],
        "ko": [
          "URL이나 파일로 앱을 만들 때 파일 준비, 업로드, 인증, 요청 전송 단계를 확인할 수 있습니다. 서버가 요청을 접수한 뒤에만 ‘대기 중’으로 표시됩니다.",
          "HTML, ZIP, 맞춤 아이콘 또는 앱 소개 이미지 업로드가 끊기면 ‘업로드 계속’을 누르세요. 업로드 기한이 지나면 선택한 파일을 다시 전송합니다. 인증 시간이 초과되면 설정을 유지한 채 ‘다시 인증’을 누르세요.",
          "접수 확인을 받지 못했다면 ‘전송 상태 확인’을 누르세요. 6시간 안에 같은 탭을 새로고침해도 접수된 작업을 다시 찾습니다. 자동 재시도 시 작업이 중복 등록되거나 생성 횟수가 추가로 차감되지 않습니다.",
          "Android에서 ‘몰입형 전체 화면’을 켜면 가로 모드에서 카메라 주변까지 페이지가 채워져 회색 띠가 사라집니다. 하단 입력란은 키보드 위로 올라오며 일반 모드의 여백은 그대로 유지됩니다.",
          "설치한 앱에 반영하려면 ‘내 앱’ → ‘…’ → ‘이 앱 업데이트’에서 앱을 다시 만들고 새 APK를 설치하세요. 웹사이트 개선 사항은 이미 적용되었습니다."
        ],
        "ar": [
          "عند إنشاء تطبيق من رابط أو ملف، تظهر مراحل تجهيز الملفات ورفعها والتحقق وإرسال الطلب. لا تظهر حالة «في الانتظار» إلا بعد أن يقبل الخادم الطلب.",
          "إذا انقطع رفع ملف HTML أو ZIP أو أيقونة مخصصة أو صور وصف التطبيق، اختر «متابعة الرفع». عند انتهاء المهلة تُرفع الملفات المحددة من جديد. وإذا انتهت مهلة التحقق، اختر «إعادة التحقق» مع الاحتفاظ بإعداداتك.",
          "إذا لم يصلك تأكيد، اختر «التحقق من الحالة». عند تحديث علامة التبويب نفسها خلال 6 ساعات، يحاول الموقع أيضًا استعادة الطلب المقبول. لن تؤدي المحاولات التلقائية إلى تكرار الطلب أو خصم عملية إنشاء إضافية.",
          "عند تفعيل «ملء الشاشة الغامر» على Android، تمتد الصفحة حول فتحة الكاميرا ويختفي الشريط الرمادي في الوضع الأفقي. تظل حقول الإدخال السفلية فوق لوحة المفاتيح عند ظهورها، وتبقى هوامش الوضع العادي كما هي.",
          "لتطبيق الإصلاح على تطبيق مثبّت، افتح «تطبيقاتي»، ثم «…»، ثم «تحديث هذا التطبيق». أنشئ التطبيق من جديد وثبّت ملف APK الجديد. تحسينات الموقع متاحة الآن."
        ],
        "ru": [
          "При создании приложения по ссылке или из файла теперь видны этапы подготовки, загрузки, проверки и отправки запроса. Статус «В очереди» появляется только после того, как сервер примет запрос.",
          "Если загрузка HTML, ZIP, значка или изображений для описания прервалась, нажмите «Продолжить загрузку». Если срок загрузки истёк, выбранные файлы отправятся заново. При тайм-ауте проверки нажмите «Повторить проверку». Настройки сохранятся.",
          "Не получили подтверждение? Нажмите «Проверить статус». Если обновить ту же вкладку в течение 6 часов, сайт также попытается найти принятый запрос. Автоматические повторы не создают дубликатов и не расходуют лимит сборок повторно.",
          "На Android с настройкой «Полноэкранный режим» страница в альбомной ориентации теперь заполняет область вокруг выреза камеры. Серая полоса исчезла. Нижние поля ввода по-прежнему поднимаются над клавиатурой, а в обычном режиме сохранены отступы.",
          "Для установленного приложения выберите «Мои приложения» → «…» → «Обновить приложение», соберите его заново и установите новый APK. Изменения на сайте уже действуют."
        ],
        "es": [
          "Al crear una app desde una URL o un archivo, verás las etapas de preparación, subida, verificación y envío. «En cola» solo aparece cuando el servidor acepta la solicitud.",
          "Si se interrumpe la subida de un HTML, un ZIP, un icono personalizado o imágenes de la descripción, pulsa «Reanudar subida». Si caduca la sesión, se vuelven a subir los archivos elegidos. Si se agota el tiempo de verificación, pulsa «Volver a verificar» sin perder la configuración.",
          "Si no recibes confirmación, pulsa «Consultar estado». Si recargas la misma pestaña en las siguientes 6 horas, el sitio también intentará recuperar la solicitud aceptada. Los reintentos automáticos no duplican la solicitud ni consumen otra generación de tu cuota.",
          "En Android, con «Pantalla completa inmersiva», la página se extiende alrededor de la cámara y desaparece la franja gris en horizontal. Los campos inferiores siguen subiendo por encima del teclado. El modo normal conserva sus márgenes.",
          "Para corregir una app instalada, ve a «Mis apps» → «…» → «Actualizar esta aplicación», vuelve a generarla e instala el nuevo APK. Las mejoras del sitio ya están disponibles."
        ],
        "pt": [
          "Ao criar um app a partir de uma URL ou de um arquivo, você acompanha a preparação, o envio dos arquivos, a verificação e o envio do pedido. O status “Na fila” só aparece quando o servidor aceita o pedido.",
          "Se o envio de um HTML, ZIP, ícone personalizado ou imagem da descrição for interrompido, toque em “Continuar envio”. Se a sessão expirar, os arquivos selecionados serão reenviados. Se a verificação expirar, toque em “Verificar de novo” sem perder as configurações.",
          "Se não receber confirmação, toque em “Consultar status”. Ao recarregar a mesma aba em até 6 horas, o site também tentará recuperar o pedido aceito. As tentativas automáticas não duplicam o pedido nem descontam outra geração da sua cota.",
          "No Android, com “Tela cheia imersiva”, a página ocupa o espaço ao redor da câmera e a faixa cinza desaparece no modo paisagem. Os campos inferiores continuam subindo acima do teclado. As margens do modo normal foram mantidas.",
          "Para corrigir um app instalado, acesse “Meus apps” → “…” → “Atualizar este aplicativo”, gere o app novamente e instale o novo APK. As melhorias do site já estão disponíveis."
        ],
        "fr": [
          "Que vous partiez d’une URL ou d’un fichier, vous pouvez suivre la préparation, le transfert des fichiers, la vérification et l’envoi de la demande. Le statut « En attente » apparaît uniquement après acceptation par le serveur.",
          "Si le transfert d’un fichier HTML ou ZIP, d’une icône personnalisée ou d’images de présentation s’interrompt, choisissez « Reprendre l’envoi ». Si la session a expiré, les fichiers sélectionnés sont renvoyés. Si la vérification expire, choisissez « Vérifier à nouveau » sans perdre vos réglages.",
          "Pas de confirmation ? Choisissez « Vérifier l’état ». Si vous actualisez le même onglet dans les 6 heures, le site essaie aussi de retrouver la demande acceptée. Les tentatives automatiques ne créent pas de doublon et ne décomptent pas de génération supplémentaire.",
          "Sur Android, avec « Plein écran immersif », la page s’étend autour de la caméra et la bande grise disparaît en mode paysage. Les champs du bas remontent toujours au-dessus du clavier. Le mode normal conserve ses marges.",
          "Pour corriger une application installée, ouvrez « Mes apps » → « … » → « Mettre à jour cette application », générez-la à nouveau et installez le nouvel APK. Les améliorations du site sont déjà en ligne."
        ],
        "de": [
          "Beim Erstellen einer App aus einer URL oder einer Datei sehen Sie jetzt die einzelnen Schritte von der Vorbereitung über den Upload und die Prüfung bis zum Absenden. „In Warteschlange“ erscheint erst, wenn der Server den Auftrag angenommen hat.",
          "Wenn der Upload von HTML- oder ZIP-Dateien, eigenen Symbolen oder Bildern für die App-Beschreibung abbricht, wählen Sie „Upload fortsetzen“. Ist die Sitzung abgelaufen, werden die ausgewählten Dateien erneut hochgeladen. Läuft die Prüfung ab, bleiben Ihre Einstellungen bei „Erneut prüfen“ erhalten.",
          "Keine Bestätigung erhalten? Wählen Sie „Status prüfen“. Wenn Sie denselben Tab innerhalb von 6 Stunden neu laden, sucht die Website ebenfalls nach dem angenommenen Auftrag. Automatische Wiederholungen erzeugen keinen zweiten Auftrag und belasten Ihr Kontingent nur einmal.",
          "Mit der Einstellung „Immersiver Vollbildmodus“ auf Android füllt die Seite im Querformat auch den Bereich um die Kamera aus. Der graue Streifen entfällt. Die unteren Eingabefelder rücken weiterhin über die Tastatur. Im normalen Modus bleiben die Abstände erhalten.",
          "Für eine bereits installierte App wählen Sie „Meine Apps“ → „…“ → „Diese App aktualisieren“. Erstellen Sie die App erneut und installieren Sie die neue APK. Die Verbesserungen der Website sind bereits verfügbar."
        ]
      }
    },
    {
      "id": "2026-12-27-local-icons-and-downloads",
      "publishedAt": "2026-12-27T02:07:01Z",
      "title": {
        "en": "Automatic app icons and cleaner download pages",
        "zh": "应用图标自动生成，下载页统计脚本警告已修复",
        "ja": "アプリアイコンの自動生成とダウンロードページの改善",
        "ko": "앱 아이콘 자동 생성 및 다운로드 페이지 개선",
        "ar": "إنشاء أيقونات التطبيقات تلقائيًا وتحسين صفحات التنزيل",
        "ru": "Автоматические значки приложений и обновлённые страницы скачивания",
        "es": "Iconos automáticos y mejoras en las páginas de descarga",
        "pt": "Ícones automáticos e melhorias nas páginas de download",
        "fr": "Création automatique d’icônes et amélioration des pages de téléchargement",
        "de": "Automatische App-Symbole und verbesserte Downloadseiten"
      },
      "paragraphs": {
        "en": [
          "If you haven’t uploaded an icon and none is available from your site or uploaded files, WebToApp creates a 512 × 512 icon using your app’s name and theme color. If the first character can’t be displayed, a geometric design takes its place.",
          "We filled in missing icons for 297 apps and fixed outdated icon links for 18 more. Existing icons were preserved. The app market, “My apps” and profiles now load app icons directly from WebToApp.",
          "Download pages and installable web apps (PWAs) now use the same icons. We also fixed a browser warning caused by an extra analytics script. Visit and download counts still work as before.",
          "These changes are live on the website. New Android, iOS, Windows, macOS and Linux builds include the icon. To change the icon on a device, open “My apps” → “…” → “Update this app”, rebuild and install the new version."
        ],
        "zh": [
          "如果你没有上传图标，WebToApp 也没能从网站或上传的文件中提取图标，就会用应用名的首字和主题色生成一枚 512 × 512 图标。首字无法显示时，会改用几何图案。",
          "我们已为 297 个应用补齐图标，并修复了另外 18 个应用的旧图标链接。原有图标保持不变。应用市场、「我的应用」和个人主页现在都直接从本站加载应用图标。",
          "下载页和可安装的网页应用（PWA）也使用同一套图标。我们还解决了额外统计脚本触发浏览器警告的问题，原有的访问和下载统计不受影响。",
          "网页上的更新已生效。新生成的 Android、iOS、Windows、macOS 和 Linux 安装包都会带上应用图标。如需更换设备上已安装应用的图标，请在「我的应用」中点「…」→「更新此应用」，重新生成并安装新版。"
        ],
        "ja": [
          "アイコンを指定せず、サイトやアップロードしたファイルにも使えるアイコンがない場合、WebToApp がアプリ名とテーマカラーから 512 × 512 のアイコンを作成します。先頭の文字を表示できない場合は幾何学模様を使います。",
          "アイコンがなかった 297 件のアプリにアイコンを追加し、別の 18 件で古い参照先を修正しました。既存のアイコンはそのままです。アプリマーケット、マイアプリ、プロフィールでは、当サイトから直接アイコンを読み込みます。",
          "ダウンロードページとインストール可能なウェブアプリ（PWA）でも同じアイコンを使用します。追加の解析スクリプトが原因でブラウザに警告が出る問題も修正しました。アクセス数とダウンロード数の集計に影響はありません。",
          "ウェブ上にはすでに反映されています。新しく生成する Android、iOS、Windows、macOS、Linux 版にはアプリアイコンが含まれます。インストール済みのアプリのアイコンを変えるには、「マイアプリ」→「…」→「このアプリを更新」から再生成し、新しいバージョンをインストールしてください。"
        ],
        "ko": [
          "직접 아이콘을 지정하지 않았고 웹사이트나 업로드한 파일에서도 아이콘을 찾을 수 없으면 WebToApp이 앱 이름과 테마 색상으로 512 × 512 아이콘을 만듭니다. 첫 글자를 표시할 수 없을 때는 기하학적 무늬를 사용합니다.",
          "아이콘이 없던 앱 297개에 아이콘을 추가하고 다른 앱 18개의 오래된 아이콘 링크를 수정했습니다. 기존 아이콘은 그대로 유지됩니다. 앱 마켓, ‘내 앱’, 프로필에서 앱 아이콘을 WebToApp에서 직접 불러옵니다.",
          "다운로드 페이지와 설치형 웹 앱(PWA)에서도 같은 아이콘을 사용합니다. 추가 통계 스크립트 때문에 브라우저에 경고가 표시되던 문제도 해결했습니다. 방문 및 다운로드 집계는 그대로 유지됩니다.",
          "웹사이트에는 이미 적용되었습니다. 새로 생성하는 Android, iOS, Windows, macOS, Linux 버전에 앱 아이콘이 포함됩니다. 기기에 설치된 앱의 아이콘을 바꾸려면 ‘내 앱’ → ‘…’ → ‘이 앱 업데이트’에서 앱을 다시 생성한 뒤 새 버전을 설치하세요."
        ],
        "ar": [
          "إذا لم ترفع أيقونة ولم يجد WebToApp أيقونة مناسبة في موقعك أو ملفاتك المرفوعة، فسينشئ أيقونة بمقاس 512 × 512 بكسل باستخدام اسم التطبيق ولون السمة. وإذا تعذّر عرض الحرف الأول، فسيستخدم شكلًا هندسيًا.",
          "أضفنا أيقونات إلى 297 تطبيقًا كانت تفتقر إليها وأصلحنا روابط الأيقونات القديمة في 18 تطبيقًا آخر. احتفظنا بالأيقونات الموجودة. يُحمّل سوق التطبيقات وقسم «تطبيقاتي» والملف الشخصي الأيقونات مباشرة من WebToApp.",
          "تستخدم صفحات التنزيل وتطبيقات الويب القابلة للتثبيت (PWA) الأيقونات نفسها. عالجنا أيضًا تحذيرًا في المتصفح كان يسبّبه برنامج نصي إضافي للإحصاءات. يستمر احتساب الزيارات والتنزيلات كالمعتاد.",
          "تظهر التغييرات على الموقع الآن. تشمل الإصدارات الجديدة لأنظمة Android وiOS وWindows وmacOS وLinux أيقونة التطبيق. لتغيير أيقونة تطبيق مثبّت على جهازك، افتح «تطبيقاتي» ثم «…» ثم «تحديث هذا التطبيق»، وأعد إنشاء التطبيق وثبّت الإصدار الجديد."
        ],
        "ru": [
          "Если вы не загрузили значок и на сайте или в загруженных файлах нет подходящего изображения, WebToApp создаст значок 512 × 512 пикселей по названию приложения и цвету темы. Если первый символ нельзя отобразить, появится геометрический узор.",
          "Мы добавили недостающие значки для 297 приложений и исправили устаревшие ссылки ещё для 18. Существующие значки сохранены. В маркете, разделе «Мои приложения» и профилях значки загружаются напрямую с WebToApp.",
          "На страницах скачивания и в устанавливаемых веб-приложениях (PWA) используются те же значки. Мы также устранили предупреждение браузера, которое вызывал дополнительный скрипт аналитики. Посещения и скачивания учитываются как прежде.",
          "На сайте изменения уже видны. Новые сборки для Android, iOS, Windows, macOS и Linux включают значок приложения. Чтобы сменить значок на устройстве, откройте «Мои приложения» → «…» → «Обновить приложение», соберите приложение заново и установите новую версию."
        ],
        "es": [
          "Si no subes un icono y tampoco hay uno disponible en tu sitio o en los archivos que subiste, WebToApp crea un icono de 512 × 512 píxeles con el nombre de la app y el color del tema. Si no puede mostrar la inicial, usa un diseño geométrico.",
          "Añadimos los iconos que faltaban en 297 apps y corregimos enlaces antiguos en otras 18. Conservamos los iconos existentes. El mercado, «Mis apps» y los perfiles ahora cargan los iconos directamente desde WebToApp.",
          "Las páginas de descarga y las apps web instalables (PWA) usan los mismos iconos. También corregimos una advertencia del navegador causada por un script adicional de estadísticas. Las visitas y descargas se siguen contando como antes.",
          "Los cambios ya están disponibles en la web. Las nuevas versiones para Android, iOS, Windows, macOS y Linux incluyen el icono de la app. Para cambiarlo en tu dispositivo, abre «Mis apps» → «…» → «Actualizar esta aplicación», vuelve a generar la app e instala la nueva versión."
        ],
        "pt": [
          "Se você não enviar um ícone e não houver um disponível no site ou nos arquivos enviados, o WebToApp cria um ícone de 512 × 512 pixels com o nome do app e a cor do tema. Se a inicial não puder ser exibida, o ícone terá um desenho geométrico.",
          "Adicionamos os ícones que faltavam em 297 apps e corrigimos links antigos em outros 18. Mantivemos os ícones existentes. O mercado, a seção “Meus apps” e os perfis agora carregam os ícones diretamente do WebToApp.",
          "As páginas de download e os apps da web instaláveis (PWA) usam os mesmos ícones. Também corrigimos um aviso do navegador causado por um script adicional de estatísticas. A contagem de visitas e downloads continua funcionando como antes.",
          "As mudanças já estão no site. As novas versões para Android, iOS, Windows, macOS e Linux incluem o ícone do app. Para alterar o ícone no dispositivo, acesse “Meus apps” → “…” → “Atualizar este aplicativo”, gere o app novamente e instale a nova versão."
        ],
        "fr": [
          "Si vous ne fournissez pas d’icône et qu’aucune n’est disponible sur votre site ou dans vos fichiers, WebToApp crée une icône de 512 × 512 pixels à partir du nom de l’app et de la couleur du thème. Si l’initiale ne peut pas s’afficher, un motif géométrique la remplace.",
          "Nous avons ajouté les icônes manquantes de 297 apps et corrigé les anciens liens de 18 autres. Les icônes existantes sont conservées. Le marché, « Mes apps » et les profils chargent maintenant les icônes directement depuis WebToApp.",
          "Les pages de téléchargement et les applications web installables (PWA) utilisent les mêmes icônes. Nous avons aussi corrigé un avertissement du navigateur dû à un script de statistiques supplémentaire. Le comptage des visites et des téléchargements reste inchangé.",
          "Les changements sont déjà visibles sur le site. Les nouvelles versions pour Android, iOS, Windows, macOS et Linux incluent l’icône de l’app. Pour la modifier sur votre appareil, ouvrez « Mes apps » → « … » → « Mettre à jour cette application », générez à nouveau l’app et installez la nouvelle version."
        ],
        "de": [
          "Wenn Sie kein Symbol hochladen und weder Ihre Website noch die hochgeladenen Dateien ein passendes Bild enthalten, erstellt WebToApp aus dem App-Namen und der Designfarbe ein Symbol mit 512 × 512 Pixeln. Lässt sich das erste Zeichen nicht darstellen, erscheint ein geometrisches Muster.",
          "Wir haben fehlende Symbole für 297 Apps ergänzt und veraltete Symbolverweise für 18 weitere korrigiert. Vorhandene Symbole bleiben erhalten. Der App-Markt, „Meine Apps“ und die Profile laden die Symbole jetzt direkt von WebToApp.",
          "Die Downloadseiten und installierbaren Web-Apps (PWA) verwenden dieselben Symbole. Wir haben auch die Browserwarnung behoben, die ein zusätzliches Analyseskript auf diesen Seiten ausgelöst hat. Besuche und Downloads werden wie bisher gezählt.",
          "Die Änderungen sind auf der Website bereits sichtbar. Neue Versionen für Android, iOS, Windows, macOS und Linux enthalten das App-Symbol. Um es auf Ihrem Gerät zu ändern, öffnen Sie „Meine Apps“ → „…“ → „Diese App aktualisieren“, erstellen Sie die App erneut und installieren Sie die neue Version."
        ]
      }
    },
    {
      "id": "2026-12-26-android-appearance-and-layout",
      "publishedAt": "2026-12-26T15:40:35Z",
      "title": {
        "en": "Android apps now follow your system theme by default. Build and download pages have a new layout",
        "zh": "Android 应用默认跟随系统外观，创建页和下载页布局更新",
        "ja": "Android アプリの外観が標準でシステムに連動。作成画面とダウンロード画面も改善",
        "ko": "Android 앱은 기본적으로 시스템 테마를 따르며 앱 생성 및 다운로드 화면도 개선됐습니다",
        "ar": "تطبيقات Android تتبع مظهر النظام تلقائيًا وتحسينات في صفحتي الإنشاء والتنزيل",
        "ru": "Приложения Android по умолчанию следуют теме системы. Обновлены страницы создания и скачивания",
        "es": "Las apps Android siguen el tema del sistema. Nuevos diseños para crear y descargar apps",
        "pt": "Apps Android seguem o tema do sistema por padrão e as páginas de criação e download foram atualizadas",
        "fr": "Les apps Android suivent le thème du système et les pages de création et de téléchargement évoluent",
        "de": "Android-Apps folgen dem Systemdesign. Erstellung und Download sind übersichtlicher"
      },
      "paragraphs": {
        "en": [
          "New Android builds follow your device’s light or dark theme by default. Under Android, set “Appearance” to “Always light” or “Always dark” to override it. Websites must support theme switching and may give their own settings priority.",
          "For an existing app, go to “My apps” → “…” → “Update this app”. Choose a theme, rebuild and install the new APK. Future updates keep your choice.",
          "On desktop, site analysis spans both settings columns. Link visibility and the build button share a bar below. On phones, platform tabs wrap and the HTML or ZIP file picker fits the screen. Build results separate the link, management button and messages.",
          "App market and profile cards line up tags, stats and buttons. Market and feedback filters wrap. Menus in “My apps” open above or below the button and scroll when space is tight.",
          "Cloud management tabs and forms adapt to small screens. On desktop, the notice editor sits beside its preview. Switching languages updates site analysis and cloud management labels while keeping your edited app name and notice draft.",
          "On desktop, the download page shows app details beside installation options for your device. Expand “Other devices” below for more platforms. These website layout and language changes need no rebuild."
        ],
        "zh": [
          "新生成的 Android 应用默认跟随系统切换深浅色。如果你更喜欢浅色界面，可以在「应用配置」→ Android →「外观模式」中选择「始终浅色」，也可以选择「始终深色」。网页需支持深浅色切换，网站自己的设置可能优先生效。",
          "已有应用请在「我的应用」中点「…」→「更新此应用」，选择外观并重新生成，再安装新版 APK。后续更新会保留你的选择。",
          "电脑上，站点分析结果横向排列，应用配置分为两栏，底部统一放置链接可见性选项和「生成应用」按钮。手机上，平台选项会自动换行，更新 HTML 或 ZIP 时文件选择框不再撑宽页面。生成后，链接、管理按钮和提示分开显示。",
          "应用市场和个人主页的卡片会对齐标签、统计和操作按钮。市场和反馈页的筛选项可换行。「我的应用」菜单会根据屏幕空间向上或向下展开，选项较多时可滚动查看。",
          "云管理的标签页和表单适配了小屏幕。电脑上，公告编辑器与预览并排显示。切换语言时，站点分析和云管理的文字会同步更新，已改的应用名和未发送的公告内容都会保留。",
          "下载页在电脑上并排显示应用信息和当前设备的安装选项。展开下方的「其他设备」即可查看其他平台。以上网页布局和语言切换改进无需重新生成应用。"
        ],
        "ja": [
          "新しく生成する Android アプリは、標準で端末のライト・ダークモードに合わせます。Android の「外観モード」で「常にライト」「常にダーク」も選べます。切り替えに対応したサイトでのみ反映され、サイト独自の設定が優先される場合があります。",
          "既存のアプリは「マイアプリ」→「…」→「このアプリを更新」で外観を選んで再生成し、新しい APK をインストールしてください。次回以降の更新でも選択は引き継がれます。",
          "パソコンではサイト分析の結果を横に並べ、設定を2列にまとめました。リンクの公開範囲と生成ボタンは両列の下にあります。スマートフォンでは端末タブが折り返され、HTML や ZIP の選択欄も画面内に収まります。生成結果のリンク、管理ボタン、お知らせも分けて表示します。",
          "アプリマーケットとプロフィールのカードでタグ、統計、ボタンの位置を揃えました。マーケットと掲示板の絞り込み項目は折り返して表示します。「マイアプリ」のメニューは空きに応じて上下に開き、スクロールできます。",
          "クラウド管理のタブや入力欄が小さな画面でも使いやすくなりました。パソコンではお知らせの編集欄とプレビューを並べて表示します。言語を切り替えるとサイト分析とクラウド管理の表示も更新され、編集中のアプリ名やお知らせの下書きは残ります。",
          "パソコンのダウンロード画面では、アプリ情報の横に今の端末へのインストール方法を表示します。他のプラットフォームは下の「その他の端末」から確認できます。画面表示と言語切り替えの改善にアプリの再生成は不要です。"
        ],
        "ko": [
          "새로 생성하는 Android 앱은 기본적으로 기기의 라이트 모드와 다크 모드를 따릅니다. Android의 ‘화면 모드’에서 ‘항상 라이트 모드’ 또는 ‘항상 다크 모드’를 선택할 수도 있습니다. 테마 전환을 지원하는 웹사이트에 적용되며 사이트 자체 설정이 우선할 수 있습니다.",
          "기존 앱은 ‘내 앱’ → ‘…’ → ‘이 앱 업데이트’에서 화면 모드를 선택하고 다시 생성한 뒤 새 APK를 설치하세요. 이후 업데이트에도 선택한 모드가 유지됩니다.",
          "컴퓨터에서는 사이트 분석 결과를 가로로 표시하고 앱 설정을 두 열로 나눴습니다. 링크 공개 범위와 생성 버튼은 두 열 아래에 모았습니다. 휴대폰에서는 플랫폼 탭이 줄바꿈되고 HTML 또는 ZIP 파일 선택란도 화면 안에 들어옵니다. 생성 결과의 링크와 관리 버튼, 안내도 구분해 표시합니다.",
          "앱 마켓과 프로필 카드에서 태그, 통계, 버튼의 위치를 맞췄습니다. 마켓과 게시판의 필터는 여러 줄로 표시됩니다. ‘내 앱’ 메뉴는 여유 공간에 따라 위나 아래로 열리고 항목이 많으면 스크롤할 수 있습니다.",
          "클라우드 관리 탭과 입력 양식이 작은 화면에 맞게 조정됩니다. 컴퓨터에서는 공지 편집기와 미리보기가 나란히 표시됩니다. 언어를 바꾸면 사이트 분석과 클라우드 관리의 문구도 바뀌며 수정한 앱 이름과 작성 중인 공지 내용은 유지됩니다.",
          "컴퓨터의 다운로드 페이지에서는 앱 정보 옆에 현재 기기의 설치 옵션이 표시됩니다. 아래의 ‘다른 기기’를 펼치면 다른 플랫폼도 볼 수 있습니다. 웹 화면과 언어 전환 개선 사항은 앱을 다시 생성하지 않아도 적용됩니다."
        ],
        "ar": [
          "تتبع تطبيقات Android الجديدة الوضع الفاتح أو الداكن للجهاز تلقائيًا. يمكنك اختيار «فاتح دائمًا» أو «داكن دائمًا» من «المظهر» في إعدادات Android. يجب أن يدعم الموقع تبديل المظهر وقد يعطي الأولوية لإعداداته الخاصة.",
          "لتغيير مظهر تطبيق موجود، افتح «تطبيقاتي» ثم «…» ثم «تحديث هذا التطبيق». اختر المظهر وأعد إنشاء التطبيق وثبّت ملف APK الجديد. سيُحفظ اختيارك في التحديثات التالية.",
          "على الكمبيوتر تظهر نتائج تحليل الموقع في صف واحد، وتحتها عمودان للإعدادات ثم شريط لتحديد خصوصية الرابط وإنشاء التطبيق. على الهاتف تتوزع تبويبات المنصات على عدة أسطر ويتسع عرض الشاشة لحقل اختيار ملف HTML أو ZIP. يظهر رابط التطبيق وزر الإدارة والرسائل بشكل منفصل بعد الإنشاء.",
          "تتراصف الوسوم والإحصاءات والأزرار في بطاقات سوق التطبيقات والملف الشخصي. تتوزع فلاتر السوق ولوحة الملاحظات على عدة أسطر، وتفتح قوائم «تطبيقاتي» لأعلى أو لأسفل حسب المساحة مع إمكانية التمرير.",
          "تتكيف تبويبات الإدارة السحابية ونماذجها مع الشاشات الصغيرة. على الكمبيوتر تظهر معاينة الإعلان بجانب المحرر. عند تبديل اللغة تتغيّر نصوص تحليل الموقع والإدارة السحابية مع الاحتفاظ باسم التطبيق الذي عدّلته ومسودة الإعلان.",
          "تعرض صفحة التنزيل على الكمبيوتر معلومات التطبيق بجوار خيارات التثبيت لجهازك. وسّع قسم «الأجهزة الأخرى» أدناه لعرض بقية المنصات. لا تتطلب تحسينات صفحات الموقع وتبديل اللغة إعادة إنشاء التطبيق."
        ],
        "ru": [
          "Новые сборки Android по умолчанию используют светлую или тёмную тему устройства. В разделе «Оформление» для Android можно выбрать «Всегда светлое» или «Всегда тёмное». Сайт должен поддерживать смену темы, а его собственные настройки могут иметь приоритет.",
          "Для существующего приложения откройте «Мои приложения» → «…» → «Обновить приложение». Выберите оформление, соберите приложение заново и установите новый APK. При следующих обновлениях выбор сохранится.",
          "На компьютере результаты анализа сайта расположены в ряд, настройки разбиты на две колонки, а под ними находятся выбор доступа по ссылке и кнопка сборки. На телефоне вкладки платформ переносятся, а поле выбора файла HTML или ZIP помещается на экране. После сборки ссылка, кнопка управления и сообщения выводятся отдельно.",
          "В маркете и профиле теги, статистика и кнопки на карточках выровнены. Фильтры маркета и доски отзывов переносятся на новую строку. Меню в разделе «Мои приложения» открываются вверх или вниз и при необходимости прокручиваются.",
          "Вкладки и формы облачного управления адаптированы к небольшим экранам. На компьютере предпросмотр объявления находится рядом с редактором. При смене языка обновляются подписи в анализе сайта и облачном управлении. Изменённое название приложения и черновик объявления сохраняются.",
          "На компьютере страница скачивания показывает сведения о приложении рядом с вариантами установки для вашего устройства. Ниже можно раскрыть раздел «Другие устройства». Для изменений интерфейса сайта и переключения языка повторная сборка не нужна."
        ],
        "es": [
          "Las nuevas versiones para Android siguen por defecto el tema claro u oscuro del dispositivo. En «Apariencia», dentro de Android, puedes elegir «Siempre claro» o «Siempre oscuro». El sitio debe admitir el cambio de tema y puede dar prioridad a sus propios ajustes.",
          "Para una app existente, ve a «Mis apps» → «…» → «Actualizar esta aplicación». Elige el tema, vuelve a generar la app e instala el nuevo APK. Las próximas actualizaciones conservarán tu elección.",
          "En el ordenador, el análisis del sitio aparece sobre dos columnas de ajustes. Debajo están la visibilidad del enlace y el botón para generar la app. En el móvil, las pestañas de plataformas se distribuyen en filas y el selector de archivos HTML o ZIP cabe en la pantalla. El resultado separa el enlace, el botón de gestión y los avisos.",
          "Las tarjetas del mercado y del perfil alinean etiquetas, estadísticas y botones. Los filtros del mercado y del tablón de comentarios se reparten en varias filas. Los menús de «Mis apps» se abren hacia arriba o abajo y permiten desplazarse si falta espacio.",
          "Las pestañas y los formularios de gestión en la nube se adaptan a pantallas pequeñas. En el ordenador, la vista previa del aviso aparece junto al editor. Al cambiar de idioma se actualizan los textos del análisis y de la gestión en la nube sin perder el nombre editado ni el borrador del aviso.",
          "En el ordenador, la página de descarga muestra la información de la app junto a las opciones de instalación para tu dispositivo. Despliega «Otros dispositivos» para ver más plataformas. Las mejoras de la interfaz web y del cambio de idioma no requieren volver a generar la app."
        ],
        "pt": [
          "Novas versões para Android seguem por padrão o tema claro ou escuro do dispositivo. Em “Aparência”, nas opções do Android, você pode escolher “Sempre claro” ou “Sempre escuro”. O site precisa permitir a troca de tema e pode dar prioridade às próprias configurações.",
          "Para um app existente, acesse “Meus apps” → “…” → “Atualizar este aplicativo”. Escolha o tema, gere o app novamente e instale o novo APK. Sua escolha será mantida nas próximas atualizações.",
          "No computador, os resultados da análise do site ficam acima de duas colunas de configurações. Abaixo delas estão a visibilidade do link e o botão de geração. No celular, as abas de plataformas ocupam várias linhas e o seletor de arquivos HTML ou ZIP cabe na tela. O resultado separa o link, o botão de gerenciamento e os avisos.",
          "Os cartões do mercado e do perfil agora alinham etiquetas, estatísticas e botões. Os filtros do mercado e do mural de feedback se distribuem em várias linhas. Os menus de “Meus apps” abrem para cima ou para baixo e permitem rolagem quando falta espaço.",
          "As abas e os formulários de gerenciamento na nuvem se ajustam a telas pequenas. No computador, a prévia do aviso aparece ao lado do editor. A troca de idioma atualiza os textos da análise e do gerenciamento na nuvem sem perder o nome editado do app nem o rascunho do aviso.",
          "No computador, a página de download mostra os dados do app ao lado das opções de instalação para seu dispositivo. Abra “Outros dispositivos” para ver mais plataformas. As melhorias na interface do site e na troca de idioma dispensam uma nova geração do app."
        ],
        "fr": [
          "Les nouvelles versions Android suivent par défaut le thème clair ou sombre de l’appareil. Dans « Apparence » sous Android, vous pouvez choisir « Toujours clair » ou « Toujours sombre ». Le site doit prendre en charge le changement de thème et peut privilégier ses propres réglages.",
          "Pour une app existante, ouvrez « Mes apps » → « … » → « Mettre à jour cette application ». Choisissez le thème, générez à nouveau l’app et installez le nouvel APK. Les mises à jour suivantes conserveront votre choix.",
          "Sur ordinateur, l’analyse du site apparaît au-dessus de deux colonnes de réglages. La visibilité du lien et le bouton de création sont regroupés en dessous. Sur mobile, les onglets de plateformes passent à la ligne et le sélecteur de fichiers HTML ou ZIP tient dans l’écran. Le résultat distingue le lien, le bouton de gestion et les messages.",
          "Les étiquettes, statistiques et boutons des fiches du marché et du profil sont alignés. Les filtres du marché et du forum passent à la ligne. Les menus de « Mes apps » s’ouvrent vers le haut ou le bas et défilent si besoin.",
          "Les onglets et formulaires de gestion cloud s’adaptent aux petits écrans. Sur ordinateur, l’aperçu de l’annonce apparaît à côté de l’éditeur. Changer de langue actualise les libellés de l’analyse du site et de la gestion cloud sans effacer le nom modifié ni le brouillon de l’annonce.",
          "Sur ordinateur, la page de téléchargement affiche les informations de l’app à côté des options d’installation pour votre appareil. Dépliez « Autres appareils » pour voir les autres plateformes. Ces améliorations du site et du changement de langue ne nécessitent pas de régénérer l’app."
        ],
        "de": [
          "Neu erstellte Android-Apps übernehmen standardmäßig das helle oder dunkle Design des Geräts. Unter Android können Sie für „Erscheinungsbild“ auch „Immer hell“ oder „Immer dunkel“ wählen. Die Website muss den Wechsel unterstützen und kann ihren eigenen Einstellungen Vorrang geben.",
          "Öffnen Sie für eine bestehende App „Meine Apps“ → „…“ → „Diese App aktualisieren“. Wählen Sie das Design, erstellen Sie die App erneut und installieren Sie die neue APK. Ihre Auswahl bleibt bei künftigen Updates erhalten.",
          "Am Computer stehen die Ergebnisse der Website-Analyse über zwei Spalten mit Einstellungen. Darunter finden Sie die Link-Sichtbarkeit und die Schaltfläche zum Erstellen. Auf dem Smartphone verteilen sich die Plattform-Tabs auf mehrere Zeilen. Die Dateiauswahl für HTML oder ZIP passt auf den Bildschirm. Link, Verwaltung und Hinweise erscheinen im Ergebnis getrennt.",
          "Im App-Markt und im Profil sind Tags, Statistiken und Schaltflächen der Karten ausgerichtet. Die Filter im Markt und im Feedback-Forum verteilen sich auf mehrere Zeilen. Menüs unter „Meine Apps“ öffnen sich je nach Platz nach oben oder unten und lassen sich scrollen.",
          "Tabs und Formulare der Cloud-Verwaltung passen sich kleinen Bildschirmen an. Am Computer steht die Vorschau neben dem Editor für Mitteilungen. Beim Sprachwechsel werden die Texte der Website-Analyse und der Cloud-Verwaltung aktualisiert. Der bearbeitete App-Name und der Entwurf der Mitteilung bleiben erhalten.",
          "Am Computer zeigt die Downloadseite die App-Informationen neben den Installationsoptionen für Ihr Gerät. Unter „Andere Geräte“ finden Sie weitere Plattformen. Für diese Änderungen an der Website und am Sprachwechsel müssen Sie die App nicht neu erstellen."
        ]
      }
    },
    {
      "id": "2026-12-26-cloud-and-market",
      "publishedAt": "2026-12-26T11:26:51Z",
      "title": {
        "en": "Cloud management from the first build, plus new ways to browse apps",
        "zh": "创建应用时就能启用云管理，应用市场新增列表视图",
        "ja": "初回ビルドからクラウド管理に対応。アプリ市場にリスト表示を追加",
        "ko": "첫 빌드부터 클라우드 관리 지원, 앱 마켓에 목록 보기 추가",
        "ar": "الإدارة السحابية من الإصدار الأول وعرض جديد لقائمة التطبيقات",
        "ru": "Облачное управление с первой сборки и просмотр приложений списком",
        "es": "Gestión en la nube desde la primera versión y nueva vista de lista",
        "pt": "Gestão na nuvem desde a primeira versão e nova visualização em lista",
        "fr": "Gestion cloud dès la première version et nouvel affichage en liste",
        "de": "Cloudverwaltung ab der ersten Version und neue Listenansicht im App-Markt"
      },
      "paragraphs": {
        "en": [
          "Turn on “Enable cloud management” in app settings. The first Android, Windows and Linux installers are ready for updates and announcements as soon as the build finishes. Your public or private link setting stays the same. We also fixed a signature check that could block some Android releases.",
          "In “My apps”, open the app’s ⋯ menu. “Manage app” opens the dashboard directly. If management is off, “Enable app management” turns it on and takes you there in one step.",
          "Switching an existing app? Choose “Build an update”, then publish to everyone under “Releases”. Anyone using the original installer needs to upgrade once from the same download link. iOS, iPadOS and macOS keep their usual installation process.",
          "On phones, drag across the bottom bar to switch tabs. Tap the current tab again to scroll to the top. The bar moves out of the way when the keyboard opens. Preview your app’s theme color using swatches, RGB sliders or a HEX code before saving.",
          "The app market remembers your grid or list view. Switching views keeps your search and filters. Clear a search with one tap in the market or in “My apps”.",
          "We updated loading indicators, app details, feedback replies, profile cards and download buttons. Theme transitions respect reduced motion. These interface changes need no rebuild."
        ],
        "zh": [
          "在应用配置里打开「启用云管理」，生成后就能下载支持更新和公告的 Android、Windows 和 Linux 首版安装包。私链或公链设置保持不变。同时修复了部分 Android 安装包因签名识别失败而无法发布的问题。",
          "打开「我的应用」里应用旁的「…」，点「管理应用」直接进入概览。未启用的应用会显示「启用管理应用」，点一次即可启用并进入概览。",
          "已有普通应用接入云管理后，请点「构建更新」，再到「版本发布」全量发布。已安装普通版的用户需从原下载链接更新一次。iOS、iPadOS 和 macOS 的安装方式不变。",
          "手机上可以沿底部导航栏拖动切换页面，再点当前标签即可回到顶部。弹出键盘时，底栏会自动让出空间。设置应用主题色时，可以点选色块、拖动 RGB 滑块或输入 HEX 色值，预览后再确认。",
          "应用市场可以在网格和列表之间切换，保留搜索词和筛选条件，并记住上次选择的视图。市场和「我的应用」的搜索框都能一键清空。",
          "列表加载提示、应用详情、反馈回复、个人主页卡片和下载按钮都做了调整。切换外观时的动画会遵循系统的减少动态效果设置。这些界面更新无需重新生成应用。"
        ],
        "ja": [
          "アプリの設定で「クラウド管理を有効化」をオンにすると、Android、Windows、Linux の初版から更新やお知らせを受け取れます。ビルド後すぐにダウンロードでき、リンクの公開設定は変わりません。一部の Android 版で署名の認識に失敗して公開できない問題も修正しました。",
          "「マイアプリ」でアプリの「…」を開き、「アプリ管理」を選ぶと概要が開きます。未設定の場合は「アプリ管理を有効にする」を押すだけで管理が有効になり、概要に移動します。",
          "通常版から切り替える場合は「更新をビルド」を選び、「リリース」で全員に公開します。通常版の利用者は元のリンクから一度更新してください。iOS、iPadOS、macOS のインストール方法は変わりません。",
          "スマートフォンでは下部のバーをドラッグしてタブを切り替え、選択中のタブをもう一度押すと先頭に戻れます。キーボードが開くと下部のバーは隠れます。テーマカラーは色見本、RGB スライダー、HEX コードで調整し、確定前に確認できます。",
          "アプリ市場では検索語や絞り込みを保ったままグリッドとリストを切り替えられます。表示形式は次回も維持されます。市場と「マイアプリ」ではワンタップで検索欄をクリアできます。",
          "読み込み表示、アプリの詳細、フィードバックの返信、プロフィールのカード、ダウンロードボタンを見直しました。テーマ切り替えは端末の視差効果を減らす設定に従います。画面の変更だけなら再ビルドは不要です。"
        ],
        "ko": [
          "앱 설정에서 ‘클라우드 관리 켜기’를 선택하면 Android, Windows, Linux 첫 버전부터 업데이트와 공지를 받을 수 있습니다. 빌드 직후 다운로드할 수 있으며 링크 공개 설정은 유지됩니다. 일부 Android 앱의 서명을 인식하지 못해 배포가 막히던 문제도 수정했습니다.",
          "‘내 앱’에서 앱 옆의 ‘…’를 누르고 ‘앱 관리’를 선택하면 바로 개요가 열립니다. 관리가 꺼져 있다면 ‘앱 관리 켜기’를 한 번 눌러 관리 기능을 켜고 개요로 이동할 수 있습니다.",
          "기존 일반 앱은 ‘업데이트 빌드’를 선택한 뒤 ‘릴리스’에서 전체 사용자에게 배포하세요. 일반 버전 사용자는 기존 다운로드 링크에서 한 번 업데이트해야 합니다. iOS, iPadOS, macOS 설치 방식은 그대로입니다.",
          "휴대폰에서는 하단 탐색 막대를 드래그해 탭을 전환하고 현재 탭을 다시 눌러 맨 위로 이동할 수 있습니다. 키보드가 열리면 하단 막대가 숨겨집니다. 색상표, RGB 슬라이더 또는 HEX 코드로 앱 테마 색상을 조정하고 저장 전에 미리 보세요.",
          "앱 마켓에서 격자와 목록 보기를 전환해도 검색어와 필터가 유지되며 마지막 보기 방식이 저장됩니다. 마켓과 ‘내 앱’에서 검색어를 한 번에 지울 수 있습니다.",
          "로딩 표시, 앱 상세 정보, 피드백 답글, 프로필 카드와 다운로드 버튼을 다듬었습니다. 테마 전환 애니메이션은 기기의 동작 줄이기 설정을 따릅니다. 화면 변경만으로는 앱을 다시 빌드할 필요가 없습니다."
        ],
        "ar": [
          "شغّل «تفعيل الإدارة السحابية» في إعدادات التطبيق. ستتمكن فور انتهاء البناء من تنزيل الإصدار الأول لأنظمة Android وWindows وLinux مع دعم التحديثات والإعلانات. يظل الرابط عامًا أو خاصًا حسب اختيارك. وأصلحنا مشكلة في التعرّف على التوقيع كانت تمنع نشر بعض إصدارات Android.",
          "في «تطبيقاتي»، افتح قائمة «…» بجوار التطبيق واختر «إدارة التطبيق» للانتقال مباشرة إلى لوحة التحكم. إذا كانت الإدارة متوقفة، فاضغط على «تفعيل إدارة التطبيق» لتفعيلها وفتح اللوحة بخطوة واحدة.",
          "لنقل تطبيق عادي إلى الإدارة السحابية، اختر «إنشاء تحديث» ثم انشر للجميع من «الإصدارات». على مستخدمي النسخة العادية التحديث مرة واحدة من رابط التنزيل الأصلي. لم تتغير طريقة التثبيت على iOS وiPadOS وmacOS.",
          "على الهاتف، اسحب على الشريط السفلي للتنقل بين التبويبات واضغط على التبويب الحالي مجددًا للعودة إلى أعلى الصفحة. يختفي الشريط عند ظهور لوحة المفاتيح. عاين لون التطبيق قبل حفظه باستخدام لوحة الألوان أو أشرطة RGB أو رمز HEX.",
          "يتذكّر متجر التطبيقات اختيارك بين الشبكة والقائمة، ويحافظ على البحث والفلاتر عند التبديل. يمكنك مسح البحث بضغطة واحدة في المتجر وفي «تطبيقاتي».",
          "حسّنا مؤشرات التحميل وتفاصيل التطبيقات والردود على الملاحظات وبطاقات الملف الشخصي وأزرار التنزيل. تراعي حركة تبديل المظهر إعداد تقليل الحركة في جهازك. لا تتطلب تغييرات الواجهة إعادة بناء التطبيق."
        ],
        "ru": [
          "В настройках приложения выберите «Включить облачное управление». Сразу после сборки можно скачать первую версию для Android, Windows и Linux с поддержкой обновлений и объявлений. Настройки доступа по ссылке сохранятся. Исправили ошибку распознавания подписи, которая мешала публикации некоторых версий для Android.",
          "В разделе «Мои приложения» откройте меню «…» рядом с приложением. Пункт «Управление приложением» сразу открывает панель управления. Если управление отключено, выберите «Включить управление приложением», чтобы включить его и перейти к обзору.",
          "Для обычного приложения выберите «Собрать обновление», затем опубликуйте версию для всех в разделе «Выпуски». Пользователям обычной версии нужно один раз обновиться по прежней ссылке. Установка на iOS, iPadOS и macOS не изменилась.",
          "На телефоне можно переключать вкладки, проводя пальцем по нижней панели. Повторное нажатие на текущую вкладку возвращает в начало страницы. При появлении клавиатуры нижняя панель скрывается. Цвет темы можно выбрать на палитре, настроить ползунками RGB или ввести код HEX и посмотреть результат до сохранения.",
          "Магазин запоминает вид каталога. При смене сетки на список и обратно сохраняются запрос и фильтры. В магазине и в разделе «Мои приложения» поиск можно очистить одним нажатием.",
          "Обновили индикаторы загрузки, сведения о приложениях, ответы на отзывы, карточки профиля и кнопки скачивания. Анимация смены темы учитывает настройку уменьшения движения. Для этих изменений интерфейса пересборка не нужна."
        ],
        "es": [
          "Activa «Activar gestión en la nube» al configurar la aplicación. En cuanto termine la compilación, podrás descargar la primera versión para Android, Windows y Linux con actualizaciones y avisos. El enlace seguirá siendo público o privado según tu elección. Corregimos un problema de reconocimiento de firmas que impedía publicar algunas versiones de Android.",
          "En «Mis apps», abre el menú «…» de la aplicación. «Gestionar aplicación» te lleva al panel directamente. Si la gestión está desactivada, pulsa «Activar gestión de la aplicación» para activarla y abrir el panel en un solo paso.",
          "Para incorporar una aplicación existente, elige «Compilar actualización» y publica para todos en «Versiones». Quienes tengan la versión normal deberán actualizarla una vez desde el enlace original. La instalación en iOS, iPadOS y macOS no cambia.",
          "En el móvil, desliza el dedo por la barra inferior para cambiar de pestaña. Toca de nuevo la pestaña actual para volver arriba. La barra se oculta al abrir el teclado. Prueba el color del tema con la paleta, los controles RGB o un código HEX antes de guardarlo.",
          "El mercado recuerda si prefieres cuadrícula o lista. Al cambiar de vista se conservan la búsqueda y los filtros. Puedes borrar la búsqueda con un toque en el mercado y en «Mis apps».",
          "Mejoramos los indicadores de carga, los detalles de las aplicaciones, las respuestas a comentarios, las tarjetas del perfil y los botones de descarga. La transición de tema respeta el ajuste de reducción de movimiento. Estos cambios visuales no requieren volver a compilar."
        ],
        "pt": [
          "Selecione “Ativar gestão na nuvem” ao configurar o app. Assim que a compilação terminar, você poderá baixar a primeira versão para Android, Windows e Linux com suporte a atualizações e avisos. A opção de link público ou privado será mantida. Corrigimos uma falha na identificação da assinatura que impedia a publicação de algumas versões para Android.",
          "Em “Meus apps”, abra o menu “…” do app. “Gerir aplicação” abre o painel diretamente. Se a gestão estiver desativada, toque em “Ativar gestão da aplicação” para ativá-la e abrir o painel em uma só etapa.",
          "Para incluir um app existente, escolha “Gerar atualização” e publique para todos em “Versões”. Quem já instalou a versão comum precisa atualizar uma vez pelo link original. A instalação no iOS, iPadOS e macOS continua igual.",
          "No celular, deslize o dedo pela barra inferior para trocar de aba. Toque novamente na aba atual para voltar ao topo. A barra se oculta quando o teclado aparece. Use a paleta, os controles RGB ou um código HEX para visualizar a cor do tema antes de salvar.",
          "O mercado lembra sua preferência entre grade e lista. A troca de visualização mantém a busca e os filtros. Você pode limpar a busca com um toque no mercado e em “Meus apps”.",
          "Atualizamos os indicadores de carregamento, os detalhes dos apps, as respostas aos comentários, os cartões do perfil e os botões de download. A troca de tema respeita a opção de reduzir movimento. Essas mudanças visuais dispensam uma nova compilação."
        ],
        "fr": [
          "Sélectionnez « Activer la gestion cloud » dans les réglages de l’application. Dès la fin de la compilation, vous pouvez télécharger la première version pour Android, Windows et Linux avec les mises à jour et les annonces. Le lien reste public ou privé selon votre choix. Nous avons corrigé un problème de reconnaissance de signature qui bloquait certaines publications Android.",
          "Dans « Mes apps », ouvrez le menu « … » de l’application. « Gérer l’application » ouvre directement le tableau de bord. Si la gestion est désactivée, « Activer la gestion de l’application » l’active et ouvre le tableau de bord en une seule étape.",
          "Pour une application existante, choisissez « Générer une version », puis publiez pour tout le monde dans « Versions ». Les utilisateurs de la version classique doivent la mettre à jour une fois via le lien d’origine. L’installation reste inchangée sur iOS, iPadOS et macOS.",
          "Sur mobile, faites glisser le doigt sur la barre du bas pour changer d’onglet. Touchez à nouveau l’onglet actif pour remonter en haut de la page. La barre se masque quand le clavier apparaît. Prévisualisez la couleur du thème avec le nuancier, les curseurs RGB ou un code HEX avant de valider.",
          "Le catalogue mémorise votre préférence entre grille et liste. La recherche et les filtres restent en place quand vous changez de vue. Effacez la recherche d’un geste dans le catalogue ou dans « Mes apps ».",
          "Nous avons revu les indicateurs de chargement, les détails des applications, les réponses aux commentaires, les cartes du profil et les boutons de téléchargement. La transition entre les thèmes respecte le réglage de réduction des animations. Ces changements visuels ne nécessitent aucune recompilation."
        ],
        "de": [
          "Wähle in den App-Einstellungen „Cloudverwaltung aktivieren“. Gleich nach dem Build kannst du die erste Version für Android, Windows und Linux mit Unterstützung für Updates und Mitteilungen herunterladen. Dein Link bleibt wie gewählt öffentlich oder privat. Ein Fehler bei der Signaturerkennung, der manche Android-Veröffentlichungen blockierte, wurde behoben.",
          "Öffne unter „Meine Apps“ das Menü „…“ neben der App. „App verwalten“ führt direkt zur Übersicht. Ist die Verwaltung noch aus, aktiviert „App-Verwaltung aktivieren“ sie und öffnet die Übersicht in einem Schritt.",
          "Für eine bestehende App wählst du „Update erstellen“ und veröffentlichst das Update unter „Versionen“ für alle. Wer die bisherige Version installiert hat, muss sie einmal über den ursprünglichen Link aktualisieren. Die Installation unter iOS, iPadOS und macOS bleibt gleich.",
          "Auf dem Smartphone kannst du durch Ziehen auf der unteren Leiste den Tab wechseln. Tippe erneut auf den aktiven Tab, um nach oben zu springen. Bei geöffneter Tastatur wird die Leiste ausgeblendet. Prüfe die App-Farbe vor dem Speichern mit Farbfeldern, RGB-Reglern oder einem HEX-Code.",
          "Der App-Markt merkt sich deine Wahl zwischen Raster und Liste. Beim Wechsel bleiben Suchbegriff und Filter erhalten. Im Markt und unter „Meine Apps“ kannst du die Suche mit einem Tipp leeren.",
          "Ladeanzeigen, App-Details, Antworten auf Feedback, Profilkarten und Download-Schaltflächen wurden überarbeitet. Der Themenwechsel berücksichtigt die Systemeinstellung für reduzierte Bewegung. Für diese Änderungen an der Oberfläche ist kein neuer Build nötig."
        ]
      }
    },
    {
      "id": "2026-12-26-web-interface",
      "publishedAt": "2026-12-26T07:06:00Z",
      "title": {
        "en": "WebToApp gets a new look and a simpler way to create apps",
        "zh": "WebToApp 界面焕新，创建应用更简洁",
        "ja": "WebToApp のデザインを刷新し、アプリ作成画面をシンプルにしました",
        "ko": "WebToApp 디자인이 새로워지고 앱 만들기가 간편해졌습니다",
        "ar": "تصميم جديد لـ WebToApp وخطوات أبسط لإنشاء التطبيقات",
        "ru": "Новый облик WebToApp и более простая страница создания приложений",
        "es": "WebToApp estrena diseño y simplifica la creación de apps",
        "pt": "WebToApp ganha um novo visual e uma página de criação mais simples",
        "fr": "WebToApp fait peau neuve et simplifie la création d’apps",
        "de": "Neues Design für WebToApp und eine übersichtlichere App-Erstellung"
      },
      "paragraphs": {
        "en": [
          "The create page now has one centered column on phones and computers. Tap or drag to switch between a website URL and an HTML file. You can also upload a ZIP containing your site.",
          "WebToApp now uses its original app icon and an iOS-style interface. The appearance menu lets you follow your device settings or choose a light background or a pure black one.",
          "You can drag the settings switches and the private/public selector. You can also focus a switch with the keyboard and press Space. We’ve updated the build progress display and adapted animations for reduced motion and controls for right-to-left layouts.",
          "The app market brings search and filters together. My apps, Feedback, Profile and Cloud management now share the same cards, menus and dialogs. On small screens, the selected cloud tab scrolls into view.",
          "Existing download links open the updated page. Managed apps also have redesigned web launch and update pages. You don’t need to rebuild or reinstall your apps."
        ],
        "zh": [
          "手机和电脑上的创建页都改为居中单栏。轻点或拖动就能在「网站链接」和「HTML 文件」之间切换，也可以上传网站 ZIP 压缩包。",
          "网站换上了 WebToApp 原版应用图标，界面采用 iOS 风格。打开顶部的外观菜单，可以跟随系统，也可以手动选择浅色或纯黑背景的深色模式。",
          "配置开关和「私链 / 公链」都可以拖动切换。用键盘选中开关后，按空格也能切换。生成进度的展示已更新，动画会遵循系统的减少动态效果设置，控件也适配了从右到左的布局。",
          "应用市场的搜索和筛选集中在一起。「我的应用」、反馈、个人资料和云管理统一了卡片、菜单和弹窗。小屏幕上，云管理会自动滚动到选中的标签页。",
          "原有下载链接打开后就能看到新版下载页。云管理应用的网页启动页和更新页也已同步改版。已有应用无需重新生成或安装。"
        ],
        "ja": [
          "スマートフォンでもパソコンでも、作成画面は中央にまとめた1列のレイアウトになりました。タップまたはドラッグでウェブサイトの URL と HTML ファイルを切り替えられます。サイトをまとめた ZIP ファイルもアップロードできます。",
          "WebToApp 本来のアプリアイコンを採用し、画面を iOS 風に統一しました。上部の外観メニューで、端末の設定に合わせるか、ライトモードまたは背景が真っ黒なダークモードを選べます。",
          "設定のスイッチやリンクの公開範囲はドラッグで切り替えられます。キーボードでスイッチにフォーカスしてスペースキーを押しても切り替えられます。生成の進捗表示を見直し、視差効果を減らす設定や右から左に読む言語にも対応しました。",
          "アプリマーケットの検索と絞り込みを1か所にまとめました。マイアプリ、フィードバック、プロフィール、クラウド管理のカードやメニュー、ダイアログも統一しました。小さな画面では、クラウド管理で選んだタブまで自動でスクロールします。",
          "これまでのダウンロードリンクから新しいページを開けます。クラウド管理アプリのウェブ上の起動ページと更新ページも刷新しました。アプリの再生成や再インストールは不要です。"
        ],
        "ko": [
          "휴대폰과 컴퓨터 모두 만들기 화면을 가운데 한 열로 정리했습니다. 누르거나 드래그해서 웹사이트 URL과 HTML 파일을 전환할 수 있습니다. 사이트를 ZIP 파일로 묶어서 올릴 수도 있습니다.",
          "WebToApp의 원래 앱 아이콘을 적용하고 화면을 iOS 스타일로 통일했습니다. 상단의 화면 모드 메뉴에서 시스템 설정을 따르거나 라이트 모드와 검은색 배경의 다크 모드 중 하나를 선택하세요.",
          "설정 스위치와 링크 공개 범위를 드래그해서 바꿀 수 있습니다. 키보드로 스위치에 초점을 맞추고 스페이스바를 눌러도 됩니다. 앱 생성 진행률 표시를 개선하고 동작 줄이기 설정과 오른쪽에서 왼쪽으로 읽는 언어에 맞게 화면을 조정했습니다.",
          "앱 마켓의 검색과 필터를 한곳에 모았습니다. 내 앱, 피드백, 프로필, 클라우드 관리의 카드와 메뉴, 대화 상자도 통일했습니다. 작은 화면에서는 클라우드 관리에서 선택한 탭이 보이도록 자동으로 스크롤됩니다.",
          "기존 다운로드 링크를 열면 새 페이지가 표시됩니다. 클라우드로 관리하는 앱의 웹 실행 페이지와 업데이트 페이지도 새로워졌습니다. 앱을 다시 만들거나 설치할 필요가 없습니다."
        ],
        "ar": [
          "تظهر أدوات الإنشاء الآن في عمود واحد وسط الشاشة على الهاتف والكمبيوتر. انقر أو اسحب للتبديل بين رابط الموقع وملف HTML. ويمكنك أيضًا رفع موقعك في ملف ZIP.",
          "اعتمدنا أيقونة تطبيق WebToApp الأصلية وتصميمًا بأسلوب iOS. من قائمة المظهر في الأعلى يمكنك اتباع إعدادات الجهاز أو اختيار الوضع الفاتح أو الوضع الداكن بخلفية سوداء بالكامل.",
          "يمكنك سحب مفاتيح الإعدادات وتغيير خصوصية الرابط بين خاص وعام بالسحب. ويمكنك أيضًا تحديد المفتاح بلوحة المفاتيح والضغط على مفتاح المسافة. حدّثنا عرض تقدّم الإنشاء وراعينا إعداد تقليل الحركة واتجاه العرض من اليمين إلى اليسار.",
          "جمعنا البحث والتصفية في مكان واحد في سوق التطبيقات. ووحّدنا تصميم البطاقات والقوائم ومربعات الحوار في تطبيقاتي والملاحظات والملف الشخصي والإدارة السحابية. على الشاشات الصغيرة، تنتقل قائمة التبويبات تلقائيًا لإظهار التبويب المحدّد في الإدارة السحابية.",
          "تفتح روابط التنزيل الحالية الصفحة الجديدة. وحدّثنا أيضًا صفحات الويب لتشغيل التطبيقات المُدارة سحابيًا وتحديثها. لا حاجة إلى إعادة إنشاء التطبيقات أو تثبيتها."
        ],
        "ru": [
          "На телефоне и компьютере все элементы страницы создания теперь собраны в одну колонку по центру. Нажмите или перетащите переключатель, чтобы выбрать ссылку на сайт или HTML-файл. Сайт также можно загрузить в ZIP-архиве.",
          "Теперь на сайте используется оригинальная иконка WebToApp, а интерфейс оформлен в стиле iOS. В меню оформления вверху можно выбрать системную тему, светлую или тёмную с полностью чёрным фоном.",
          "Переключатели настроек и доступа по ссылке можно перетаскивать. С клавиатуры выберите переключатель и нажмите пробел. Мы обновили индикатор сборки, учли системную настройку уменьшения движения и адаптировали элементы управления для письма справа налево.",
          "В маркете поиск и фильтры теперь рядом. Карточки, меню и диалоги в разделах «Мои приложения», «Обсуждения», профиле и облачной панели выглядят одинаково. На маленьких экранах панель автоматически прокручивается до выбранной вкладки.",
          "Прежние ссылки ведут на обновлённые страницы загрузки. Для приложений с облачным управлением мы также обновили веб-страницы запуска и обновления. Пересобирать или переустанавливать приложения не нужно."
        ],
        "es": [
          "En el móvil y el ordenador, la página de creación ahora se organiza en una sola columna centrada. Toca o desliza el selector para elegir entre la URL de un sitio y un archivo HTML. También puedes subir el sitio en un archivo ZIP.",
          "Recuperamos el icono original de WebToApp y adoptamos un diseño al estilo de iOS. En el menú de apariencia de la parte superior puedes usar el tema del sistema, el modo claro o el oscuro con fondo negro puro.",
          "Puedes arrastrar los interruptores y el selector de enlace privado o público. Con el teclado, sitúate en un interruptor y pulsa la barra espaciadora. Actualizamos el indicador de progreso y adaptamos la interfaz a la opción de reducir el movimiento y a los idiomas que se leen de derecha a izquierda.",
          "El mercado de apps reúne la búsqueda y los filtros. Mis apps, Opiniones, Perfil y la gestión en la nube comparten el diseño de tarjetas, menús y diálogos. En pantallas pequeñas, la barra de pestañas de la nube se desplaza para mostrar la pestaña seleccionada.",
          "Los enlaces de descarga existentes abren la página renovada. También actualizamos las páginas web de inicio y actualización de las apps gestionadas en la nube. No necesitas volver a generar ni instalar tus apps."
        ],
        "pt": [
          "No celular e no computador, a página de criação agora tem uma única coluna centralizada. Toque ou arraste o seletor para alternar entre o endereço do site e um arquivo HTML. Também é possível enviar o site em um arquivo ZIP.",
          "Adotamos o ícone original do WebToApp e uma interface no estilo do iOS. No menu de aparência no topo da página, você pode seguir o tema do sistema ou escolher o modo claro ou o escuro com fundo totalmente preto.",
          "Arraste os interruptores das configurações ou o seletor de link privado ou público. Pelo teclado, selecione o interruptor e pressione a barra de espaço. Atualizamos o indicador de progresso e adaptamos a interface à opção de reduzir movimento e aos idiomas escritos da direita para a esquerda.",
          "O mercado de apps reúne a busca e os filtros. Meus apps, Feedback, Perfil e a gestão na nuvem usam o mesmo estilo de cartões, menus e caixas de diálogo. Em telas pequenas, a barra de abas da nuvem desliza para mostrar a aba selecionada.",
          "Os links de download existentes abrem a nova página. Também renovamos as páginas da web para abrir e atualizar apps gerenciados na nuvem. Não é preciso gerar nem instalar os apps novamente."
        ],
        "fr": [
          "Sur téléphone comme sur ordinateur, la page de création tient désormais dans une seule colonne centrée. Touchez ou faites glisser le sélecteur pour choisir entre une adresse web et un fichier HTML. Vous pouvez aussi importer votre site au format ZIP.",
          "WebToApp reprend son icône d’origine et adopte une interface de style iOS. Dans le menu d’apparence en haut de la page, vous pouvez suivre le thème du système ou choisir le mode clair ou le mode sombre sur fond noir.",
          "Vous pouvez faire glisser les interrupteurs et le sélecteur de lien privé ou public. Au clavier, placez le focus sur un interrupteur et appuyez sur la barre d’espace. Nous avons revu l’affichage de la progression et adapté les commandes à la réduction des animations et aux langues qui se lisent de droite à gauche.",
          "Le marché des apps regroupe la recherche et les filtres. Les cartes, menus et boîtes de dialogue ont été harmonisés dans Mes apps, Avis, Profil et la gestion dans le cloud. Sur petit écran, la barre d’onglets du cloud défile pour afficher l’onglet sélectionné.",
          "Vos liens de téléchargement ouvrent la nouvelle page. Nous avons aussi revu les pages web de lancement et de mise à jour des apps gérées dans le cloud. Vous n’avez pas besoin de recréer ni de réinstaller vos apps."
        ],
        "de": [
          "Auf dem Smartphone und am Computer stehen die Bedienelemente jetzt in einer Spalte in der Mitte. Tippe auf den Schalter oder ziehe ihn, um zwischen Website-URL und HTML-Datei zu wechseln. Du kannst deine Website auch als ZIP-Datei hochladen.",
          "WebToApp verwendet das ursprüngliche App-Symbol und ein Design im Stil von iOS. Im Menü oben kannst du dem Systemdesign folgen oder den hellen Modus oder den dunklen Modus mit schwarzem Hintergrund wählen.",
          "Ziehe die Schalter in den Einstellungen oder wechsle per Ziehen zwischen privatem und öffentlichem Link. Mit der Tastatur kannst du einen Schalter auswählen und die Leertaste drücken. Wir haben die Fortschrittsanzeige überarbeitet und berücksichtigen reduzierte Bewegung und die Leserichtung von rechts nach links.",
          "Im App-Markt stehen Suche und Filter jetzt zusammen. Karten, Menüs und Dialoge in „Meine Apps“, Feedback, Profil und Cloud-Verwaltung haben ein einheitliches Design. Auf kleinen Bildschirmen scrollt die Cloud-Verwaltung automatisch zum ausgewählten Tab.",
          "Bestehende Downloadlinks öffnen die neue Seite. Auch die Webseiten zum Starten und Aktualisieren von Apps mit Cloud-Verwaltung wurden überarbeitet. Du musst deine Apps weder neu erstellen noch neu installieren."
        ]
      }
    },
    {
      "id": "2026-12-24-builds-and-downloads",
      "publishedAt": "2026-12-24T09:39:00Z",
      "title": {
        "en": "Build from large web pages, with more reliable uploads and downloads",
        "zh": "大网页也能继续创建应用，HTML 上传和安装包下载更稳了",
        "ja": "大きなページからもアプリを作成。アップロードとダウンロードも安定しました",
        "ko": "큰 웹페이지에서도 앱을 만들 수 있고 파일 전송이 더 안정적입니다",
        "ar": "أنشئ تطبيقات من صفحات كبيرة واستمتع برفع وتنزيل أكثر استقرارًا",
        "ru": "Создание приложений из больших страниц и более надёжная передача файлов",
        "es": "Crea apps desde páginas grandes y disfruta de transferencias más fiables",
        "pt": "Crie apps a partir de páginas grandes e transfira arquivos com mais estabilidade",
        "fr": "Créez des apps à partir de grandes pages et profitez de transferts plus fiables",
        "de": "Apps aus großen Webseiten erstellen und Dateien zuverlässiger übertragen"
      },
      "paragraphs": {
        "en": [
          "For large pages, we read the beginning first. If you see a partial analysis, check the name and icon and continue. You can edit settings while the site responds. Your changes stay in place when the results arrive.",
          "Upload progress appears as soon as you pick an HTML file. Large files upload in parallel chunks, with HTML compression in supported browsers. After an interruption, we check progress and resend only unconfirmed chunks.",
          "When you build from a URL, we reuse the icon found during analysis. A brief connection failure triggers one automatic retry with the same request ID to avoid duplicate builds.",
          "App details and publishing controls are easier to find. Build progress, results for each platform and downloads now appear together. The download page highlights the installation option for your device.",
          "Quick repeat taps start only one download. Compatible browsers can reuse a cached package or resume an interrupted download.",
          "My Apps now has bulk actions. “Remove from this device” clears only local history. Once we verify ownership, “Delete permanently” also disables shared links. This cannot be undone.",
          "The market, profiles and feedback are easier to browse on phones. Icons and avatars use less data. The market and app pages now show icons consistently, including solid colours.",
          "You can pick or drag images into feedback posts and replies. Uploads start on selection. We keep unpublished images for 20 minutes.",
          "New Android builds use rounded home screen icons and keep bottom input fields visible when the keyboard opens. We also fixed pages and video links that failed to open in macOS apps."
        ],
        "zh": [
          "网页太大时，现在会先读取开头的内容。看到「部分分析」后，确认名称和图标就能继续生成。等待网站响应时也可以先填写配置，稍后返回的结果会保留你的修改。",
          "选择 HTML 文件后就能看到上传进度。大文件会分片并行上传，浏览器支持时还会压缩 HTML。网络中断后，页面会核对进度，只补传未确认的部分。",
          "用网址生成应用时，系统会复用分析时获取的图标，减少重复上传。遇到短暂的网络故障，页面会用同一个请求编号自动重试一次，避免重复生成。",
          "创建页把应用信息和发布设置放在更显眼的位置。生成进度、各平台结果和下载入口集中在一起，下载页会优先显示适合当前设备的安装方式。",
          "快速连点下载按钮只会启动一次下载。支持缓存和断点续传的浏览器可以复用已有的安装包，或从中断处继续下载。",
          "「我的应用」支持批量管理。选择「仅从本机移除」，分享链接仍然有效。验证所有权后可选择「永久删除应用」，这会让分享链接失效，且无法撤销。",
          "应用市场、个人资料和反馈页在手机上更易浏览，图标和头像加载更省流量。市场和详情页统一了图标显示规则，纯色图标也可以使用。",
          "反馈和回复都能添加图片，也可以直接拖入。选图后就开始上传，未发布的图片会暂存 20 分钟。",
          "新生成的 Android 应用使用圆角桌面图标，也修复了键盘遮挡底部输入框的问题。macOS 应用修复了部分网页和视频链接打不开的问题。"
        ],
        "ja": [
          "大きなページは冒頭から読み取ります。「一部解析」と表示されたら、名前とアイコンを確認して作成を続けられます。サイトの応答を待つ間に変更した設定は、結果が届いても保持されます。",
          "HTML ファイルを選ぶとすぐに進捗が表示されます。大きなファイルは分割して並行送信し、対応ブラウザーでは HTML を圧縮します。通信が途切れた場合は進捗を確認し、未確認の部分だけを再送します。",
          "URL から作成する際は、分析時に取得したアイコンを再利用します。一時的な通信エラー時は同じリクエスト ID で一度だけ再試行し、重複作成を防ぎます。",
          "アプリ情報と公開設定を見つけやすくしました。作成の進捗、各 OS の結果、ダウンロードをまとめて確認できます。ダウンロードページではお使いの端末に合ったインストール方法を優先して表示します。",
          "ダウンロードボタンを連続で押しても開始は一度だけです。対応ブラウザーでは保存済みのパッケージを再利用したり、途中から再開したりできます。",
          "マイアプリで一括管理ができます。端末からの削除は履歴だけが対象です。所有者確認後にアプリを完全に削除すると、共有リンクも無効になります。この操作は取り消せません。",
          "スマートフォンでマーケット、プロフィール、フィードバックを見やすくしました。アイコンやアバターの通信量を減らし、マーケットと詳細画面でアイコンの表示を統一しました。単色のアイコンも使えます。",
          "投稿にも返信にも画像を選択またはドラッグして追加できます。選択後すぐにアップロードが始まり、未投稿の画像は 20 分間保存されます。",
          "新しく作成する Android アプリのホーム画面アイコンを角丸にし、キーボードで下部の入力欄が隠れる問題を修正しました。macOS アプリでは一部のページや動画リンクが開かない問題を修正しました。"
        ],
        "ko": [
          "큰 페이지는 앞부분부터 읽습니다. 부분 분석 안내가 나오면 이름과 아이콘을 확인하고 계속 진행하세요. 사이트 응답을 기다리며 수정한 설정은 결과가 도착해도 유지됩니다.",
          "HTML 파일을 선택하면 바로 진행률이 표시됩니다. 큰 파일은 여러 조각으로 나눠 동시에 올리고, 지원되는 브라우저에서는 HTML을 압축합니다. 연결이 끊기면 진행률을 확인한 뒤 확인되지 않은 부분만 다시 보냅니다.",
          "URL로 앱을 만들 때 분석 과정에서 가져온 아이콘을 재사용합니다. 일시적인 연결 오류가 발생하면 같은 요청 ID로 한 번만 재시도해 중복 생성을 방지합니다.",
          "앱 정보와 공개 설정을 찾기 쉬워졌습니다. 생성 진행률, 플랫폼별 결과, 다운로드를 한곳에서 볼 수 있습니다. 다운로드 페이지는 현재 기기에 맞는 설치 방법을 먼저 보여 줍니다.",
          "다운로드 버튼을 연속해서 눌러도 한 번만 시작합니다. 지원되는 브라우저에서는 캐시된 설치 파일을 다시 쓰거나 중단된 다운로드를 이어받을 수 있습니다.",
          "내 앱에서 여러 앱을 한꺼번에 관리할 수 있습니다. 기기에서만 지우면 기록만 사라집니다. 소유권 확인 후 앱을 영구 삭제하면 공유 링크도 무효가 되며 되돌릴 수 없습니다.",
          "모바일에서 마켓, 프로필, 피드백을 보기 편해졌습니다. 아이콘과 아바타의 데이터 사용량을 줄이고 마켓과 상세 페이지의 아이콘 표시 방식을 통일했습니다. 단색 아이콘도 사용할 수 있습니다.",
          "피드백과 답글 모두 이미지를 선택하거나 끌어다 놓을 수 있습니다. 선택 즉시 업로드가 시작되며 게시하지 않은 이미지는 20분간 보관합니다.",
          "새 Android 앱에는 모서리가 둥근 홈 화면 아이콘이 적용되며 키보드가 하단 입력란을 가리는 문제를 수정했습니다. macOS 앱에서 일부 페이지와 동영상 링크가 열리지 않던 문제도 해결했습니다."
        ],
        "ar": [
          "نقرأ بداية الصفحات الكبيرة أولًا. إذا ظهر تحليل جزئي، تحقّق من الاسم والأيقونة وتابع الإنشاء. يمكنك تعديل الإعدادات أثناء انتظار رد الموقع، وستبقى تعديلاتك عند وصول النتائج.",
          "يظهر تقدّم الرفع فور اختيار ملف HTML. نرفع الملفات الكبيرة على أجزاء بالتوازي ونضغط HTML في المتصفحات الداعمة. عند انقطاع الاتصال، نتحقّق من التقدّم ونعيد إرسال الأجزاء التي لم يتأكد وصولها فقط.",
          "عند إنشاء تطبيق من رابط، نعيد استخدام الأيقونة التي وجدناها أثناء التحليل. إذا تعثّر الاتصال مؤقتًا، نعيد المحاولة مرة واحدة بمعرّف الطلب نفسه لتفادي إنشاء التطبيق مرتين.",
          "أصبح العثور على تفاصيل التطبيق وإعدادات النشر أسهل. يجمع مكان واحد تقدّم الإنشاء ونتائج كل منصة وروابط التنزيل. وتبرز صفحة التنزيل طريقة التثبيت المناسبة لجهازك.",
          "النقر المتكرر بسرعة على زر التنزيل يبدأ تنزيلًا واحدًا فقط. يمكن للمتصفحات الداعمة إعادة استخدام حزمة محفوظة أو استئناف تنزيل انقطع.",
          "يمكنك إدارة عدة تطبيقات معًا من «تطبيقاتي». الإزالة من الجهاز تمحو السجل المحلي فقط. بعد التحقّق من الملكية يمكنك حذف التطبيق نهائيًا، فتتوقف روابط المشاركة أيضًا. لا يمكن التراجع عن الحذف النهائي.",
          "أصبح تصفّح المتجر والملفات الشخصية والملاحظات أسهل على الهاتف. تستهلك الأيقونات والصور الشخصية بيانات أقل، وتظهر الأيقونات بالطريقة نفسها في المتجر وصفحات التفاصيل. يمكنك أيضًا استخدام أيقونات بلون واحد.",
          "يمكنك إضافة الصور إلى الملاحظات والردود باختيارها أو سحبها. يبدأ الرفع فور الاختيار، ونحتفظ بالصور غير المنشورة لمدة 20 دقيقة.",
          "تستخدم تطبيقات Android الجديدة أيقونات بزوايا مستديرة على الشاشة الرئيسية. أصلحنا مشكلة حجب لوحة المفاتيح لحقول الإدخال السفلية، ومشكلة تعذّر فتح بعض الصفحات وروابط الفيديو في تطبيقات macOS."
        ],
        "ru": [
          "Для больших страниц мы сначала читаем начало. Если анализ частичный, проверьте название и значок и продолжайте создание. Пока сайт отвечает, можно менять настройки. Когда придут результаты, ваши правки сохранятся.",
          "Ход загрузки виден сразу после выбора HTML-файла. Большие файлы отправляются по частям параллельно. Если браузер поддерживает сжатие, HTML сжимается. После обрыва связи повторно отправляются только части без подтверждения.",
          "При создании приложения по ссылке повторно используется значок, найденный при анализе. При кратком сбое связи запрос повторяется один раз с тем же идентификатором, чтобы не запускать вторую сборку.",
          "Сведения о приложении и настройки публикации теперь проще найти. Ход сборки, результаты по платформам и ссылки на скачивание собраны вместе. На странице скачивания выделен подходящий для вашего устройства способ установки.",
          "Несколько быстрых нажатий запускают одно скачивание. Совместимые браузеры могут использовать пакет из кеша или продолжить прерванное скачивание.",
          "В разделе «Мои приложения» можно управлять несколькими приложениями сразу. Удаление с устройства очищает только местную историю. После проверки прав владельца можно удалить приложение навсегда. Общие ссылки перестанут работать, отменить удаление нельзя.",
          "На телефоне удобнее просматривать каталог, профили и отзывы. Значки и аватары расходуют меньше трафика. В каталоге и на страницах приложений значки отображаются одинаково. Можно использовать одноцветные значки.",
          "Изображения можно выбрать или перетащить в отзыв или ответ. Загрузка начинается сразу. Неопубликованные изображения хранятся 20 минут.",
          "У новых сборок для Android значки со скруглёнными углами, а клавиатура больше не закрывает нижние поля ввода. В приложениях для macOS исправили открытие некоторых страниц и ссылок на видео."
        ],
        "es": [
          "En las páginas grandes leemos primero el inicio. Si ves un análisis parcial, revisa el nombre y el icono y continúa. Puedes ajustar la configuración mientras esperas al sitio. Tus cambios se conservan cuando llegan los resultados.",
          "El progreso aparece al elegir el archivo HTML. Los archivos grandes se suben en partes en paralelo y el HTML se comprime en navegadores compatibles. Tras un corte, comprobamos el progreso y reenviamos solo las partes sin confirmar.",
          "Al crear una app desde una URL, reutilizamos el icono del análisis. Si la conexión falla brevemente, repetimos la solicitud una vez con el mismo identificador para evitar duplicados.",
          "Es más fácil encontrar los datos de la app y las opciones de publicación. El progreso, los resultados por plataforma y las descargas están juntos. La página de descarga destaca la opción de instalación para tu dispositivo.",
          "Varios toques rápidos inician una sola descarga. Los navegadores compatibles pueden reutilizar un paquete en caché o reanudar una descarga interrumpida.",
          "En Mis apps puedes gestionar varias a la vez. Quitar una app del dispositivo solo borra el historial local. Tras verificar la propiedad puedes eliminarla definitivamente. Los enlaces compartidos dejarán de funcionar y no podrás deshacer la eliminación.",
          "El mercado, los perfiles y los comentarios se leen mejor en el móvil. Los iconos y avatares consumen menos datos. El mercado y las fichas muestran los iconos de forma uniforme y aceptan iconos de un solo color.",
          "Puedes seleccionar o arrastrar imágenes a los comentarios y las respuestas. La subida empieza al seleccionarlas. Guardamos las imágenes sin publicar durante 20 minutos.",
          "Las nuevas apps de Android tienen iconos redondeados y el teclado ya no tapa los campos inferiores. En macOS corregimos fallos al abrir algunas páginas y enlaces de vídeo."
        ],
        "pt": [
          "Em páginas grandes, lemos o início primeiro. Se aparecer uma análise parcial, confira o nome e o ícone e prossiga. Você pode ajustar as configurações enquanto o site responde. Suas alterações serão mantidas quando os resultados chegarem.",
          "O progresso aparece assim que você escolhe o arquivo HTML. Arquivos grandes são enviados em partes simultâneas, e navegadores compatíveis compactam o HTML. Após uma interrupção, conferimos o progresso e reenviamos apenas as partes sem confirmação.",
          "Ao criar um app por URL, reutilizamos o ícone da análise. Se a conexão falhar por um instante, repetimos a solicitação uma vez com o mesmo identificador para evitar duplicações.",
          "Os dados do app e as opções de publicação estão mais visíveis. O progresso, os resultados de cada plataforma e os downloads ficam juntos. A página de download destaca a opção de instalação para seu dispositivo.",
          "Toques rápidos seguidos iniciam um único download. Navegadores compatíveis podem reutilizar um pacote em cache ou retomar um download interrompido.",
          "Em Meus apps, você pode gerenciar vários apps de uma vez. Remover do dispositivo limpa apenas o histórico local. Após verificar a propriedade, você pode excluir o app permanentemente. Os links compartilhados deixam de funcionar e a exclusão é irreversível.",
          "Ficou mais fácil consultar o mercado, os perfis e os comentários no celular. Ícones e avatares consomem menos dados. O mercado e as páginas dos apps exibem os ícones de forma consistente e aceitam ícones de uma só cor.",
          "Você pode selecionar ou arrastar imagens para comentários e respostas. O envio começa ao selecionar as imagens. Guardamos imagens não publicadas por 20 minutos.",
          "Os novos apps para Android usam ícones arredondados e o teclado já não cobre os campos inferiores. No macOS, corrigimos falhas ao abrir algumas páginas e links de vídeo."
        ],
        "fr": [
          "Pour les grandes pages, nous lisons d’abord le début. Si l’analyse est partielle, vérifiez le nom et l’icône puis continuez. Vous pouvez modifier les réglages pendant que le site répond. Vos changements seront conservés à l’arrivée des résultats.",
          "La progression s’affiche dès la sélection du fichier HTML. Les gros fichiers sont envoyés en plusieurs parties en parallèle. Les navigateurs compatibles compressent le HTML. Après une coupure, seules les parties non confirmées sont renvoyées.",
          "Lors de la création à partir d’une URL, nous réutilisons l’icône trouvée pendant l’analyse. En cas de brève coupure, la demande est relancée une fois avec le même identifiant pour éviter les doublons.",
          "Les informations de l’app et les options de publication sont plus visibles. La progression, les résultats par plateforme et les téléchargements sont regroupés. La page de téléchargement met en avant l’installation adaptée à votre appareil.",
          "Plusieurs appuis rapides lancent un seul téléchargement. Les navigateurs compatibles peuvent réutiliser un fichier en cache ou reprendre un téléchargement interrompu.",
          "Dans Mes apps, vous pouvez gérer plusieurs apps à la fois. Le retrait sur cet appareil efface uniquement l’historique local. Après vérification de vos droits, vous pouvez supprimer définitivement l’app. Les liens partagés ne fonctionneront plus et cette suppression est irréversible.",
          "Le catalogue, les profils et les avis sont plus lisibles sur mobile. Les icônes et avatars consomment moins de données. Les icônes s’affichent de la même façon dans le catalogue et sur les fiches. Les icônes unies sont acceptées.",
          "Vous pouvez sélectionner ou déposer des images dans les avis et les réponses. L’envoi commence dès la sélection. Les images non publiées sont conservées 20 minutes.",
          "Les nouvelles apps Android ont des icônes arrondies et le clavier ne masque plus les champs du bas. Sur macOS, nous avons corrigé les problèmes d’ouverture de certaines pages et de liens vidéo."
        ],
        "de": [
          "Bei großen Seiten lesen wir zuerst den Anfang. Bei einer Teilanalyse kannst du nach dem Prüfen von Name und Symbol fortfahren. Einstellungen, die du während der Wartezeit änderst, bleiben erhalten, wenn die Ergebnisse eintreffen.",
          "Der Fortschritt erscheint direkt nach Auswahl der HTML-Datei. Große Dateien werden in Teilen parallel hochgeladen. Unterstützte Browser komprimieren HTML. Nach einer Unterbrechung prüfen wir den Fortschritt und senden nur unbestätigte Teile erneut.",
          "Beim Erstellen per URL verwenden wir das Symbol aus der Analyse erneut. Bei einem kurzen Verbindungsfehler wiederholen wir die Anfrage einmal mit derselben Kennung, um doppelte Aufträge zu vermeiden.",
          "App-Details und Veröffentlichungsoptionen sind leichter zu finden. Fortschritt, Ergebnisse je Plattform und Downloads stehen jetzt zusammen. Die Downloadseite hebt die passende Installation für dein Gerät hervor.",
          "Mehrfaches schnelles Tippen startet nur einen Download. Unterstützte Browser können ein Paket aus dem Cache verwenden oder einen unterbrochenen Download fortsetzen.",
          "Unter „Meine Apps“ kannst du mehrere Apps gleichzeitig verwalten. Das Entfernen vom Gerät löscht nur den lokalen Verlauf. Nach Prüfung der Eigentümerschaft kannst du die App endgültig löschen. Damit werden auch geteilte Links ungültig. Das lässt sich nicht rückgängig machen.",
          "Markt, Profile und Feedback sind auf dem Smartphone übersichtlicher. Symbole und Avatare verbrauchen weniger Daten. Im Markt und auf Detailseiten werden Symbole einheitlich angezeigt. Auch einfarbige Symbole sind möglich.",
          "Bilder lassen sich für Beiträge und Antworten auswählen oder hineinziehen. Der Upload beginnt sofort. Unveröffentlichte Bilder werden 20 Minuten gespeichert.",
          "Neue Android-Apps haben abgerundete Symbole auf dem Startbildschirm. Die Tastatur verdeckt die unteren Eingabefelder nicht mehr. In macOS-Apps haben wir Fehler beim Öffnen einiger Seiten und Videolinks behoben."
        ]
      }
    },
    {
      "id": "2026-12-09-create-page-restored",
      "publishedAt": "2026-12-09T14:00:00Z",
      "title": {
        "en": "The create page is back, and uploads are bigger and faster",
        "zh": "创建页恢复熟悉的样子，上传更大更快",
        "ja": "作成画面を元のレイアウトに戻し、アップロードはより大きく速く",
        "ko": "생성 화면이 익숙한 모습으로 돌아왔고, 업로드는 더 크고 빠르게",
        "ar": "عادت صفحة الإنشاء إلى شكلها المألوف، والرفع أكبر وأسرع",
        "ru": "Страница создания вернулась к привычному виду, загрузка стала больше и быстрее",
        "es": "La página de creación vuelve a su forma habitual y las subidas son mayores y más rápidas",
        "pt": "A página de criação voltou ao formato de sempre, e os envios ficaram maiores e mais rápidos",
        "fr": "La page de création retrouve sa forme habituelle, les envois sont plus grands et plus rapides",
        "de": "Die Erstellungsseite ist zurück im gewohnten Look, Uploads sind größer und schneller"
      },
      "paragraphs": {
        "en": [
          "The create page is back to the layout you know: the big centred headline with the badge card, site analysis on the left and app configuration on the right in two equal columns. The form has all of its fields again — name, description, about, colour, icon, platform settings, link visibility (public by default) and tags.",
          "Once an app is generated the button becomes Finish creating; click it to return to a clean first screen without reloading the page.",
          "Site analysis is expanded by default.",
          "HTML apps: picking a file starts the analysis right away, a rejected upload keeps the file and says why under the picker, and a bundle without an icon tells you so instead of showing an empty picker.",
          "Uploads are bigger and faster: the limit is now 50 MB (it was 10 MB), an oversized file says so, and large files upload in chunks so the analysis and the build share a single transfer.",
          "One device can keep at most three HTML apps over 50 MB at a time; delete one to free a slot.",
          "Also fixed: returning visitors were sometimes sent back to the previous page by an old service worker cache, and on short screens the generate button could sit below the fold.",
          "This month's updates broke a number of things that used to work, because we were careless. Every one of them is fixed now — the site works as well as it did before, and better."
        ],
        "zh": [
          "创建页恢复成大家熟悉的样子：居中的大标题和徽章卡片，站点分析在左、应用配置在右，两栏等宽；表单也完整回来了——名称、描述、关于、颜色、图标、平台设置、链接可见性（默认公开）和标签。",
          "生成完成后按钮会变成「完成创建」，点一下就回到干净的首页，不用刷新页面。",
          "站点分析默认展开。",
          "HTML 应用：选好文件立即开始分析；上传失败会保留文件，并在选择框下方说明原因；包里没有图标时会直接告诉你，而不是显示一个空的选择框。",
          "上传更大更快：上限从 10 MB 提到 50 MB，超限会明确提示；大文件分片上传，分析和生成共用一次传输。",
          "同一设备最多同时保留 3 个超过 50 MB 的 HTML 应用，删掉一个就能再建。",
          "另外修好了：老访客有时会被旧版 Service Worker 的缓存带回上一个页面；矮窗口下「生成应用」按钮可能被挤到屏幕外。",
          "这个月的更新因为我们的疏忽，改坏了不少原本好用的功能。现在这些问题已经全部修复——它像以前一样好用，而且比以前更好用。"
        ],
        "ja": [
          "作成画面を familiar なレイアウトに戻しました。中央の大きな見出しとバッジカード、左にサイト分析、右にアプリ設定の 2 カラム等幅。フォームも元の項目がそろっています——名前、説明、概要、カラー、アイコン、プラットフォーム設定、リンク公開設定（既定は公開）、タグ。",
          "アプリを生成するとボタンが「作成を完了」に変わります。押すと再読み込みなしで最初の画面に戻ります。",
          "サイト分析は既定で展開されます。",
          "HTML アプリ：ファイルを選ぶとすぐに分析が始まり、アップロードが失敗した場合はファイルを保持したまま理由をピッカーの下に表示します。アイコンが含まれていない場合も、空のピッカーではなくその旨を表示します。",
          "アップロードはより大きく速く：上限は 10 MB から 50 MB に引き上げられ、サイズ超過は明確に表示されます。大きなファイルは分割して送信し、分析と生成で 1 回の転送を共有します。",
          "1 つのデバイスで 50 MB を超える HTML アプリを同時に保持できるのは 3 つまでです。1 つ削除すればまた作成できます。",
          "そのほか修正：古い Service Worker のキャッシュで以前のページに戻ってしまう問題、狭い画面で「生成」ボタンが画面外に出る問題。",
          "今月の更新では私たちの不注意で、以前は動いていた機能をいくつか壊してしまいました。すべて修正済みです——これまでと同じように使えて、しかも以前より良くなりました。"
        ],
        "ko": [
          "생성 화면이 익숙한 구성으로 돌아왔습니다. 가운데 큰 제목과 배지 카드, 왼쪽에 사이트 분석, 오른쪽에 앱 설정의 2단 동일 폭. 폼도 항목이 모두 돌아왔습니다 — 이름, 설명, 소개, 색상, 아이콘, 플랫폼 설정, 링크 공개 설정(기본값 공개), 태그.",
          "앱을 생성하면 버튼이 '생성 완료'로 바뀝니다. 누르면 새로고침 없이 깨끗한 첫 화면으로 돌아갑니다.",
          "사이트 분석은 기본으로 펼쳐집니다.",
          "HTML 앱: 파일을 고르면 바로 분석이 시작되고, 업로드가 실패하면 파일을 유지한 채 선택창 아래에 이유를 알려 줍니다. 아이콘이 없는 번들도 빈 선택창 대신 그 사실을 알려 줍니다.",
          "업로드가 더 크고 빨라졌습니다: 한도가 10 MB에서 50 MB로 올라갔고, 초과 시 명확히 알려 줍니다. 큰 파일은 나눠서 올려 분석과 생성이 한 번의 전송을 공유합니다.",
          "한 기기에서 50 MB를 넘는 HTML 앱은 동시에 최대 3개까지 보관할 수 있고, 하나를 지우면 다시 만들 수 있습니다.",
          "그 밖에 수정: 예전 Service Worker 캐시 때문에 이전 페이지로 돌아가던 문제, 좁은 화면에서 '생성' 버튼이 화면 밖으로 밀리던 문제.",
          "이번 달 업데이트에서 우리의 부주의로 이전에 잘 동작하던 기능 몇 가지가 망가졌습니다. 이제 모두 고쳤습니다 — 예전만큼 잘 동작하고, 그보다 더 좋아졌습니다."
        ],
        "ar": [
          "عادت صفحة الإنشاء إلى التخطيط الذي تعرفه: العنوان الكبير في الوسط مع بطاقة الشارة، تحليل الموقع على اليسار وإعدادات التطبيق على اليمين في عمودين متساويين. وعاد النموذج بكامل حقوله — الاسم والوصف والنبذة واللون والأيقونة وإعدادات المنصات وخصوصية الرابط (عام افتراضيًا) والوسوم.",
          "بعد توليد التطبيق يتحول الزر إلى «إنهاء الإنشاء»؛ اضغطه للعودة إلى شاشة أولى نظيفة دون إعادة تحميل الصفحة.",
          "تحليل الموقع موسّع افتراضيًا.",
          "تطبيقات HTML: اختيار الملف يبدأ التحليل فورًا، والرفع المرفوض يحتفظ بالملف ويشرح السبب أسفل منتقي الملفات، والحزمة بلا أيقونة تخبرك بذلك بدل إظهار منتقي فارغ.",
          "الرفع أكبر وأسرع: الحد الآن 50 ميغابايت (كان 10)، والملف الأكبر من الحد يُذكر بوضوح، والملفات الكبيرة تُرفع على أجزاء بحيث يتشارك التحليل والتوليد عملية نقل واحدة.",
          "يمكن للجهاز الواحد الاحتفاظ بثلاثة تطبيقات HTML يتجاوز حجمها 50 ميغابايت كحد أقصى في الوقت نفسه؛ احذف واحدًا لتحرير مكان.",
          "إصلاحات أخرى: كان بعض الزوار العائدين يُعادون إلى الصفحة السابقة بسبب ذاكرة Service Worker قديمة، وفي الشاشات القصيرة كان زر «توليد التطبيق» يخرج عن الشاشة.",
          "تحديثات هذا الشهر كسرت عددًا من الأشياء التي كانت تعمل، بسبب إهمالنا. تم إصلاحها كلها الآن — الموقع يعمل كما كان من قبل، وأفضل."
        ],
        "ru": [
          "Страница создания вернулась к привычной вёрстке: крупный заголовок по центру и карточка с бейджем, анализ сайта слева, настройки приложения справа — две равные колонки. В форме снова все поля: название, описание, раздел «О приложении», цвет, значок, настройки платформ, видимость ссылки (по умолчанию публичная) и теги.",
          "После генерации приложения кнопка превращается в «Завершить создание»: нажмите её, чтобы вернуться к чистому первому экрану без перезагрузки страницы.",
          "Анализ сайта по умолчанию развёрнут.",
          "HTML-приложения: выбор файла сразу запускает анализ, отклонённая загрузка сохраняет файл и объясняет причину под полем выбора, а сборка без значка сообщает об этом вместо пустого поля.",
          "Загрузка стала больше и быстрее: лимит увеличен с 10 МБ до 50 МБ, превышение лимита объясняется, а большие файлы загружаются частями — анализ и сборка используют одну передачу.",
          "Одно устройство может хранить не более трёх HTML-приложений размером более 50 МБ одновременно; удалите одно, чтобы освободить место.",
          "Ещё исправлено: старый кэш Service Worker иногда возвращал посетителей на предыдущую страницу, а на невысоких экранах кнопка «Создать приложение» могла оказаться за пределами экрана.",
          "В этом месяце наши обновления из-за невнимательности сломали несколько вещей, которые раньше работали. Сейчас всё исправлено — сайт работает как раньше, только лучше."
        ],
        "es": [
          "La página de creación vuelve al diseño que conoces: el gran titular centrado con la tarjeta de la insignia, el análisis del sitio a la izquierda y la configuración de la app a la derecha en dos columnas iguales. El formulario vuelve a tener todos sus campos: nombre, descripción, acerca de, color, icono, ajustes de plataforma, visibilidad del enlace (pública por defecto) y etiquetas.",
          "Cuando se genera una app, el botón pasa a «Terminar creación»: púlsalo para volver a una primera pantalla limpia sin recargar la página.",
          "El análisis del sitio aparece desplegado por defecto.",
          "Apps HTML: al elegir un archivo empieza el análisis al instante, una subida rechazada conserva el archivo y explica el motivo bajo el selector, y un paquete sin icono te lo dice en lugar de mostrar un selector vacío.",
          "Las subidas son mayores y más rápidas: el límite ahora es de 50 MB (antes 10 MB), un archivo demasiado grande lo indica claramente, y los archivos grandes se suben por partes para que el análisis y la generación compartan una sola transferencia.",
          "Un dispositivo puede conservar como máximo tres apps HTML de más de 50 MB a la vez; borra una para liberar un hueco.",
          "Además se corrigió: una caché antigua del Service Worker devolvía a algunos visitantes a la página anterior, y en pantallas bajas el botón «Generar app» podía quedar fuera de la vista.",
          "Las actualizaciones de este mes rompieron varias cosas que antes funcionaban, por descuido nuestro. Ya están todas arregladas: el sitio funciona tan bien como antes, y mejor."
        ],
        "pt": [
          "A página de criação voltou ao layout que você conhece: o grande título centralizado com o cartão do selo, a análise do site à esquerda e a configuração do app à direita em duas colunas iguais. O formulário voltou a ter todos os campos: nome, descrição, sobre, cor, ícone, configurações de plataforma, visibilidade do link (pública por padrão) e tags.",
          "Depois que um app é gerado, o botão vira «Concluir criação»: clique nele para voltar a uma primeira tela limpa sem recarregar a página.",
          "A análise do site aparece expandida por padrão.",
          "Apps HTML: escolher um arquivo inicia a análise na hora, um envio recusado mantém o arquivo e explica o motivo abaixo do seletor, e um pacote sem ícone avisa isso em vez de mostrar um seletor vazio.",
          "Os envios ficaram maiores e mais rápidos: o limite agora é de 50 MB (antes 10 MB), um arquivo acima do limite é avisado com clareza, e arquivos grandes são enviados em partes para que a análise e a geração compartilhem uma única transferência.",
          "Um dispositivo pode manter no máximo três apps HTML acima de 50 MB ao mesmo tempo; exclua um para liberar espaço.",
          "Também corrigido: um cache antigo do Service Worker devolvia alguns visitantes à página anterior, e em telas baixas o botão «Gerar app» podia ficar fora da tela.",
          "As atualizações deste mês quebraram várias coisas que antes funcionavam, por descuido nosso. Todas já foram corrigidas — o site funciona tão bem quanto antes, e melhor."
        ],
        "fr": [
          "La page de création retrouve la mise en page que vous connaissez : le grand titre centré avec la carte du badge, l'analyse du site à gauche et la configuration de l'application à droite, en deux colonnes égales. Le formulaire retrouve tous ses champs : nom, description, à propos, couleur, icône, réglages des plateformes, visibilité du lien (publique par défaut) et tags.",
          "Une fois l'application générée, le bouton devient « Terminer la création » : cliquez dessus pour revenir à un premier écran propre sans recharger la page.",
          "L'analyse du site est dépliée par défaut.",
          "Applications HTML : choisir un fichier lance l'analyse immédiatement, un envoi refusé conserve le fichier et explique pourquoi sous le sélecteur, et un paquet sans icône vous le dit au lieu d'afficher un sélecteur vide.",
          "Les envois sont plus grands et plus rapides : la limite passe de 10 Mo à 50 Mo, un fichier trop volumineux est signalé clairement, et les gros fichiers sont envoyés par morceaux afin que l'analyse et la génération partagent un seul transfert.",
          "Un appareil peut conserver au plus trois applications HTML de plus de 50 Mo en même temps ; supprimez-en une pour libérer une place.",
          "Également corrigé : un ancien cache du Service Worker renvoyait certains visiteurs sur la page précédente, et sur les écrans peu hauts le bouton « Générer l'application » pouvait sortir de l'écran.",
          "Les mises à jour de ce mois ont cassé plusieurs choses qui fonctionnaient, par négligence de notre part. Tout est réparé maintenant — le site fonctionne aussi bien qu'avant, et mieux."
        ],
        "de": [
          "Die Erstellungsseite ist zurück im gewohnten Layout: die große zentrierte Überschrift mit der Badge-Karte, die Website-Analyse links und die App-Konfiguration rechts in zwei gleich breiten Spalten. Das Formular hat wieder alle Felder: Name, Beschreibung, Über, Farbe, Symbol, Plattform-Einstellungen, Link-Sichtbarkeit (standardmäßig öffentlich) und Tags.",
          "Sobald eine App erstellt ist, wird der Button zu „Erstellung abschließen“: Ein Klick bringt Sie ohne Neuladen zurück zu einem sauberen Startbildschirm.",
          "Die Website-Analyse ist standardmäßig aufgeklappt.",
          "HTML-Apps: Beim Auswählen einer Datei startet die Analyse sofort, eine abgelehnte Datei bleibt ausgewählt und der Grund steht unter dem Auswahlfeld, und ein Paket ohne Symbol sagt das, statt ein leeres Auswahlfeld zu zeigen.",
          "Uploads sind größer und schneller: das Limit steigt von 10 MB auf 50 MB, zu große Dateien werden klar gemeldet, und große Dateien werden in Teilen hochgeladen, sodass Analyse und Erstellung eine einzige Übertragung teilen.",
          "Ein Gerät kann höchstens drei HTML-Apps über 50 MB gleichzeitig behalten; löschen Sie eine, um wieder Platz zu schaffen.",
          "Außerdem behoben: Ein alter Service-Worker-Cache schickte wiederkehrende Besucher manchmal auf die vorherige Seite zurück, und auf niedrigen Bildschirmen konnte der Button „App erstellen“ unterhalb des sichtbaren Bereichs liegen.",
          "Die Updates dieses Monats haben aus Unachtsamkeit einiges kaputt gemacht, das vorher funktionierte. Alles ist jetzt behoben — die Seite funktioniert so gut wie zuvor, und besser."
        ]
      }
    },
    {
      "id": "2026-12-07-workspace-and-cloud",
      "publishedAt": "2026-12-07T12:30:00Z",
      "title": {
        "en": "A new workspace, in-place updates and managed apps",
        "zh": "工作台改版、应用可原地更新，云管理上线",
        "ja": "ワークスペース刷新、アプリの内包更新、マネージドアプリ",
        "ko": "새 작업 공간, 앱 제자리 업데이트, 관리형 앱",
        "ar": "مساحة عمل جديدة وتحديثات في المكان وتطبيقات مُدارة",
        "ru": "Новое рабочее пространство, обновления на месте и управляемые приложения",
        "es": "Nuevo espacio de trabajo, actualizaciones en el sitio y apps gestionadas",
        "pt": "Novo espaço de trabalho, atualizações no lugar e apps gerenciados",
        "fr": "Nouvel espace de travail, mises à jour sur place et apps gérées",
        "de": "Neuer Arbeitsbereich, Updates an Ort und Stelle und verwaltete Apps"
      },
      "paragraphs": {
        "en": [
          "WebToApp has its own address now: /WebToApp/, and old links that carried a page or a search still redirect. Every section is its own page — create, My apps, market, feedback and profiles — so back, forward and shared links all work.",
          "Creating is simpler: name, icon and generate come first, an app stays link-only until you publish it, and the download page recommends the installer for the device you are on.",
          "You can update an existing app in place: the download link, Android package, signing identity and market listing all stay the same, and the result tells you exactly what changed.",
          "The feedback board is open to everyone with no account: tagged posts, images, likes and replies.",
          "Dark mode arrived with an Appearance menu for System, Light or Dark. Your choice is remembered and shared with generated download pages.",
          "Profiles and My apps are now card pages with visit, download and rating totals, and unnamed creators get a number so you can tell two apart.",
          "Uploaded icons now fill the whole square instead of shrinking to a dot. Apps built earlier need one rebuild to pick this up.",
          "Optional managed apps: versioned builds, staged and targeted updates, activation codes, scheduled notices, and background notifications on Android, Windows and Linux.",
          "Under the hood: a build survives a reload or a dropped connection, the whole site shares one type and spacing scale, updates reach returning visitors at once, and the service runs on a new server."
        ],
        "zh": [
          "WebToApp 现在有自己的地址：/WebToApp/，带页面或搜索参数的旧链接仍会跳转。每个板块都是独立页面——创建、我的应用、市场、反馈和主页——浏览器前进后退和分享链接都能用。",
          "创建更简单：名称、图标和生成按钮排在最前；应用默认只有链接，你愿意再公开；下载页会推荐当前设备能装的安装包。",
          "可以原地更新已有应用：下载链接、Android 包名、签名身份和市场条目都保持不变，结果面板会明确告诉你这次改了什么。",
          "反馈区对所有人开放，不需要账号：带标签的帖子、图片、点赞和回复。",
          "暗色模式上线，外观菜单可选跟随系统、浅色或深色。你的选择会被记住，并同步到生成的下载页。",
          "创作者主页和「我的应用」现在是卡片页面，带访问量、下载量和评分；没有昵称的创作者会显示编号，方便区分。",
          "上传的图标现在会铺满整个方块，不再缩成中间的一个点。此前生成的应用需要重新生成一次才会生效。",
          "可选的云管理：保留各版本构建、分阶段和定向更新、激活码、定时公告，以及 Android、Windows、Linux 上的后台通知。",
          "底层改进：生成过程遇到刷新或断网也能接着跑，全站统一了字号和间距规范，更新会立刻到达老访客，服务也已迁到新服务器。"
        ],
        "ja": [
          "WebToApp に専用のアドレスができました：/WebToApp/。ページや検索パラメーター付きの古いリンクは引き続き転送され、各セクションは独立したページ（作成・マイアプリ・マーケット・フィードバック・プロフィール）になったので、戻る・進む・共有リンクがすべて使えます。",
          "作成がシンプルになりました：名前・アイコン・生成ボタンが先に来ます。アプリは公開するまでリンクのみで、ダウンロードページは現在の端末に合うインストーラーを推奨します。",
          "既存アプリをその場で更新できます：ダウンロードリンク、Android パッケージ、署名、マーケット掲載はそのまま維持され、結果に何が変わったかが明示されます。",
          "フィードバックボードはアカウント不要で誰でも使えます：タグ付きの投稿、画像、いいね、返信。",
          "ダークモードが追加され、外観メニューでシステム・ライト・ダークを選べます。選択は記憶され、生成されたダウンロードページにも反映されます。",
          "プロフィールとマイアプリはカード形式のページになり、アクセス数・ダウンロード数・評価を表示します。名前のない作成者には番号が付くので見分けられます。",
          "アップロードしたアイコンは正方形いっぱいに表示され、中央の小さな点にはなりません。既に作成したアプリは再生成すると反映されます。",
          "オプションのマネージドアプリ：バージョンごとのビルド、段階的・対象指定の更新、アクティベーションコード、予約お知らせ、Android・Windows・Linux のバックグラウンド通知。",
          "内部改善：再読み込みや接続切断でもビルドは継続し、サイト全体で文字サイズと余白の基準を統一、更新は再訪者にすぐ届き、サービスは新しいサーバーで稼働しています。"
        ],
        "ko": [
          "WebToApp에 전용 주소가 생겼습니다: /WebToApp/. 페이지나 검색 조건이 붙은 예전 링크는 계속 리다이렉트되고, 각 섹션이 독립된 페이지(만들기, 내 앱, 마켓, 피드백, 프로필)가 되어 뒤로 가기, 앞으로 가기, 링크 공유가 모두 동작합니다.",
          "만들기가 간단해졌습니다: 이름, 아이콘, 생성 버튼이 먼저 나오고, 앱은 공개하기 전까지 링크로만 유지되며, 다운로드 페이지는 지금 기기에 맞는 설치 파일을 추천합니다.",
          "기존 앱을 제자리에서 업데이트할 수 있습니다: 다운로드 링크, Android 패키지, 서명, 마켓 등록은 그대로 유지되고, 결과 화면이 무엇이 바뀌었는지 알려 줍니다.",
          "피드백 게시판은 계정 없이 누구나 쓸 수 있습니다: 태그가 붙은 글, 이미지, 좋아요, 답글.",
          "다크 모드가 추가되었고, 화면 모드 메뉴에서 시스템, 라이트, 다크를 고를 수 있습니다. 선택은 기억되며 생성된 다운로드 페이지에도 적용됩니다.",
          "프로필과 내 앱이 카드 페이지로 바뀌어 방문 수, 다운로드 수, 평점을 보여 줍니다. 이름 없는 제작자는 번호로 표시되어 구분할 수 있습니다.",
          "업로드한 아이콘이 이제 정사각형을 가득 채우고, 가운데의 작은 점으로 줄어들지 않습니다. 이전에 만든 앱은 다시 생성해야 반영됩니다.",
          "선택형 관리 앱: 버전별 빌드, 단계적·대상 지정 업데이트, 활성화 코드, 예약 공지, Android·Windows·Linux 백그라운드 알림.",
          "내부 개선: 새로고침이나 연결 끊김에도 빌드가 이어지고, 사이트 전체가 하나의 글자·여백 기준을 쓰며, 업데이트가 재방문자에게 바로 전달되고, 서비스는 새 서버에서 운영됩니다."
        ],
        "ar": [
          "أصبح لـ WebToApp عنوان خاص: /WebToApp/، والروابط القديمة التي تحمل صفحة أو بحثًا ما زالت تُحوَّل. كل قسم صار صفحة مستقلة — الإنشاء وتطبيقاتي والسوق والملاحظات والملفات الشخصية — فالأزرار رجوع وتقدم والروابط المشتركة تعمل جميعها.",
          "الإنشاء أبسط: الاسم والأيقونة وزر الإنشاء في المقدمة، ويبقى التطبيق برابط فقط حتى تنشره، وصفحة التنزيل تقترح الحزمة المناسبة لجهازك الحالي.",
          "يمكنك تحديث تطبيق قائم في مكانه: رابط التنزيل وحزمة Android والتوقيع وقائمة السوق تبقى كما هي، والنتيجة تخبرك بما تغيّر بالضبط.",
          "لوحة الملاحظات مفتوحة للجميع بلا حساب: منشورات بوسوم وصور وإعجابات وردود.",
          "وصل الوضع الداكن مع قائمة المظهر للاختيار بين حسب النظام وفاتح وداكن. يُحفظ اختيارك ويُطبَّق على صفحات التنزيل المُنشأة.",
          "الملفات الشخصية وتطبيقاتي صارت صفحات بطاقات تعرض الزيارات والتنزيلات والتقييم، وصاحب التطبيق بلا اسم يحصل على رقم لتميّزه عن غيره.",
          "الأيقونات المرفوعة تملأ المربع كاملًا الآن بدل أن تنكمش إلى نقطة في الوسط. التطبيقات المُنشأة سابقًا تحتاج إعادة بناء مرة واحدة.",
          "تطبيقات مُدارة اختيارية: إصدارات بناء محفوظة، تحديثات مرحلية وموجهة، رموز تفعيل، إعلانات مجدولة، وإشعارات خلفية على Android وWindows وLinux.",
          "تحسينات داخلية: البناء يكمل بعد إعادة التحميل أو انقطاع الاتصال، الموقع كله يستخدم مقياسًا موحدًا للأحجام والمسافات، التحديثات تصل للزوار العائدين فورًا، والخدمة تعمل على خادم جديد."
        ],
        "ru": [
          "У WebToApp теперь свой адрес: /WebToApp/, а старые ссылки с указанием страницы или поиском по-прежнему перенаправляются. Каждый раздел стал отдельной страницей — создание, «Мои приложения», рынок, отзывы и профили, — поэтому работают «назад», «вперёд» и общие ссылки.",
          "Создавать стало проще: имя, значок и кнопка создания идут первыми, приложение остаётся доступным только по ссылке, пока вы его не опубликуете, а страница загрузки предлагает установщик для вашего устройства.",
          "Приложение можно обновить на месте: ссылка на скачивание, пакет Android, подпись и карточка на рынке сохраняются, а результат точно сообщает, что изменилось.",
          "Доска отзывов открыта для всех без аккаунта: посты с тегами, изображения, отметки «нравится» и ответы.",
          "Появился тёмный режим и меню «Оформление» с вариантами «Как в системе», «Светлое» и «Тёмное». Выбор запоминается и применяется к созданным страницам загрузки.",
          "Профили и «Мои приложения» теперь страницы с карточками, где видны просмотры, скачивания и рейтинг, а у авторов без имени показывается номер, чтобы их можно было различить.",
          "Загруженные значки теперь заполняют весь квадрат, а не сжимаются в точку в центре. Ранее созданные приложения нужно пересобрать один раз.",
          "Управляемые приложения по желанию: сборки с версиями, поэтапные и адресные обновления, коды активации, отложенные объявления и фоновые уведомления на Android, Windows и Linux.",
          "Под капотом: сборка переживает перезагрузку страницы и обрыв связи, весь сайт переведён на единую шкалу размеров и отступов, обновления сразу доходят до вернувшихся посетителей, а сервис работает на новом сервере."
        ],
        "es": [
          "WebToApp ya tiene su propia dirección: /WebToApp/, y los enlaces antiguos que llevaban una página o una búsqueda siguen redirigiendo. Cada sección es ahora una página propia —crear, Mis apps, mercado, comentarios y perfiles—, así que funcionan atrás, adelante y los enlaces compartidos.",
          "Crear es más sencillo: el nombre, el icono y el botón de generar van primero, la app queda solo con enlace hasta que la publiques, y la página de descarga recomienda el instalador para el dispositivo que usas.",
          "Puedes actualizar una app existente en su sitio: el enlace de descarga, el paquete Android, la firma y la ficha del mercado se mantienen, y el resultado te dice exactamente qué cambió.",
          "El tablón de comentarios está abierto a todos sin cuenta: publicaciones con etiqueta, imágenes, Me gusta y respuestas.",
          "Llegó el modo oscuro con un menú de Apariencia para Sistema, Claro u Oscuro. Tu elección se recuerda y se aplica a las páginas de descarga generadas.",
          "Los perfiles y Mis apps son ahora páginas de tarjetas con visitas, descargas y valoración, y los creadores sin nombre reciben un número para poder distinguirlos.",
          "Los iconos subidos ahora llenan todo el cuadrado en lugar de encogerse a un punto en el centro. Las apps creadas antes necesitan reconstruirse una vez.",
          "Apps gestionadas opcionales: compilaciones con versión, actualizaciones graduales y dirigidas, códigos de activación, avisos programados y notificaciones en segundo plano en Android, Windows y Linux.",
          "Entre bastidores: una compilación sobrevive a una recarga o a un corte de conexión, todo el sitio usa una misma escala de tamaños y espaciados, las actualizaciones llegan al instante a quienes vuelven, y el servicio funciona en un servidor nuevo."
        ],
        "pt": [
          "O WebToApp agora tem endereço próprio: /WebToApp/, e os links antigos que levavam uma página ou uma busca continuam redirecionando. Cada seção virou uma página própria — criar, Meus apps, mercado, comentários e perfis —, então voltar, avançar e links compartilhados funcionam.",
          "Criar ficou mais simples: nome, ícone e botão de gerar vêm primeiro, o app fica só com link até você publicar, e a página de download recomenda o instalador para o aparelho que você está usando.",
          "Você pode atualizar um app existente no lugar: o link de download, o pacote Android, a assinatura e a listagem no mercado continuam os mesmos, e o resultado diz exatamente o que mudou.",
          "O mural de comentários está aberto a todos, sem conta: publicações com tag, imagens, curtidas e respostas.",
          "O modo escuro chegou com um menu de Aparência para Sistema, Claro ou Escuro. Sua escolha fica salva e vale também para as páginas de download geradas.",
          "Perfis e Meus apps agora são páginas de cartões com visitas, downloads e avaliação, e criadores sem nome recebem um número para você diferenciar uns dos outros.",
          "Ícones enviados agora preenchem o quadrado inteiro em vez de encolher para um ponto no meio. Apps criados antes precisam de uma nova geração.",
          "Apps gerenciados opcionais: builds com versão, atualizações graduais e direcionadas, códigos de ativação, avisos agendados e notificações em segundo plano no Android, Windows e Linux.",
          "Nos bastidores: um build sobrevive a uma recarga ou queda de conexão, o site inteiro usa uma mesma escala de tamanhos e espaçamentos, as atualizações chegam na hora a quem volta, e o serviço roda em um servidor novo."
        ],
        "fr": [
          "WebToApp a désormais sa propre adresse : /WebToApp/, et les anciens liens qui portaient une page ou une recherche redirigent toujours. Chaque section est une page à part — création, Mes apps, marché, retours et profils —, donc précédent, suivant et liens partagés fonctionnent tous.",
          "Créer est plus simple : le nom, l'icône et le bouton de génération passent en premier, l'app reste en lien seul tant que vous ne la publiez pas, et la page de téléchargement recommande l'installateur pour l'appareil que vous utilisez.",
          "Vous pouvez mettre à jour une app existante sur place : le lien de téléchargement, le paquet Android, la signature et la fiche du marché restent identiques, et le résultat vous dit exactement ce qui a changé.",
          "Le tableau de retours est ouvert à tous sans compte : publications avec étiquette, images, mentions J'aime et réponses.",
          "Le mode sombre est arrivé avec un menu Apparence pour Système, Clair ou Sombre. Votre choix est mémorisé et s'applique aux pages de téléchargement générées.",
          "Les profils et Mes apps sont maintenant des pages de cartes avec visites, téléchargements et note, et les créateurs sans nom reçoivent un numéro pour les distinguer.",
          "Les icônes envoyées remplissent maintenant tout le carré au lieu de se réduire à un point au centre. Les apps créées auparavant doivent être régénérées une fois.",
          "Apps gérées en option : builds versionnés, mises à jour progressives et ciblées, codes d'activation, annonces programmées et notifications en arrière-plan sur Android, Windows et Linux.",
          "En coulisses : un build survit à un rechargement ou à une coupure, tout le site partage une même échelle de tailles et d'espacements, les mises à jour arrivent immédiatement chez les visiteurs de retour, et le service tourne sur un nouveau serveur."
        ],
        "de": [
          "WebToApp hat jetzt eine eigene Adresse: /WebToApp/, und alte Links mit Seite oder Suche leiten weiterhin weiter. Jeder Bereich ist jetzt eine eigene Seite — Erstellen, Meine Apps, Markt, Feedback und Profile —, sodass Zurück, Vorwärts und geteilte Links funktionieren.",
          "Erstellen ist einfacher: Name, Symbol und Erstellen-Knopf stehen vorn, eine App bleibt nur per Link erreichbar, bis du sie veröffentlichst, und die Download-Seite empfiehlt den Installer für dein aktuelles Gerät.",
          "Du kannst eine bestehende App direkt aktualisieren: Download-Link, Android-Paket, Signatur und Markteintrag bleiben gleich, und das Ergebnis sagt dir genau, was sich geändert hat.",
          "Das Feedback-Brett steht allen ohne Konto offen: Beiträge mit Schlagwort, Bilder, Likes und Antworten.",
          "Der Dark Mode ist da, mit einem Menü Darstellung für System, Hell oder Dunkel. Deine Wahl bleibt gespeichert und gilt auch für generierte Download-Seiten.",
          "Profile und Meine Apps sind jetzt Kartenseiten mit Aufrufen, Downloads und Bewertung, und Ersteller ohne Namen bekommen eine Nummer, damit man sie unterscheiden kann.",
          "Hochgeladene Symbole füllen jetzt das ganze Quadrat, statt zu einem Punkt in der Mitte zu schrumpfen. Früher erstellte Apps müssen einmal neu gebaut werden.",
          "Optionale verwaltete Apps: versionierte Builds, gestaffelte und gezielte Updates, Aktivierungscodes, geplante Hinweise und Hintergrund-Benachrichtigungen unter Android, Windows und Linux.",
          "Unter der Haube: Ein Build übersteht ein Neuladen oder einen Verbindungsabbruch, die ganze Website nutzt eine gemeinsame Größen- und Abstands-Skala, Updates erreichen wiederkehrende Besucher sofort, und der Dienst läuft auf einem neuen Server."
        ]
      }
    },
    {
      "id": "2026-11-18-anti-abuse",
      "publishedAt": "2026-11-18T01:30:00Z",
      "title": {
        "en": "Staying fast and free: new anti-abuse defenses",
        "zh": "更快更稳的免费服务：反滥用加固上线",
        "ja": "速さと無料を守る：不正利用対策を強化",
        "ko": "빠르고 무료로 유지: 악용 방지 강화",
        "ar": "أسرع ومجاني دائماً: دفاعات جديدة ضد إساءة الاستخدام",
        "ru": "Быстро и бесплатно: новая защита от злоупотреблений",
        "es": "Rápido y gratis: nuevas defensas contra el abuso",
        "pt": "Rápido e grátis: novas defesas contra abuso",
        "fr": "Rapide et gratuit : nouvelles défenses anti-abus",
        "de": "Schnell und kostenlos: neue Schutzmaßnahmen gegen Missbrauch"
      },
      "paragraphs": {
        "en": [
          "WebToApp stays free with no accounts and no captchas. To keep it that way under abuse, we added defenses that cost attackers — not you.",
          "Builds now carry an invisible proof-of-work: your browser solves a tiny puzzle in the background before submitting. Normal use feels the same; mass automated abuse becomes expensive.",
          "The puzzle gets harder only when the service is under load, so real users are barely affected while attackers are slowed down.",
          "Fair-use budgets now cap total builds per hour, per IP per day, and per website per day — so a flood of junk can't crowd out real creators.",
          "Every build tool now has a time limit, and the service is fenced at the system level. One stuck job can no longer slow everyone else down."
        ],
        "zh": [
          "WebToApp 继续免费、无账号、无验证码。为了在滥用之下守住这一点，我们加了让攻击者付出代价、而不是让你付出代价的防护。",
          "生成现在带一道隐形工作量证明：浏览器在提交前于后台解一道小题。正常使用几乎无感，批量自动化滥用则变得昂贵。",
          "只有在服务承压时题目才会变难，真实用户几乎不受影响，攻击者却被拖慢。",
          "新增公平使用额度：每小时总生成数、每 IP 每日、每个网址每日都有上限，垃圾洪流挤不掉真实创作者。",
          "每个构建工具都有了时限，服务也在系统层面加了围栏。一个卡住的任务不再拖慢所有人。"
        ],
        "ja": [
          "WebToApp はアカウント不要・CAPTCHA なしの無料を続けます。不正利用の下でもそれを守るため、あなたではなく攻撃者にコストを負わせる防御を追加しました。",
          "生成には見えないプルーフ・オブ・ワークが付きます。ブラウザが送信前にバックグラウンドで小さなパズルを解きます。通常利用はほぼ変わらず、大量の自動滥用は高コストになります。",
          "パズルはサービスが高負荷のときだけ難しくなるので、実ユーザーはほぼ影響を受けず、攻撃者は遅くなります。",
          "公正利用の上限を追加：毎時の総生成数、IP あたり毎日、サイトあたり毎日。ジャンクの洪水が本物のクリエイターを押し出せなくなります。",
          "すべてのビルドツールに時間制限が付き、サービスはシステムレベルで隔離されました。一つの停止したジョブが全体を遅くすることはもうありません。"
        ],
        "ko": [
          "WebToApp는 계정 없이, 캡차 없이 무료로 유지됩니다. 악용 속에서도 이를 지키기 위해, 여러분이 아닌 공격자에게 비용을 부과하는 방어를 추가했습니다.",
          "이제 생성에는 보이지 않는 작업 증명이 붙습니다. 브라우저가 제출 전 백그라운드에서 작은 퍼즐을 풉니다. 일반 사용은 거의 그대로이고, 대량 자동 악용은 비싸집니다.",
          "퍼즐은 서비스에 부하가 걸릴 때만 어려워지므로, 실제 사용자는 거의 영향이 없고 공격자는 느려집니다.",
          "공정 사용 한도를 추가했습니다: 시간당 총 생성 수, IP당 일일, 웹사이트당 일일. 쓰레기 홍수가 진짜 창작자를 밀어내지 못합니다.",
          "모든 빌드 도구에 시간 제한이 붙었고, 서비스는 시스템 수준에서 격리되었습니다. 멈춘 작업 하나가 모두를 느리게 하지 못합니다."
        ],
        "ar": [
          "يبقى WebToApp مجانياً بلا حسابات وبلا رموز تحقق. وللحفاظ على ذلك تحت إساءة الاستخدام، أضفنا دفاعات تُكلّف المهاجمين — لا أنت.",
          "تحمل عمليات الإنشاء الآن إثبات عمل غير مرئي: يحل متصفحك لغزاً صغيراً في الخلفية قبل الإرسال. الاستخدام العادي يبدو كما هو، بينما تصبح الإساءة الآلية الجماعية مكلفة.",
          "يصعب اللغز فقط عندما يكون الخدمة تحت الضغط، فلا يتأثر المستخدمون الحقيقيون إلا قليلاً بينما يتباطأ المهاجمون.",
          "أضفنا حدود استخدام عادل: إجمالي الإنشاءات في الساعة، ولكل IP يومياً، ولكل موقع يومياً — فلا يزاحم فيضان المحتوى غير المرغوب المبدعين الحقيقيين.",
          "أصبح لكل أداة بناء حد زمني، وتم تسييج الخدمة على مستوى النظام. لم تعد مهمة واحدة عالقة تبطئ الجميع."
        ],
        "ru": [
          "WebToApp остаётся бесплатным, без аккаунтов и без капч. Чтобы сохранить это при злоупотреблениях, мы добавили защиту, которая стоит дорого атакующим — а не вам.",
          "Теперь каждая сборка несёт невидимое доказательство работы: браузер решает маленькую головоломку в фоне перед отправкой. Обычное использование почти не меняется, а массовые автоматические злоупотребления становятся дорогими.",
          "Головоломка усложняется только когда сервис под нагрузкой, поэтому реальные пользователи почти не затронуты, а атакующие замедляются.",
          "Добавлены лимиты честного использования: всего сборок в час, на IP в день и на сайт в день — поток мусора не вытеснит настоящих авторов.",
          "У каждого инструмента сборки теперь есть лимит времени, а сервис ограждён на уровне системы. Одна зависшая задача больше не замедляет всех."
        ],
        "es": [
          "WebToApp sigue gratis, sin cuentas y sin captchas. Para mantenerlo así bajo abuso, añadimos defensas que cuestan a los atacantes — no a ti.",
          "Las generaciones llevan ahora una prueba de trabajo invisible: tu navegador resuelve un pequeño puzzle en segundo plano antes de enviar. El uso normal se siente igual; el abuso automatizado masivo se vuelve caro.",
          "El puzzle solo se vuelve más difícil cuando el servicio está bajo carga, así que los usuarios reales apenas se ven afectados mientras los atacantes se ralentizan.",
          "Añadimos límites de uso justo: generaciones totales por hora, por IP al día y por sitio web al día — una avalancha de basura no desplaza a los creadores reales.",
          "Cada herramienta de construcción tiene ahora un límite de tiempo, y el servicio está cercado a nivel de sistema. Un trabajo atascado ya no ralentiza a todos."
        ],
        "pt": [
          "O WebToApp continua grátis, sem contas e sem captchas. Para manter isso sob abuso, adicionamos defesas que custam aos atacantes — não a você.",
          "As gerações agora carregam uma prova de trabalho invisível: seu navegador resolve um pequeno quebra-cabeça em segundo plano antes de enviar. O uso normal parece o mesmo; o abuso automatizado em massa fica caro.",
          "O quebra-cabeça só fica mais difícil quando o serviço está sob carga, então usuários reais quase não são afetados enquanto atacantes desaceleram.",
          "Adicionamos limites de uso justo: gerações totais por hora, por IP por dia e por site por dia — uma enxurrada de lixo não desloca os criadores reais.",
          "Cada ferramenta de build agora tem um limite de tempo, e o serviço está cercado no nível do sistema. Um trabalho travado não desacelera mais todos."
        ],
        "fr": [
          "WebToApp reste gratuit, sans compte et sans captcha. Pour le préserver sous abus, nous avons ajouté des défenses qui coûtent aux attaquants — pas à vous.",
          "Les générations portent désormais une preuve de travail invisible : votre navigateur résout un petit puzzle en arrière-plan avant l’envoi. L’usage normal semble identique ; l’abus automatisé massif devient coûteux.",
          "Le puzzle ne se durcit que lorsque le service est sous charge, donc les vrais utilisateurs sont à peine affectés tandis que les attaquants ralentissent.",
          "Nous avons ajouté des budgets d’usage équitable : générations totales par heure, par IP par jour et par site par jour — un déluge de déchets n’évince plus les vrais créateurs.",
          "Chaque outil de build a désormais une limite de temps, et le service est clôturé au niveau système. Une tâche bloquée ne ralentit plus tout le monde."
        ],
        "de": [
          "WebToApp bleibt kostenlos, ohne Konten und ohne Captchas. Um das unter Missbrauch zu bewahren, haben wir Schutzmaßnahmen eingebaut, die Angreifer etwas kosten — nicht dich.",
          "Builds tragen jetzt einen unsichtbaren Arbeitsnachweis: Dein Browser löst im Hintergrund ein kleines Rätsel, bevor er sendet. Normale Nutzung fühlt sich gleich an; massenhafter automatisierter Missbrauch wird teuer.",
          "Das Rätsel wird nur schwieriger, wenn der Dienst unter Last steht, also sind echte Nutzer kaum betroffen, während Angreifer verlangsamt werden.",
          "Wir haben Fair-Use-Budgets eingebaut: Builds pro Stunde insgesamt, pro IP pro Tag und pro Website pro Tag — eine Flut aus Müll verdrängt keine echten Creator mehr.",
          "Jedes Build-Tool hat jetzt ein Zeitlimit, und der Dienst ist auf Systemebene eingezäunt. Ein hängender Job verlangsamt nicht mehr alle."
        ]
      }
    },
    {
      "id": "2026-11-16-speed-and-icons",
      "publishedAt": "2026-11-16T14:30:00Z",
      "title": {
        "en": "Faster builds, full market search and a new icon policy",
        "zh": "构建提速、市场搜索补全，图标新规上线",
        "ja": "ビルド高速化、マーケット検索の完全対応、アイコン新ルール",
        "ko": "빌드 속도 개선, 마켓 검색 완전 지원, 새 아이콘 정책",
        "ar": "بناء أسرع وبحث شامل في السوق وسياسة أيقونات جديدة",
        "ru": "Быстрее сборка, полный поиск по рынку и новая политика значков",
        "es": "Generación más rápida, búsqueda completa y nueva política de iconos",
        "pt": "Geração mais rápida, busca completa e nova política de ícones",
        "fr": "Génération plus rapide, recherche complète et nouvelle politique d’icônes",
        "de": "Schnellere Builds, vollständige Marktsuche und neue Symbol-Regeln"
      },
      "paragraphs": {
        "en": [
          "Builds are faster and steadier: heavy work no longer blocks other visitors, the build queue has a fair cap, and history imports run in the background.",
          "Market search and the rating board now cover every public app, not just the newest ones — older apps are findable again.",
          "The first screen loads lighter: only your language is downloaded instead of all ten, and notices render when you open them.",
          "New icon policy: publishing to the market now requires a usable icon. Flat or missing icons are rejected at publish time, with a clear upload prompt.",
          "Apps already on the market whose icon fails the check get 48 hours to upload a real picture before they leave the market. The old 7-day window is gone.",
          "Under the hood: Android rebuilds are quicker, icon fetching stops as soon as a perfect icon is found, and CDN uploads retry instead of failing silently."
        ],
        "zh": [
          "构建更快更稳：重活不再阻塞其他访客，生成队列有了公平上限，历史导入改在后台执行。",
          "市场搜索和评分榜现在覆盖全部公开应用，不再只有最新的一批——老应用也能被搜到了。",
          "首屏加载更轻：只下载你使用的语言而不是全部十种，公告点开时才渲染。",
          "图标新规：公开到市场必须有可用图标。纯色或缺失的图标会在公开时被拒绝，并给出明确的上传引导。",
          "已在市场上、图标未通过检查的应用，有 48 小时上传一张有图案的图，逾期退出市场。旧的 7 天窗口已取消。",
          "底层改进：Android 重建更快，图标抓取拿到合格图标即停止，CDN 上传失败会自动重试而不是悄悄丢掉。"
        ],
        "ja": [
          "ビルドが速く安定しました。重い処理が他の訪問者をブロックしなくなり、生成キューに公平な上限を設け、履歴インポートはバックグラウンドで実行されます。",
          "マーケット検索と評価ボードがすべての公開アプリを対象にするようになりました。最新分だけでなく、古いアプリも見つかります。",
          "最初の画面が軽くなりました。10言語すべてではなく使用中の言語だけをダウンロードし、お知らせは開いたときに描画されます。",
          "アイコン新ルール：マーケットへの公開には使えるアイコンが必須です。単色や欠落したアイコンは公開時に拒否され、明確なアップロード案内が表示されます。",
          "すでにマーケットにあり検査に通らないアイコンのアプリは、48時間以内に模様のある画像を上げてください。過ぎると市場から外れます。旧7日間の猶予は廃止されました。",
          "内部改善：Androidの再ビルドが速くなり、アイコン取得は合格アイコンが見つかると即停止し、CDNアップロードは黙って失敗せず再試行します。"
        ],
        "ko": [
          "빌드가 더 빠르고 안정적입니다. 무거운 작업이 다른 방문자를 차단하지 않고, 생성 대기열에 공정한 상한이 생겼으며, 기록 가져오기는 백그라운드에서 실행됩니다.",
          "마켓 검색과 평점 보드가 모든 공개 앱을 대상으로 합니다. 최신 앱만이 아니라 오래된 앱도 찾을 수 있습니다.",
          "첫 화면이 더 가벼워졌습니다. 열 개 언어 전체가 아니라 사용 중인 언어만 다운로드하고, 공지는 열 때 렌더링됩니다.",
          "새 아이콘 정책: 마켓 공개에는 사용 가능한 아이콘이 필수입니다. 단색이거나 없는 아이콘은 공개 시 거부되며 명확한 업로드 안내가 표시됩니다.",
          "이미 마켓에 있고 검사에 통과하지 못한 아이콘의 앱은 48시간 안에 실제 이미지를 업로드해야 하며, 기한이 지나면 마켓에서 제외됩니다. 기존 7일 유예는 폐지되었습니다.",
          "내부 개선: Android 재빌드가 빨라지고, 아이콘 가져오기는 합격 아이콘을 찾으면 즉시 멈추며, CDN 업로드는 조용히 실패하지 않고 재시도합니다."
        ],
        "ar": [
          "أصبح البناء أسرع وأكثر استقراراً: لم تعد العمليات الثقيلة تعيق الزوار الآخرين، ولطابور الإنشاء حد عادل، ويعمل استيراد السجل في الخلفية.",
          "يغطي بحث السوق ولوحة التقييمات الآن كل التطبيقات العامة، وليس الأحدث فقط — يمكن العثور على التطبيقات القديمة مجدداً.",
          "أصبحت الشاشة الأولى أخف: تُنزَّل لغتك فقط بدل اللغات العشر كلها، وتُعرض الإعلانات عند فتحها.",
          "سياسة الأيقونات الجديدة: النشر في السوق يتطلب أيقونة صالحة. تُرفض الأيقونات أحادية اللون أو المفقودة عند النشر مع إرشاد واضح للرفع.",
          "الت التطبيقات الموجودة في السوق والتي لا تجتاز أيقونتها الفحص مهلة 48 ساعة لرفع صورة فيها رسم، وإلا خرجت من السوق. أُلغيت مهلة الأيام السبعة القديمة.",
          "تحسينات داخلية: إعادة بناء Android أسرع، ويتوقف جلب الأيقونات فور العثور على أيقونة مناسبة، وتُعاد محاولات رفع CDN بدل الفشل بصمت."
        ],
        "ru": [
          "Сборка стала быстрее и стабильнее: тяжёлые операции больше не блокируют других посетителей, у очереди генерации появился честный лимит, а импорт истории выполняется в фоне.",
          "Поиск по рынку и доска рейтингов теперь охватывают все публичные приложения, а не только новейшие — старые приложения снова находятся.",
          "Первый экран стал легче: загружается только ваш язык вместо всех десяти, а объявления отрисовываются при открытии.",
          "Новая политика значков: для публикации на рынке нужен пригодный значок. Однотонные или отсутствующие значки отклоняются при публикации с понятной подсказкой загрузить изображение.",
          "Приложения уже на рынке, чей значок не прошёл проверку, получают 48 часов на загрузку настоящего рисунка, иначе покидают рынок. Прежнее окно в 7 дней отменено.",
          "Под капотом: пересборка Android быстрее, загрузка значков останавливается сразу после нахождения подходящего, а загрузки на CDN повторяются при сбое, а не теряются молча."
        ],
        "es": [
          "La generación es más rápida y estable: el trabajo pesado ya no bloquea a otros visitantes, la cola tiene un límite justo y la importación del historial se ejecuta en segundo plano.",
          "La búsqueda del mercado y el panel de valoraciones cubren todas las apps públicas, no solo las más nuevas: las antiguas vuelven a ser encontrables.",
          "La primera pantalla carga más ligera: solo se descarga tu idioma en lugar de los diez, y los avisos se renderizan al abrirlos.",
          "Nueva política de iconos: publicar en el mercado requiere un icono válido. Los iconos planos o ausentes se rechazan al publicar, con una guía clara para subir una imagen.",
          "Las apps ya en el mercado cuyo icono no pasa la revisión tienen 48 horas para subir un dibujo de verdad antes de salir del mercado. La antigua ventana de 7 días desaparece.",
          "Entre bastidores: las regeneraciones de Android son más rápidas, la búsqueda de iconos se detiene en cuanto encuentra uno válido y las subidas al CDN se reintentan en vez de fallar en silencio."
        ],
        "pt": [
          "A geração está mais rápida e estável: o trabalho pesado não bloqueia mais outros visitantes, a fila tem um limite justo e a importação do histórico roda em segundo plano.",
          "A busca do mercado e o painel de avaliações cobrem todos os apps públicos, não só os mais novos — os antigos voltam a ser encontrados.",
          "A primeira tela carrega mais leve: só o seu idioma é baixado em vez dos dez, e os avisos são renderizados ao abrir.",
          "Nova política de ícones: publicar no mercado exige um ícone válido. Ícones de cor única ou ausentes são rejeitados na publicação, com uma orientação clara de envio.",
          "Apps já no mercado cujo ícone não passa na verificação têm 48 horas para enviar um desenho de verdade antes de sair do mercado. A antiga janela de 7 dias acabou.",
          "Nos bastidores: regenerações Android mais rápidas, a busca de ícones para assim que encontra um válido e os envios ao CDN são repetidos em vez de falhar em silêncio."
        ],
        "fr": [
          "La génération est plus rapide et plus stable : les tâches lourdes ne bloquent plus les autres visiteurs, la file a une limite équitable et l’import de l’historique s’exécute en arrière-plan.",
          "La recherche du marché et le classement des notes couvrent toutes les applications publiques, pas seulement les plus récentes — les anciennes sont de nouveau trouvables.",
          "Le premier écran est plus léger : seule votre langue est téléchargée au lieu des dix, et les annonces s’affichent à l’ouverture.",
          "Nouvelle politique d’icônes : publier sur le marché exige une icône valide. Les icônes unies ou manquantes sont refusées à la publication, avec un guide clair pour envoyer une image.",
          "Les applications déjà sur le marché dont l’icône échoue au contrôle ont 48 heures pour envoyer un vrai dessin avant de quitter le marché. L’ancienne fenêtre de 7 jours est supprimée.",
          "En coulisses : les régénérations Android sont plus rapides, la recherche d’icônes s’arrête dès qu’une icône valide est trouvée, et les envois au CDN sont réessayés au lieu d’échouer en silence."
        ],
        "de": [
          "Builds sind schneller und stabiler: schwere Arbeit blockiert andere Besucher nicht mehr, die Warteschlange hat ein faires Limit, und der Historien-Import läuft im Hintergrund.",
          "Marktsuche und Bewertungsboard decken jetzt alle öffentlichen Apps ab, nicht nur die neuesten — ältere Apps sind wieder auffindbar.",
          "Der erste Bildschirm lädt leichter: nur deine Sprache wird geladen statt aller zehn, und Hinweise werden erst beim Öffnen gerendert.",
          "Neue Symbol-Regeln: Für die Veröffentlichung im Markt ist ein brauchbares Symbol Pflicht. Einfarbige oder fehlende Symbole werden beim Veröffentlichen abgelehnt, mit klarer Upload-Anleitung.",
          "Apps bereits im Markt, deren Symbol die Prüfung nicht besteht, haben 48 Stunden Zeit, ein echtes Bild hochzuladen, sonst verlassen sie den Markt. Das alte 7-Tage-Fenster entfällt.",
          "Unter der Haube: Android-Neubuilds sind schneller, die Symbol-Suche stoppt sofort bei einem brauchbaren Treffer, und CDN-Uploads werden bei Fehlern wiederholt statt still zu scheitern."
        ]
      }
    },
    {
      "id": "2026-11-06-faster-homepage",
      "publishedAt": "2026-11-06T06:20:00Z",
      "title": {
        "en": "Faster homepage, Korean support and market language filters",
        "zh": "首页更快、韩语上线、市场支持语言筛选",
        "ja": "ホーム高速化、韓国語対応、マーケットの言語フィルター",
        "ko": "홈 속도 개선, 한국어 지원, 마켓 언어 필터",
        "ar": "صفحة أسرع ودعم الكورية ومرشح لغة السوق",
        "ru": "Быстрее главная, корейский язык и фильтр рынка по языку",
        "es": "Portada más rápida, coreano y filtro de idioma del mercado",
        "pt": "Início mais rápido, coreano e filtro de idioma do mercado",
        "fr": "Accueil plus rapide, coréen et filtre de langue du marché",
        "de": "Schnellere Startseite, Koreanisch und Sprachfilter im Markt"
      },
      "paragraphs": {
        "en": [
          "Korean is now available: the main site, download pages, PWA, notices and community can all switch to Korean.",
          "The market now has language categories and a language filter. Existing apps were classified by their page language, so you can filter for Chinese, English, Korean and more.",
          "The first screen is faster: the hero and stats no longer wait for a scroll animation, fonts load asynchronously, and translations such as Chinese are applied as soon as the page is parsed.",
          "Stats, history and market data now start loading before the main script runs. History and market show placeholders first, then fill in when the data arrives.",
          "The market loads the next page automatically as you scroll near the bottom, so the manual “Load more” click is no longer required.",
          "Your last stats, history and market page are cached on this device for 24 hours. A repeat visit shows them immediately while fresh data is fetched in the background."
        ],
        "zh": [
          "新增韩语支持：主站、下载页、PWA、公告和社区现在都可以切换到韩语。",
          "应用市场新增语言分类和语言筛选。现有应用已按页面语言归类，市场里可以直接筛选中文、英语、韩语等语言。",
          "首页首屏更快：标题和统计不再等滚动动画，字体改为异步加载，中文等翻译也会在页面解析后立即应用。",
          "统计、历史和市场数据会在主脚本运行前就开始请求，「你的应用」和市场先显示占位骨架，数据到了再填入。",
          "市场滚动到接近底部会自动加载下一页，不再需要手动点「加载更多」。",
          "最近一次的统计、历史和市场首页会在这台设备上缓存 24 小时。再次打开时先立即显示，再在后台刷新。"
        ],
        "ja": [
          "韓国語に対応しました。メインサイト、ダウンロードページ、PWA、お知らせ、コミュニティを韓国語に切り替えられます。",
          "マーケットに言語分類と言語フィルターを追加しました。既存アプリをページの言語で分類し、中国語・英語・韓国語などで絞り込めます。",
          "最初の画面が速くなりました。ヒーローと統計はスクロールアニメーションを待たず、フォントは非同期で読み込み、中国語などの翻訳はページ解析後すぐに適用されます。",
          "統計・履歴・マーケットのデータをメインスクリプトの実行前に取得し始めます。「あなたのアプリ」とマーケットは先にプレースホルダーを表示し、データが届き次第埋まります。",
          "マーケットは下までスクロールすると次のページを自動で読み込むため、「もっと見る」を手動で押す必要はありません。",
          "直近の統計・履歴・マーケットの1ページ目はこの端末に24時間キャッシュされます。再訪問時はすぐに表示し、裏で最新データに更新します。"
        ],
        "ko": [
          "한국어를 지원합니다. 메인 사이트, 다운로드 페이지, PWA, 공지, 커뮤니티를 모두 한국어로 전환할 수 있습니다.",
          "마켓에 언어 분류와 언어 필터를 추가했습니다. 기존 앱을 페이지 언어로 분류해 중국어, 영어, 한국어 등으로 필터링할 수 있습니다.",
          "첫 화면이 더 빨라졌습니다. 히어로와 통계는 스크롤 애니메이션을 기다리지 않고, 글꼴은 비동기로 불러오며, 중국어 등의 번역은 페이지 파싱 직후 적용됩니다.",
          "통계, 기록, 마켓 데이터를 메인 스크립트 실행 전에 요청하기 시작합니다. 내 앱과 마켓은 자리 표시자를 먼저 보여 주고 데이터가 도착하면 채웁니다.",
          "마켓은 아래로 스크롤하면 다음 페이지를 자동으로 불러오므로 '더 보기'를 직접 누를 필요가 없습니다.",
          "최근 통계, 기록, 마켓 첫 페이지는 이 기기에 24시간 동안 캐시됩니다. 다시 방문하면 즉시 보여 주고 백그라운드에서 최신 데이터로 갱신합니다."
        ],
        "ar": [
          "أصبحت اللغة الكورية متاحة: يمكن تحويل الموقع الرئيسي وصفحات التنزيل وتطبيق PWA والإعلانات والمجتمع إلى الكورية.",
          "أضفنا تصنيفات اللغات ومرشح اللغة إلى السوق. صُنّفت التطبيقات الحالية حسب لغة صفحتها، ويمكنك التصفية حسب الصينية أو الإنجليزية أو الكورية وغيرها.",
          "أصبحت الشاشة الأولى أسرع: لم يعد العنوان والإحصاءات ينتظران حركة التمرير، وتُحمّل الخطوط بشكل غير متزامن، وتُطبَّق الترجمات مثل الصينية فور تحليل الصفحة.",
          "تبدأ الإحصاءات والسجل وبيانات السوق بالتحميل قبل تشغيل البرنامج النصي الرئيسي. يعرض قسم تطبيقاتك والسوق عناصر مكانية أولاً ثم يملؤها عند وصول البيانات.",
          "يحمّل السوق الصفحة التالية تلقائياً عند التمرير قرب الأسفل، لذا لم تعد بحاجة إلى النقر على «تحميل المزيد».",
          "تُخزَّن آخر إحصاءات وسجل وصفحة سوق أولى على هذا الجهاز لمدة 24 ساعة. عند الزيارة التالية تظهر فوراً ثم تُحدَّث في الخلفية."
        ],
        "ru": [
          "Добавлена поддержка корейского: основной сайт, страницы загрузки, PWA, объявления и сообщество можно переключить на корейский.",
          "На рынке появились языковые категории и фильтр по языку. Существующие приложения разобраны по языку страницы, поэтому можно фильтровать китайский, английский, корейский и другие.",
          "Первый экран стал быстрее: заголовок и статистика больше не ждут анимации прокрутки, шрифты загружаются асинхронно, а переводы вроде китайского применяются сразу после разбора страницы.",
          "Статистика, история и данные рынка начинают загружаться до запуска основного скрипта. История и рынок сначала показывают заглушки, а затем заполняются при поступлении данных.",
          "Рынок автоматически подгружает следующую страницу при прокрутке вниз, так что вручную нажимать «Загрузить ещё» больше не нужно.",
          "Последние статистика, история и первая страница рынка кэшируются на этом устройстве на 24 часа. При повторном визите они показываются сразу, а свежие данные загружаются в фоне."
        ],
        "es": [
          "El coreano ya está disponible: el sitio principal, las páginas de descarga, la PWA, los avisos y la comunidad se pueden cambiar a coreano.",
          "El mercado ahora tiene categorías y filtro por idioma. Las apps existentes se clasificaron por el idioma de su página, así que puedes filtrar por chino, inglés, coreano y más.",
          "La primera pantalla es más rápida: el título y las estadísticas ya no esperan una animación de desplazamiento, las fuentes cargan de forma asíncrona y traducciones como el chino se aplican en cuanto se analiza la página.",
          "Las estadísticas, el historial y los datos del mercado empiezan a cargarse antes de ejecutar el script principal. Tus apps y el mercado muestran marcadores primero y se rellenan cuando llegan los datos.",
          "El mercado carga la página siguiente automáticamente al desplazarte cerca del final, así que ya no hace falta pulsar «Cargar más».",
          "Las últimas estadísticas, el historial y la primera página del mercado se guardan en este dispositivo durante 24 horas. En una nueva visita se muestran al instante y se actualizan en segundo plano."
        ],
        "pt": [
          "O coreano já está disponível: o site principal, as páginas de download, o PWA, os avisos e a comunidade podem ser alterados para coreano.",
          "O mercado agora tem categorias e filtro por idioma. Os apps existentes foram classificados pelo idioma da página, então você pode filtrar por chinês, inglês, coreano e outros.",
          "A primeira tela ficou mais rápida: o título e as estatísticas não esperam mais uma animação de rolagem, as fontes carregam de forma assíncrona e traduções como o chinês são aplicadas assim que a página é analisada.",
          "As estatísticas, o histórico e os dados do mercado começam a carregar antes de executar o script principal. Seus apps e o mercado mostram marcadores primeiro e são preenchidos quando os dados chegam.",
          "O mercado carrega a próxima página automaticamente ao rolar perto do fim, então não é mais preciso clicar em «Carregar mais».",
          "As últimas estatísticas, o histórico e a primeira página do mercado ficam em cache neste dispositivo por 24 horas. Numa nova visita, aparecem na hora e são atualizados em segundo plano."
        ],
        "fr": [
          "Le coréen est désormais disponible : le site principal, les pages de téléchargement, la PWA, les annonces et la communauté peuvent passer en coréen.",
          "Le marché dispose maintenant de catégories et d’un filtre par langue. Les apps existantes ont été classées selon la langue de leur page, vous pouvez donc filtrer le chinois, l’anglais, le coréen et d’autres.",
          "Le premier écran est plus rapide : le titre et les statistiques n’attendent plus une animation de défilement, les polices se chargent en asynchrone et les traductions comme le chinois s’appliquent dès l’analyse de la page.",
          "Les statistiques, l’historique et les données du marché commencent à se charger avant l’exécution du script principal. Vos apps et le marché affichent d’abord des repères, puis se remplissent à l’arrivée des données.",
          "Le marché charge automatiquement la page suivante quand vous approchez du bas, plus besoin de cliquer sur « Charger plus ».",
          "Les dernières statistiques, l’historique et la première page du marché sont mis en cache sur cet appareil pendant 24 heures. Lors d’une nouvelle visite, ils s’affichent immédiatement puis se mettent à jour en arrière-plan."
        ],
        "de": [
          "Koreanisch ist jetzt verfügbar: Hauptseite, Download-Seiten, PWA, Hinweise und Community lassen sich auf Koreanisch umstellen.",
          "Der Markt hat jetzt Sprachkategorien und einen Sprachfilter. Bestehende Apps wurden nach der Sprache ihrer Seite einsortiert, sodass du nach Chinesisch, Englisch, Koreanisch und weiteren filtern kannst.",
          "Der erste Bildschirm ist schneller: Titel und Statistiken warten nicht mehr auf eine Scroll-Animation, Schriften laden asynchron und Übersetzungen wie Chinesisch werden direkt nach dem Parsen der Seite angewendet.",
          "Statistiken, Verlauf und Marktdaten beginnen schon vor dem Hauptskript zu laden. Deine Apps und der Markt zeigen zuerst Platzhalter und füllen sich, sobald die Daten da sind.",
          "Der Markt lädt die nächste Seite beim Scrollen nahe dem Ende automatisch, ein Klick auf „Mehr laden“ ist nicht mehr nötig.",
          "Die letzten Statistiken, der Verlauf und die erste Marktseite werden 24 Stunden lang auf diesem Gerät zwischengespeichert. Beim nächsten Besuch erscheinen sie sofort und werden im Hintergrund aktualisiert."
        ]
      }
    },
    {
      "id": "2026-11-05-site-refresh",
      "publishedAt": "2026-11-05T16:30:00Z",
      "title": {
        "en": "A calmer homepage, cleaner market and no ads",
        "zh": "首页更简洁，市场信息更完整，广告已移除",
        "ja": "ホームを整理、マーケットを充実、広告を廃止",
        "ko": "홈을 정리하고 마켓을 보강했으며 광고를 없앴습니다",
        "ar": "صفحة رئيسية أهدأ وسوق أوضح وبلا إعلانات",
        "ru": "Спокойнее главная, понятнее рынок, без рекламы",
        "es": "Inicio más limpio, mercado más claro y sin anuncios",
        "pt": "Início mais limpo, mercado mais claro e sem anúncios",
        "fr": "Accueil plus sobre, marché plus clair, sans publicité",
        "de": "Ruhigere Startseite, klarerer Markt, keine Werbung"
      },
      "paragraphs": {
        "en": [
          "The homepage is back to one centered column: paste a link, pick URL or HTML, and generate. The device preview experiment has been removed.",
          "Market cards show the publish time, visit count and download count again, and you can keep loading more apps.",
          "Ads and the privacy page are gone. The site no longer loads AdSense, and generated download pages no longer include ad scripts.",
          "App download pages now use the same centered layout, with a five-platform card grid and dark mode."
        ],
        "zh": [
          "首页回到单列居中：粘贴链接，选择网址或 HTML，然后生成。之前的设备预览功能已经移除。",
          "市场卡片重新显示发布时间、访问量和下载量，也可以继续加载更多应用。",
          "广告和隐私说明页已移除。站点不再加载 AdSense，生成的下载页也不再包含广告脚本。",
          "应用下载页也换成了同样的居中布局，五个平台改成卡片网格，并支持暗色模式。"
        ],
        "ja": [
          "ホームは中央揃えの1列に戻りました。リンクを貼り、URLかHTMLを選んで生成するだけです。デバイスプレビューは削除しました。",
          "マーケットのカードに公開日時・アクセス数・ダウンロード数が戻り、さらに多くのアプリを読み込めます。",
          "広告とプライバシーページを削除しました。サイトはAdSenseを読み込まず、生成されたダウンロードページにも広告スクリプトはありません。",
          "アプリのダウンロードページも同じ中央揃えのレイアウトになり、5プラットフォームのカードグリッドとダークモードに対応しました。"
        ],
        "ko": [
          "홈페이지가 다시 한 열 가운데 정렬로 돌아왔습니다. 링크를 붙여넣고 URL 또는 HTML을 선택해 생성하세요. 기기 미리보기 실험은 제거했습니다.",
          "마켓 카드에 게시 시간, 방문 수, 다운로드 수가 다시 표시되며 앱을 더 불러올 수 있습니다.",
          "광고와 개인정보 안내 페이지가 제거되었습니다. 사이트는 더 이상 AdSense를 불러오지 않으며, 생성된 다운로드 페이지에도 광고 스크립트가 없습니다.",
          "앱 다운로드 페이지도 같은 가운데 정렬 레이아웃을 사용하며, 5개 플랫폼 카드 그리드와 다크 모드를 지원합니다."
        ],
        "ar": [
          "عادت الصفحة الرئيسية إلى عمود واحد في الوسط: الصق رابطاً، اختر URL أو HTML، ثم أنشئ. أُزيلت معاينة الجهاز التجريبية.",
          "تعرض بطاقات السوق وقت النشر وعدد الزيارات والتنزيلات مجدداً، ويمكنك تحميل المزيد من التطبيقات.",
          "أُزيلت الإعلانات وصفحة الخصوصية. لم يعد الموقع يحمّل AdSense، ولم تعد صفحات التنزيل المُنشأة تتضمن نصوصاً إعلانية.",
          "تستخدم صفحات تنزيل التطبيقات الآن التخطيط المركزي نفسه، مع شبكة بطاقات للمنصات الخمس ووضع داكن."
        ],
        "ru": [
          "Главная снова одна колонка по центру: вставьте ссылку, выберите URL или HTML и создайте приложение. Экспериментальный предпросмотр устройства убран.",
          "Карточки рынка снова показывают дату публикации, посещения и загрузки, а список можно загружать дальше.",
          "Реклама и страница конфиденциальности удалены. Сайт больше не загружает AdSense, а созданные страницы загрузки не содержат рекламных скриптов.",
          "Страницы загрузки приложений теперь используют тот же центрированный макет, сетку из пяти платформ и тёмную тему."
        ],
        "es": [
          "La portada vuelve a una sola columna centrada: pega un enlace, elige URL o HTML y genera. La vista previa del dispositivo se ha eliminado.",
          "Las fichas del mercado vuelven a mostrar la fecha de publicación, las visitas y las descargas, y puedes seguir cargando apps.",
          "Los anuncios y la página de privacidad ya no están. El sitio no carga AdSense y las páginas de descarga generadas ya no incluyen scripts de anuncios.",
          "Las páginas de descarga de apps usan ahora el mismo diseño centrado, con una cuadrícula de cinco plataformas y modo oscuro."
        ],
        "pt": [
          "A página inicial voltou a uma coluna centralizada: cole um link, escolha URL ou HTML e gere. A prévia do dispositivo foi removida.",
          "Os cards do mercado voltaram a mostrar a data de publicação, as visitas e os downloads, e você pode continuar carregando apps.",
          "Os anúncios e a página de privacidade foram removidos. O site não carrega mais o AdSense e as páginas de download geradas não incluem scripts de anúncios.",
          "As páginas de download dos apps agora usam o mesmo layout centralizado, com uma grade de cinco plataformas e modo escuro."
        ],
        "fr": [
          "L’accueil revient à une seule colonne centrée : collez un lien, choisissez URL ou HTML, puis générez. L’aperçu d’appareil a été retiré.",
          "Les fiches du marché affichent de nouveau la date de publication, les visites et les téléchargements, et vous pouvez charger plus d’apps.",
          "Les annonces et la page de confidentialité ont disparu. Le site ne charge plus AdSense et les pages de téléchargement générées n’incluent plus de scripts publicitaires.",
          "Les pages de téléchargement des apps utilisent désormais la même mise en page centrée, avec une grille de cinq plateformes et un mode sombre."
        ],
        "de": [
          "Die Startseite ist wieder eine zentrierte Spalte: Link einfügen, URL oder HTML wählen, fertig. Die Gerätevorschau wurde entfernt.",
          "Marktkarten zeigen wieder Veröffentlichungsdatum, Aufrufe und Downloads; weitere Apps lassen sich nachladen.",
          "Werbung und Datenschutzseite sind weg. Die Website lädt kein AdSense mehr, und generierte Download-Seiten enthalten keine Werbeskripte.",
          "App-Download-Seiten nutzen jetzt dasselbe zentrierte Layout, mit einem Kartenraster für fünf Plattformen und Dark Mode."
        ]
      }
    },
    {
      id: '2026-10-13-market-icons',
      publishedAt: '2026-10-13T16:00:00Z',
      title: {
        en: 'Market cleanup: duplicate apps and flat icons',
        zh: '市场整理：重复应用和纯色图标',
        ja: '市場の整理：重複アプリと単色アイコン',
        ko: '마켓 정리: 중복 앱과 단색 아이콘',
        ar: 'ترتيب السوق: التطبيقات المكررة والأيقونات أحادية اللون',
        ru: 'Разбор рынка: дубликаты и однотонные значки',
        es: 'Limpieza del mercado: apps repetidas e iconos planos',
        pt: 'Limpeza do mercado: apps repetidos e ícones chapados',
        fr: 'Rangement du marché : doublons et icônes unies',
        de: 'Markt aufgeräumt: doppelte Apps und flache Symbole'
      },
      paragraphs: {
        en: [
          'On 13 October 2026 we tidied the public market.',
          'When one person had several public apps with the same name, the same address, the same uploaded icon, or the same page content, we kept only the newest. The earlier ones have left the market. Their download links still open, and we are not putting those copies back.',
          'An icon that is 90% one color, including a near-purple block, cannot be used. We removed those pictures. The white square on a card is the empty icon slot, not a white icon we drew.',
          'If your app is still listed and the icon slot is empty, rebuild it with a picture that has a real design before 20 October 2026, 16:00 UTC. If it is still empty or still a flat color then, the app leaves the market. A flat icon found later gets the same seven days from the day we notice it.'
        ],
        zh: [
          '2026年10月13日，我们整理了公开市场。',
          '同一个人名下，名字、网址、自己上传的图标或页面内容相同的应用，只保留最新的一条。更早的那些已经退出市场，下载链接还能打开，这次不会再放回去。',
          '一种颜色占到画面 90% 以上的图标不能用，接近纯紫的色块也算。这些图已经拿掉。卡片上的白块是空出来的图标位置，不是我们换成了白色图标。',
          '图标被拿掉、应用还在市场上的，请在 2026年10月20日 16:00（UTC）前重新生成，换上一张有图案的图。到那时如果还是空的，或者仍是这种纯色图，应用会退出市场。以后新发现的纯色图标，从发现那天起同样给 7 天。'
        ],
        ja: [
          '2026年10月13日、公開市場を整理しました。',
          '同じ人が出した公開アプリで、名前・アドレス・アップロードしたアイコン・ページ内容が同じものは、いちばん新しい一つだけ残しました。それより前のものは市場から外れています。ダウンロードリンクは開きます。戻す予定はありません。',
          '画面の90%以上が一つの色のアイコンは使えません。紫に近いベタ塗りも同じです。その画像は外しました。カードの白い四角は空いた枠で、白いアイコンに描き替えたのではありません。',
          'アイコンが外れたまま市場に残っているアプリは、2026年10月20日 16:00（UTC）までに、模様のある画像で作り直してください。その時点で空のまま、または単色のままだと市場から外れます。このあと見つかった単色アイコンも、見つかった日から7日です。'
        ],
        ko: [
          '2026년 10월 13일, 공개 마켓을 정리했습니다.',
          '같은 사람이 같은 이름, 주소, 업로드한 아이콘 또는 페이지 내용으로 여러 공개 앱을 올린 경우 가장 최신 것만 남겼습니다. 이전 앱은 마켓에서 내려갔습니다. 다운로드 링크는 계속 열리며, 해당 사본은 다시 올리지 않습니다.',
          '한 색상이 화면의 90% 이상을 차지하는 아이콘은 사용할 수 없습니다. 거의 보라색인 단색 블록도 포함됩니다. 해당 이미지는 제거했습니다. 카드의 흰 사각형은 비어 있는 아이콘 자리이며, 흰 아이콘으로 바꾼 것이 아닙니다.',
          '아이콘이 제거된 채 마켓에 남아 있는 앱은 2026년 10월 20일 16:00(UTC)까지 실제 디자인이 있는 이미지로 다시 생성하세요. 그때까지 비어 있거나 여전히 단색이면 앱은 마켓에서 제외됩니다. 이후 발견되는 단색 아이콘도 발견일로부터 7일이 주어집니다.'
        ],
        ar: [
          'في 13 أكتوبر 2026 رتّبنا السوق العام.',
          'إذا نشر الشخص نفسه عدة تطبيقات عامة بالاسم نفسه أو العنوان نفسه أو الأيقونة المرفوعة نفسها أو المحتوى نفسه، أبقينا الأحدث فقط. الأقدم خرج من السوق. رابط التنزيل ما زال يفتح، ولن نعيد تلك النسخ.',
          'الأيقونة التي يشغل لون واحد 90% من صورتها لا تُستخدم، بما في ذلك الكتلة القريبة من البنفسجي. أزلنا هذه الصور. المربع الأبيض على البطاقة مكان فارغ، وليس أيقونة بيضاء رسمناها.',
          'إذا بقي تطبيقك في السوق وخانة الأيقونة فارغة، أعد بناءه بصورة فيها رسم قبل 20 أكتوبر 2026 الساعة 16:00 بالتوقيت العالمي. إن بقيت فارغة أو بلون واحد عندها، يخرج التطبيق من السوق. أي أيقونة مسطحة نكتشفها لاحقًا تأخذ الأيام السبعة نفسها من يوم اكتشافها.'
        ],
        ru: [
          '13 октября 2026 мы привели публичный рынок в порядок.',
          'Если у одного человека было несколько публичных приложений с тем же именем, адресом, загруженным значком или содержимым страницы, мы оставили только самое новое. Более ранние ушли с рынка. Ссылки на скачивание открываются, возвращать эти копии мы не будем.',
          'Значок, на 90% состоящий из одного цвета, включая почти фиолетовую плашку, использовать нельзя. Такие картинки сняты. Белый квадрат на карточке — пустое место под значок, а не белый значок, который мы нарисовали.',
          'Если приложение всё ещё в рынке, а место значка пустое, соберите его заново с настоящим рисунком до 20 октября 2026, 16:00 UTC. Если к этому времени значка нет или он снова однотонный, приложение уйдёт с рынка. Однотонный значок, найденный позже, получает те же семь дней с дня, когда мы его заметили.'
        ],
        es: [
          'El 13 de octubre de 2026 ordenamos el mercado público.',
          'Si una persona tenía varias apps públicas con el mismo nombre, la misma dirección, el mismo icono subido o el mismo contenido, dejamos solo la más nueva. Las anteriores salieron del mercado. El enlace de descarga sigue abriendo, y no vamos a devolver esas copias.',
          'Un icono que es un 90% de un solo color, incluido un bloque casi morado, no se puede usar. Quitamos esas imágenes. El cuadrado blanco de la ficha es el hueco vacío, no un icono blanco que hayamos pintado.',
          'Si tu app sigue en el mercado y el hueco está vacío, vuelve a generarla con un dibujo de verdad antes del 20 de octubre de 2026, 16:00 UTC. Si entonces sigue vacío o sigue siendo un color plano, la app sale del mercado. Un icono plano que encontremos más adelante tiene los mismos siete días desde el día en que lo veamos.'
        ],
        pt: [
          'Em 13 de outubro de 2026 arrumamos o mercado público.',
          'Quando a mesma pessoa tinha vários apps públicos com o mesmo nome, o mesmo endereço, o mesmo ícone enviado ou o mesmo conteúdo, ficou só o mais novo. Os anteriores saíram do mercado. O link de download continua abrindo, e essas cópias não voltam.',
          'Um ícone em que uma cor ocupa 90% da imagem não pode ser usado, inclusive um bloco quase roxo. Essas imagens foram retiradas. O quadrado branco no card é o espaço vazio, não um ícone branco que tenhamos desenhado.',
          'Se o seu app continua no mercado e o espaço do ícone está vazio, gere de novo com um desenho de verdade até 20 de outubro de 2026, 16:00 UTC. Se nessa hora ainda estiver vazio ou ainda for uma cor chapada, o app sai do mercado. Um ícone chapado encontrado depois ganha os mesmos sete dias a partir do dia em que o virmos.'
        ],
        fr: [
          'Le 13 octobre 2026, le marché public a été rangé.',
          'Quand une même personne avait plusieurs apps publiques avec le même nom, la même adresse, la même icône envoyée ou le même contenu, seule la plus récente est restée. Les plus anciennes ont quitté le marché. Le lien de téléchargement s’ouvre encore, et ces copies ne reviennent pas.',
          'Une icône dont 90 % est d’une seule couleur, y compris un aplat presque violet, ne peut pas servir. Ces images ont été retirées. Le carré blanc sur la fiche est l’emplacement vide, pas une icône blanche que nous aurions dessinée.',
          'Si votre app est encore au marché et que l’emplacement est vide, régénérez-la avec un vrai dessin avant le 20 octobre 2026, 16:00 UTC. S’il est encore vide ou encore d’une couleur unie à ce moment-là, l’app quitte le marché. Une icône unie trouvée plus tard a les mêmes sept jours à partir du jour où nous la voyons.'
        ],
        de: [
          'Am 13. Oktober 2026 haben wir den öffentlichen Markt aufgeräumt.',
          'Hatte dieselbe Person mehrere öffentliche Apps mit demselben Namen, derselben Adresse, demselben hochgeladenen Symbol oder demselben Inhalt, ist nur die neueste geblieben. Die älteren haben den Markt verlassen. Der Download-Link geht noch auf, und diese Kopien kommen nicht zurück.',
          'Ein Symbol, das zu 90 % aus einer Farbe besteht, auch ein fast lilafarbener Block, kann nicht verwendet werden. Diese Bilder sind weg. Das weiße Quadrat auf der Karte ist der leere Platz, kein weißes Symbol, das wir gezeichnet hätten.',
          'Wenn deine App noch im Markt steht und der Platz leer ist, erstelle sie bis zum 20. Oktober 2026, 16:00 UTC neu mit einem echten Bild. Ist er dann noch leer oder wieder einfarbig, verlässt die App den Markt. Ein später gefundenes flaches Symbol bekommt dieselben sieben Tage ab dem Tag, an dem wir es sehen.'
        ]
      }
    }
  ];

  function pick(map, lang) {
    if (!map) return null;
    if (map[lang]) return map[lang];
    if (map.en) return map.en;
    return map.zh || null;
  }

  function esc(text) {
    return String(text == null ? '' : text)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function dateLabel(iso) {
    var day = String(iso || '').slice(0, 10);
    return day || '';
  }

  var bodyRendered = false;

  function renderChrome() {
    var wrap = document.getElementById('nav-notices') || document.querySelector('.nav-notices');
    var btn = document.getElementById('notices-btn');
    var title = document.getElementById('notices-title');
    if (!wrap || !btn || !title) return;
    var lang = (window.I18n && LANGS.indexOf(window.I18n.current) !== -1) ? window.I18n.current : 'en';
    var chrome = CHROME[lang] || CHROME.en;
    if (!NOTICES.length) {
      wrap.hidden = true;
      return;
    }
    wrap.hidden = false;
    btn.setAttribute('aria-label', chrome.heading);
    btn.title = chrome.heading;
    title.textContent = chrome.heading;
    var closeBtn = document.getElementById('notices-close');
    if (closeBtn) closeBtn.setAttribute('aria-label', lang === 'zh' ? '关闭' : 'Close');
  }

  function renderBody() {
    var scroll = document.getElementById('notices-scroll');
    if (!scroll || !NOTICES.length) return;
    var lang = (window.I18n && LANGS.indexOf(window.I18n.current) !== -1) ? window.I18n.current : 'en';
    scroll.innerHTML = '<ol class="nav-notices-list">' + NOTICES.map(function (notice) {
      var heading = pick(notice.title, lang) || notice.id;
      var paragraphs = pick(notice.paragraphs, lang) || [];
      var body = paragraphs.map(function (paragraph) {
        return '<p>' + esc(paragraph) + '</p>';
      }).join('');
      return '' +
        '<li class="nav-notices-item">' +
          '<time class="nav-notices-date" datetime="' + esc(notice.publishedAt) + '">' + esc(dateLabel(notice.publishedAt)) + '</time>' +
          '<h3>' + esc(heading) + '</h3>' +
          body +
        '</li>';
    }).join('') + '</ol>';
    bodyRendered = true;
  }

  function render() {
    renderChrome();
    if (bodyRendered) renderBody();
  }

  function bind() {
    var btn = document.getElementById('notices-btn');
    var panel = document.getElementById('notices-panel');
    var closeBtn = document.getElementById('notices-close');
    if (!btn || !panel || btn.dataset.bound === '1') return;
    btn.dataset.bound = '1';

    function isOpen() {
      return !panel.classList.contains('hidden');
    }

    function setOpen(open) {
      if (window.WtaMotion) window.WtaMotion.setVisible(panel, open);
      else panel.classList.toggle('hidden', !open);
      panel.hidden = !open;
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    }

    btn.addEventListener('click', function (event) {
      event.stopPropagation();
      var willOpen = !isOpen();
      if (willOpen && !bodyRendered) renderBody();
      setOpen(willOpen);
    });
    if (closeBtn) {
      closeBtn.addEventListener('click', function (event) {
        event.stopPropagation();
        setOpen(false);
        btn.focus();
      });
    }
    panel.addEventListener('click', function (event) {
      event.stopPropagation();
    });
    document.addEventListener('click', function () {
      if (isOpen()) setOpen(false);
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && isOpen()) {
        setOpen(false);
        btn.focus();
      }
    });
  }

  function start() {
    bind();
    renderChrome();
  }

  window.WTA_NOTICES = NOTICES;
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
  window.addEventListener('i18n:changed', render);
})();
