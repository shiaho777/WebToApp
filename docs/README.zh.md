<h1 align="center">
  <a name="webtoapp" href="https://shiaho.sbs/WebToApp/"><img src="assets/readme/webtoapp.svg" alt="WebToApp" width="100%"></a>
</h1>

<div align="center">

### 一个网站，五个平台

输入网址或上传 HTML、ZIP 文件。免费生成应用，用一个链接分享所有安装包。

<p align="center">
  <a href="../README.md"><img src="assets/readme/languages.svg" alt="English" width="22" align="absmiddle"></a>&nbsp;<a href="../README.md">English</a>&nbsp;·&nbsp;<b>简体中文</b>&nbsp;·&nbsp;<a href="README.ja.md">日本語</a> &nbsp;
  <a href="README.ar.md">العربية</a>&nbsp;·&nbsp;<a href="README.ru.md">Русский</a>&nbsp;·&nbsp;<a href="README.es.md">Español</a> &nbsp;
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
  <a href="https://shiaho.sbs/WebToApp/"><img src="assets/readme/create-zh.svg" alt="在线创建应用" width="304"></a>
  <a href="examples/daybreak.zip?raw=1"><img src="assets/readme/example-zh.svg" alt="下载示例 · Daybreak.zip" width="304"></a>
</p>

<p align="center">
  <a href="#guide"><img src="assets/readme/guide.svg" alt="" width="23" align="absmiddle">&nbsp;<b>图文教程</b></a> &nbsp;
  <a href="CLOUD.zh.md"><img src="assets/readme/cloud.svg" alt="" width="23" align="absmiddle">&nbsp;<b>云管理</b></a> &nbsp;
  <a href="DEPLOY.zh.md"><img src="assets/readme/code.svg" alt="" width="23" align="absmiddle">&nbsp;<b>部署指南</b></a>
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

<a name="你能得到什么"></a><a name="截图"></a><a name="guide"></a>

## 创建第一个应用

[Daybreak](examples/daybreak) 是一个 25 分钟专注计时器。下载 [daybreak.zip](examples/daybreak.zip) 即可跟着图文教程操作。自己打包时，请把 `index.html` 和 `icon.png` 放在 ZIP 根目录。截图中的链接和数据来自本地测试站点。

<p align="center">
  <a href="#share"><b>分享与安装</b></a> &nbsp;
  <a href="#manage"><b>管理应用</b></a> &nbsp;
  <a href="#packages"><b>安装包</b></a>
</p>

### 1. 从网址或文件开始

已有网址时，选择「网站链接」，粘贴网址后点「开始创建」。要复现 Daybreak，请切换到「HTML 文件」并上传 ZIP。只有一个 HTML 文件时也可以直接上传。

<p align="center"><a href="assets/shots/landing.png"><img src="assets/shots/landing.png" alt="首页提供网站链接和 HTML 文件两个入口" width="820"></a></p>

### 2. 核对应用配置

检查自动识别的名称、主题色和图标，选择 1–5 个标签。切换平台标签可查看各平台的设置。Android 可开启「沉浸全屏」，外观默认「跟随系统」。如果希望首版就能接收云端更新，请在生成前打开「启用云管理」（站点需支持）。

<p align="center"><a href="assets/shots/config-platforms.png"><img src="assets/shots/config-platforms.png" alt="Daybreak 图标、两个标签、云管理开关和 Android 设置" width="820"></a></p>

### 3. 填写介绍，添加图片

展开「描述与介绍图片（可选）」，填写显示在市场卡片上的简短描述，再为下载页写一段介绍，最多可配 3 张图。需要指定 Android 版本或包名前缀时，展开「高级设置」。 [示例介绍图](examples/daybreak-preview.png)

<p align="center"><a href="assets/shots/config-about.png"><img src="assets/shots/config-about.png" alt="应用描述、上传的图片预览和 Android 版本设置" width="820"></a></p>

### 4. 确认链接的可见范围

默认选中「公链」，生成后应用会出现在市场。如果只想通过链接分享，请改选「私链」。任何拿到私链的人都可以打开应用页。确认后再点「生成应用」。

<p align="center"><a href="assets/shots/config-publish.png"><img src="assets/shots/config-publish.png" alt="生成按钮旁选中了公链" width="820"></a></p>

<a name="share"></a>

## 分享与安装

### 5. 查看生成结果并分享

查看每个平台的生成状态。图中的 5 个平台都已就绪。点「打开下载页」检查成品，或点「复制链接」，用同一个链接分享所有平台的安装包。

<p align="center"><a href="assets/shots/generated.png"><img src="assets/shots/generated.png" alt="五个平台均已就绪，页面提供统一下载链接" width="820"></a></p>

### 6. 选择设备下载安装

下载页优先显示当前设备的安装入口。展开「其他设备」可查看其余平台。使用 iPhone 或 iPad 时，在 Safari 打开下载页，按页面指引安装描述文件。

<p align="center"><a href="assets/shots/download-page.png"><img src="assets/shots/download-page.png" alt="当前设备为 macOS，其他设备列表已展开" width="820"></a></p>

### 7. 检查下载页上的图文

展开「关于本页」查看刚才填写的介绍和上传的图片。下方会显示创作者信息，访客可以留言，也可以在留言时评分。

<p align="center"><a href="assets/shots/about-fold.png"><img src="assets/shots/about-fold.png" alt="计时器预览、创作者名片和示例评论" width="820"></a></p>

<a name="manage"></a>

## 管理应用

### 8. 在市场中查找应用

在创建页向下滚动到「应用市场」。可以搜索名称，按标签或语言筛选，也可以按评分、下载量或访问量排序。

<p align="center"><a href="assets/shots/market.png"><img src="assets/shots/market.png" alt="市场中的 Daybreak 卡片及标签和语言筛选项" width="820"></a></p>

### 9. 更新已有应用

进入「我的应用」，点开应用条目查看访问和下载数据。点应用行右侧的 **…**，选择「更新此应用」即可修改配置。排序选项旁的另一个 **…** 菜单里有「导出历史」和「导入历史」。

<p align="center"><a href="assets/shots/history.png"><img src="assets/shots/history.png" alt="Daybreak 的访问统计和更新菜单" width="820"></a></p>

<a name="packages"></a>

## 应用体积

下表是 2026 年 12 月 27 日在本地生成 Daybreak 后实际下载的五个文件。示例未开启云管理，图标、签名和构建选项都会影响文件大小。

<p align="center"><img src="assets/fig-sizes.svg" alt="Daybreak 各平台下载文件大小" width="820"></p>

| 平台 | 包 | Daybreak (KiB) | 内容 |
| --- | --- | --- | --- |
| <a name="android"></a>Android | `Daybreak-android.apk` | **89.5** | 真实可安装的 WebView APK（v1+v2+v3 签名） |
| <a name="ios"></a>iOS / iPadOS | `Daybreak-ios.mobileconfig` | **15.4** | Web Clip 描述文件 |
| <a name="macos"></a>macOS | `Daybreak-macos.zip` | **161.6** | `.app` 包（原生 WKWebView 窗口 + 图标） |
| <a name="windows"></a>Windows | `Daybreak-windows.zip` | **20.6** | `.bat` 启动器 + 桌面快捷方式助手 + 图标 |
| <a name="linux"></a>Linux | `Daybreak-linux.tar.gz` | **10.5** | `.desktop` 项 + 安装脚本 + 图标 |

## 工作原理

<p align="center"><img src="assets/fig-pipeline.svg" alt="管线：URL 或 HTML 输入 → 分析 + recipe → 五平台并行构建 → 带社区的应用页" width="820"></p>

1. **输入**——粘贴网址，或上传单个 `.html` 文件 / 含 `index.html` 的 `.zip`。上传的 HTML 由服务器托管在 `/a/<id>/site/...` 下，打包流程与网址模式一致。
2. **分析 + recipe**——分析器抓取页面，提取名称、主题色和图标（多候选抓取、取最高分辨率），构建所需的一切固化进 `recipe.json`。
3. **并行构建**——五平台安装包同时构建；某一端失败（如缺 Android 工具链）只降级该端。
4. **应用页**——下载页渲染各平台安装项、创作者的「关于」内容和社区区块。

<a name="功能"></a>

<details>
<summary><b>功能</b></summary>

- **两种输入方式**：网站链接，或你自己的 HTML（单个 `.html` 或含 `index.html` 的 `.zip`）——托管打包与网址应用一致。
- **站点分析**：名称、主题色、最高分辨率图标，以及广告/追踪器/弹窗统计（展示用估算）。
- **多平台打包**，一次构建 → 五个产物：
  - **Android**——真实可安装的 WebView APK（v1+v2+v3 签名），每个应用使用**独立签名证书**。
  - **iOS / iPadOS**——`.mobileconfig` Web Clip 描述文件，支持公共 CA 证书 CMS 签名（「免签」安装）。
  - **macOS**——独立 WKWebView `.app` 窗口（无地址栏，不依赖第三方浏览器）。
  - **Windows / Linux**——轻量 `.bat` / `.desktop` 启动器，以应用模式打开系统浏览器。
- **创作者「关于本页」**：应用页支持富文本加最多 3 张图片。上传内容经解码验证、剥离 EXIF 并重编码为 WebP——超过 800KB 由服务端近无损压缩。
- **无账号社区**：设备指纹即持久身份（`?u=N`）——可改名、Markdown 简介、头像。你的应用带创作者卡片，并拥有公开主页。
- **评论与评分**：每个应用页有评论区，可附 1–5 星评分；平均分汇总到市场卡片。
- **公链市场**：标签筛选、搜索，支持最新、评分最高（先均分后数量）、下载最多、访问最多排序——相对时间显示。
- **iPhone 和 iPad** 的 Web Clip 直接打开目标网址。更换目标网址后，需要重新安装更新后的描述文件。
- **移除记录**只影响当前浏览器，原有分享链接仍然有效。永久删除应用会让分享链接失效，并删除托管文件和签名密钥。
- **自动清理**：连续 30 天无访问的应用自动回收。
- **可选 Cloudflare R2 卸载**：下载 302 到 CDN，节省源站带宽。
- **多语言界面**：10 种语言——English、简体中文、日本語、العربية（RTL）、Русский、Español、Português、Français、Deutsch, 한국어——生成的下载页同样本地化。

</details>

<a name="无需注册的社区"></a>

<details>
<summary><b>无需注册的社区</b></summary>

<p align="center"><img src="assets/fig-community.svg" alt="设备指纹变成顺序公开用户号，解锁创作者署名、主页、评论与评分" width="820"></p>

无需注册：设备指纹首次出现时即分配一个顺序公开编号。这个 `#N` 就是真实身份——设置显示名、Markdown 简介和头像后，你发布的每个应用都带创作者卡片。其他人打开 `?u=N` 就能看到你的公开主页和发布的应用。评论支持可选星级评分，并实时反映到市场卡片上。

</details>

<a name="developer"></a>

## 开发指南

### 快速开始

需要 Python 3.10 或更高版本。本地生成签名 APK 还需安装 Android SDK、JDK 和 OpenSSL，详见[部署指南](DEPLOY.zh.md)。

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r server/requirements.txt
cp -n .env.example .env
uvicorn server.main:app --host 127.0.0.1 --port 8000
```

打开 http://127.0.0.1:8000。

> 本地开发不需要任何环境变量。公网部署时请设置 `PUBLIC_BASE_URL`，
> 否则 iPhone 无法打开 `localhost`。完整列表见 [`.env.example`](../.env.example)。

### Docker

```bash
docker compose up -d --build
```

镜像里带好了安卓构建工具。说明见 [DEPLOY.zh.md](DEPLOY.zh.md#docker)。

<a name="技术栈"></a>

<details>
<summary><b>技术栈</b></summary>

- 后端：Python + FastAPI + Uvicorn · SQLite 存储（历史、任务、社区）
- 前端：纯 HTML / CSS / JS——无构建步骤，由后端直接提供
- 打包：Android SDK（aapt2 / d8 / apksigner / zipalign）、JDK、Pillow、OpenSSL
- CI：`pytest tests/`，覆盖 Python 3.10 / 3.11 / 3.12

</details>

<a name="项目结构"></a>

<details>
<summary><b>项目结构</b></summary>

```
.
├── index.html                 落地页 + 构建表单
├── css/ js/ assets/           前端静态资源
│   ├── js/i18n.js             轻量 i18n 运行时（10 种语言）
│   ├── js/i18n.<lang>.js      全部翻译
│   ├── js/community.js        应用页评论 / 评分 / 创作者区块
│   └── js/mdmini.js           简介用迷你 Markdown 渲染器
├── server/
│   ├── main.py                FastAPI 应用与路由
│   ├── config.py              环境变量配置
│   ├── html_site.py           HTML 上传的暂存 / 校验 / 托管
│   ├── history_store.py       按设备历史 + 应用/访问统计（SQLite）
│   ├── community_store.py     资料、创作者、评论、评分（SQLite）
│   ├── task_store.py          构建任务队列持久化（SQLite）
│   └── engine/
│       ├── analyzer.py        站点分析
│       ├── distiller.py       recipe → 各平台包 + 下载页（核心）
│       ├── apk_builder.py     Android APK 构建与签名
│       ├── mobileconfig_signer.py  iOS 描述文件签名
│       ├── cache.py           抓取/图标缓存
│       └── storage.py         Cloudflare R2 卸载
├── certs/                     签名材料（私钥不入库）
└── generated/                 运行时生成的应用与数据（不入库）
```

</details>

### 部署

> 完整的生产部署教程（systemd、Nginx、HTTPS、Android/iOS、R2）见 **[DEPLOY.zh.md](DEPLOY.zh.md)**。

生产环境通常用 systemd 跑在 Nginx 反代之后：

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

iOS 描述文件签名（「免签」安装）的证书配置见 [`certs/README.md`](../certs/README.md)。

<a name="cloudflare-r2-卸载的工作原理"></a>

<details>
<summary><b>Cloudflare R2 卸载的工作原理</b></summary>

生成的安装包可能不小，全从源站走下载会烧带宽。配置 R2 后：

1. **每次构建后**，`generated/<app_id>/downloads/` 下的所有文件镜像到 R2，键为 `<app_id>/downloads/<filename>`（`server/engine/storage.py`），公网 URL 写入该应用 `recipe.json` 的 `downloads_cdn` 映射。
2. **下载时**，`GET /a/<id>/download/<platform>` 优先取 `downloads_cdn` 里的 CDN 地址并 **302 重定向**到 R2；没有则回落到本地文件流。源站只在构建时花 CPU，不为每次分享和扫码烧带宽。
3. **清理时**，应用在 R2 上的 `<app_id>/` 前缀对象随本地数据一起删除。

任何 `R2_*` 变量未配置时该功能是空操作，下载走本地——不会出任何问题。启用 R2 之前构建的存量应用可用 `python -m server.scripts.backfill_r2` 迁移。完整配置步骤（存储桶、API 令牌、公开访问、自定义域名、回填）见 [DEPLOY.zh.md §11](DEPLOY.zh.md#11-cloudflare-r2-卸载可选)。

</details>

<a name="安全说明"></a>

<details>
<summary><b>安全说明</b></summary>

- 所有密钥（R2、Cloudflare、签名密码）均从环境变量读取；仓库内不含任何真实凭证。
- **签名私钥（`certs/*.keystore`、`certs/app-keys/`）和运行时数据（`generated/`）默认被 `.gitignore` 排除——切勿提交。**
- 每个生成的 Android 应用使用独立签名证书，避免证书指纹被批量标记，也保证同一应用可原位升级。
- 创作者上传的「关于」图片经 Pillow 解码验证，受原始大小 / 像素数 / 数量上限约束，剥离全部元数据并重编码为 WebP——绝不按原样提供上传文件。
- 用户生成的文本渲染时全部 HTML 转义；应用内媒体路由只放行服务器生成的文件名。

</details>

## 交流

QQ 群 **947508787**

## 许可证

[MIT](../LICENSE)
