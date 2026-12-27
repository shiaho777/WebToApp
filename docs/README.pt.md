<div align="center">

<img src="../assets/site-logo.jpg" alt="WebToApp" width="120" height="120" style="border-radius: 24px;">

# WebToApp

**Transforme qualquer site num app instalável — em segundos.**

Um link entra, saem produtos prontos para **iPhone / iPad · Android · Windows · macOS · Linux** — além de um mercado público de apps, perfis de criador, comentários e avaliações, tudo sem cadastro.

[![Demo ao vivo](https://img.shields.io/badge/Demo_ao_vivo-shiaho.sbs-c97953?style=for-the-badge)](https://shiaho.sbs/WebToApp/)
[![CI](https://img.shields.io/github/actions/workflow/status/shiaho777/WebToApp/ci.yml?branch=main&style=for-the-badge&label=CI)](https://github.com/shiaho777/WebToApp/actions)
[![Licença: MIT](https://img.shields.io/badge/License-MIT-1e1914?style=for-the-badge)](../LICENSE)
[![Plataformas](https://img.shields.io/badge/Plataformas-5-736357?style=for-the-badge)](#o-que-você-recebe)

[English](../README.md) · [简体中文](README.zh.md) · [日本語](README.ja.md) · [العربية](README.ar.md) · [Русский](README.ru.md) · [Español](README.es.md) · **Português** · [Français](README.fr.md) · [Deutsch](README.de.md)

Grupo QQ **947508787**

</div>

---

## O que você recebe

Cole uma URL — ou envie o seu próprio `.html` / `.zip` — e segundos depois recebe um resultado instalável para todas as plataformas. Cada artefato é uma fina camada nativa apontando para o seu site, por isso os pacotes são medidos em **kilobytes, não megabytes**, e baixam quase instantaneamente.

Cada app gerada vive na sua própria página de download `/a/<id>`: opções por plataforma, uma seção dobrável «Sobre esta página» que o criador pode preencher com conteúdo real, e uma camada comunitária com comentários e avaliações por estrelas. Publique como link público e ela também aparece no **mercado de apps** para todos descobrirem.

Open source · Grátis · Sem cadastro. Experimente ao vivo em **[shiaho.sbs](https://shiaho.sbs/WebToApp/)**.

---

## Capturas de tela

[Daybreak](examples/daybreak) é um temporizador de 25 minutos. Baixe [daybreak.zip](examples/daybreak.zip) para seguir o exemplo ou crie seu próprio ZIP com `index.html` e `icon.png` na raiz. Os links e as estatísticas das capturas são de um site de teste local.

### 1. Comece com um link ou arquivo

Cole o link em **URL do site** e clique em **Começar**. Para testar o Daybreak, escolha **Arquivo HTML** e envie o ZIP. Também é possível enviar um único arquivo HTML.

<p align="center"><img src="assets/shots/landing.png" alt="Abas de URL e HTML na página inicial" width="820"></p>

### 2. Confira as configurações

Confira o nome, a cor e o ícone. Escolha de 1 a 5 tags. Cada aba mostra as opções de uma plataforma. No Android, você pode ativar **Tela cheia imersiva** e manter a aparência em **Seguir o sistema**. Se a opção **Ativar gestão na nuvem** estiver disponível, marque-a antes de gerar o app para gerenciá-lo desde a primeira versão.

<p align="center"><img src="assets/shots/config-platforms.png" alt="Ícone do Daybreak, tags, gestão na nuvem e ajustes do Android" width="820"></p>

### 3. Adicione uma descrição e imagens

Abra **Descrição e imagens (opcional)** e escreva um resumo para o mercado e uma apresentação para a página de download. Adicione até 3 imagens. Em **Configurações avançadas**, você pode definir a versão e o prefixo do pacote Android. [Imagem de exemplo](examples/daybreak-preview.png)

<p align="center"><img src="assets/shots/config-about.png" alt="Descrição, prévia da imagem e versão do Android" width="820"></p>

### 4. Escolha a visibilidade

A opção padrão, **Público**, lista o app no mercado. Com **Privado**, o app fica fora do mercado, mas qualquer pessoa com o link pode abrir a página. Confira a seleção e clique em **Gerar app**.

<p align="center"><img src="assets/shots/config-publish.png" alt="Opção de acesso público ao lado do botão de geração" width="820"></p>

### 5. Compartilhe a página de download

Confira o status de cada plataforma. No exemplo, as cinco estão prontas. Clique em **Abrir página de download** para conferir o resultado ou em **Copiar link** para compartilhar um só link.

<p align="center"><img src="assets/shots/generated.png" alt="Cinco plataformas prontas e link compartilhado" width="820"></p>

### 6. Escolha o dispositivo

A primeira opção de download é para o dispositivo atual. Abra **Outros dispositivos** para ver as demais. No iPhone ou iPad, abra a página no Safari e siga as instruções de instalação do perfil.

<p align="center"><img src="assets/shots/download-page.png" alt="Download para macOS e lista dos outros quatro dispositivos" width="820"></p>

### 7. Confira a apresentação

Abra **Sobre esta página** para ver o texto e as imagens que você adicionou. Abaixo, os visitantes podem consultar o perfil do criador, deixar um comentário e, se quiserem, dar uma nota em estrelas.

<p align="center"><img src="assets/shots/about-fold.png" alt="Prévia do temporizador, perfil do criador e comentário de exemplo" width="820"></p>

### 8. Encontre um app público

Na página de criação, role até **Mercado de apps**. Busque por nome, filtre por tag ou idioma e ordene por avaliações, downloads ou visitas.

<p align="center"><img src="assets/shots/market.png" alt="Daybreak no mercado com filtros de tag e idioma" width="820"></p>

### 9. Atualize um app

Em **Meus apps**, selecione um app para consultar as estatísticas. Abra o menu **…** na linha do app e escolha **Atualizar este aplicativo** para editar as configurações. O menu **…** ao lado da ordenação contém **Exportar histórico** e **Importar histórico**.

<p align="center"><img src="assets/shots/history.png" alt="Estatísticas e menu de atualização do Daybreak" width="820"></p>

---

## Como funciona

<p align="center"><img src="assets/fig-pipeline.svg" alt="Pipeline: entrada URL ou HTML → análise + recipe → cinco builds em paralelo → página do app com comunidade" width="800"></p>

1. **Entrada** — cole a URL de um site, ou envie um `.html` solto / um `.zip` contendo `index.html`. O HTML enviado é hospedado pelo servidor em `/a/<id>/site/...` e empacotado exatamente como um app de URL.
2. **Análise + recipe** — o analisador busca a página e extrai nome, cor de tema e ícone (multi-candidato, a maior resolução vence); tudo o que a build precisa fica fixado num `recipe.json`.
3. **Builds em paralelo** — os cinco pacotes são construídos ao mesmo tempo; uma falha num deles (ex.: toolchain Android ausente) degrada apenas aquela plataforma.
4. **Página do app** — a página de download renderiza as entradas de instalação por plataforma, o conteúdo Sobre do criador e o bloco de comunidade.

## Funcionalidades

- **Dois modos de entrada**: URL de site, ou o seu próprio HTML (um `.html` ou um `.zip` com `index.html` dentro) — hospedado e empacotado como qualquer app de URL.
- **Análise do site**: nome, cor de tema, ícone na melhor resolução e contagem de anúncios/rastreadores/popups (estimativas apenas para exibição).
- **Empacotamento multiplataforma**, uma build → cinco artefatos:
  - **Android** — um WebView APK real e instalável (assinado v1+v2+v3), cada app com o seu **próprio certificado de assinatura**.
  - **iOS / iPadOS** — um perfil Web Clip `.mobileconfig`, opcionalmente assinado via CMS com certificado de CA pública (instalação «sem assinatura»).
  - **macOS** — uma janela `.app` WKWebView autónoma (sem barra de endereço, sem navegador de terceiros).
  - **Windows / Linux** — launchers leves `.bat` / `.desktop` que abrem o navegador do sistema em modo app.
- **Seção Sobre escrita pelo criador**: rich text mais até 3 imagens em cada página de app. Os uploads são verificados por decodificação, têm EXIF removido e são re-codificados para WebP — o que passar de 800KB é comprimido quase sem perda no servidor.
- **Comunidade sem contas**: a impressão digital do dispositivo vira uma identidade pública persistente (`?u=N`) — nome editável, bio em Markdown e avatar. Criadores são creditados nos seus apps e têm uma página de perfil pública.
- **Comentários e avaliações**: cada página de app tem um fio de comentários com avaliação opcional de 1–5 estrelas; as médias aparecem nos cartões do mercado.
- **Mercado público de apps**: filtros por tag, busca e ordenação por mais recentes, melhor avaliados (média → contagem), mais baixados ou mais visitados — com tempos relativos.
- **iPhone e iPad**. O Web Clip abre a URL de destino diretamente. Se mudar a URL, instale o perfil atualizado.
- **Histórico**. Remover o registro deste navegador mantém o link compartilhado ativo. Excluir o app permanentemente desativa os links e apaga os arquivos hospedados e a chave de assinatura.
- **Limpeza automática**: apps sem visitas por 30 dias são recolhidas automaticamente.
- **Offload opcional para Cloudflare R2**: downloads redirecionam para o CDN, poupando a banda da origem.
- **UI multilíngue**: 10 idiomas — English, 简体中文, 日本語, العربية (RTL), Русский, Español, Português, Français, Deutsch, 한국어 — com as páginas de download geradas também localizadas.

## Comunidade sem cadastro

<p align="center"><img src="assets/fig-community.svg" alt="A impressão digital do dispositivo vira um ID público sequencial que desbloqueia atribuição de criador, perfis, comentários e avaliações" width="800"></p>

Não há registo: na primeira vez que um dispositivo aparece, a sua impressão digital recebe um número público sequencial. Esse `#N` torna-se um perfil real — defina um nome de exibição, uma bio em Markdown e um avatar, e cada app que publicar traz o seu cartão de criador. Outros utilizadores abrem `?u=N` para ver o seu perfil público e os apps publicados. Os comentários aceitam avaliações por estrelas opcionais, refletidas em cada cartão do mercado.

## Tamanho do app

Estes são os tamanhos dos arquivos do Daybreak gerados localmente em 27 de dezembro de 2026 com a gestão na nuvem desativada. Os valores variam conforme o ícone, a assinatura e as configurações.

<p align="center"><img src="assets/fig-sizes.svg" alt="Tamanhos dos downloads do Daybreak" width="760"></p>

| Plataforma | Pacote | Daybreak (KiB) | Conteúdo |
| --- | --- | --- | --- |
| Android | `Daybreak-android.apk` | **89.5** | Um WebView APK real e instalável (assinado v1+v2+v3) |
| iOS / iPadOS | `Daybreak-ios.mobileconfig` | **15.4** | Um perfil de configuração Web Clip |
| macOS | `Daybreak-macos.zip` | **161.6** | Um bundle `.app` (janela WKWebView nativa + ícone) |
| Windows | `Daybreak-windows.zip` | **20.6** | Um launcher `.bat` + auxiliar de atalho + ícone |
| Linux | `Daybreak-linux.tar.gz` | **10.5** | Uma entrada `.desktop` + script de instalação + ícone |

## Stack técnica

- Backend: Python + FastAPI + Uvicorn · stores SQLite (histórico, tarefas, comunidade)
- Frontend: HTML / CSS / JS puro — sem passo de build, servido diretamente pelo backend
- Empacotamento: Android SDK (aapt2 / d8 / apksigner / zipalign), JDK, Pillow, OpenSSL
- CI: `pytest tests/` em Python 3.10 / 3.11 / 3.12

## Estrutura do projeto

```
.
├── index.html                 Página inicial + formulário de build
├── css/ js/ assets/           Assets estáticos do frontend
│   ├── js/i18n.js             Runtime i18n leve (10 idiomas)
│   ├── js/i18n.<lang>.js      Todas as traduções
│   ├── js/community.js        Comentários / avaliações / bloco de criador nas páginas de app
│   └── js/mdmini.js           Mini renderizador Markdown para bios
├── server/
│   ├── main.py                App FastAPI e rotas (35 endpoints)
│   ├── config.py              Configuração por variáveis de ambiente
│   ├── html_site.py           Staging / validação / serviço de uploads HTML
│   ├── history_store.py       Histórico por dispositivo + estatísticas de app/visitas (SQLite)
│   ├── community_store.py     Perfis, criadores, comentários, avaliações (SQLite)
│   ├── task_store.py          Persistência da fila de builds (SQLite)
│   └── engine/
│       ├── analyzer.py        Análise do site
│       ├── distiller.py       recipe → pacotes + página de download (núcleo)
│       ├── apk_builder.py     Build e assinatura do APK Android
│       ├── mobileconfig_signer.py  Assinatura de perfis iOS
│       ├── cache.py           Caches de fetch/ícones
│       └── storage.py         Offload para Cloudflare R2
├── certs/                     Material de assinatura (chaves privadas não são comitadas)
└── generated/                 Apps e dados gerados em runtime (não comitados)
```

## Início rápido

É necessário ter Python 3.10 ou superior. Para gerar APKs assinados localmente, instale o Android SDK, um JDK e o OpenSSL. Consulte o [guia de implantação](DEPLOY.pt.md).

```bash
# 1. Crie um ambiente virtual e instale as dependências
python3 -m venv venv
source venv/bin/activate
pip install -r server/requirements.txt

# 2. Configure (opcional, tudo tem valores padrão)
cp .env.example .env
# Edite o .env conforme necessário

# 3. Execute
uvicorn server.main:app --host 127.0.0.1 --port 8000
```

Abra http://127.0.0.1:8000.

> Não são necessárias variáveis de ambiente para desenvolvimento local. Ao publicar em produção, defina `PUBLIC_BASE_URL`,
> caso contrário os iPhone não conseguem abrir `localhost`. A lista completa está em [`.env.example`](../.env.example).

## Deployment

> Para um guia de produção completo passo a passo (systemd, Nginx, HTTPS, Android/iOS, R2), veja **[DEPLOY.md](DEPLOY.md)**.

Em produção é comum correr sob systemd, atrás de um reverse proxy Nginx:

```ini
# /etc/systemd/system/webtoapp.service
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

Para a assinatura de perfis iOS (instalação «sem assinatura»), veja a configuração de certificados em [`certs/README.md`](../certs/README.md).

## Como funciona o offload para Cloudflare R2

Os instaladores gerados podem ser grandes, e servir cada download a partir da origem gasta a sua banda. Com o R2 configurado:

1. **Após cada build**, cada ficheiro em `generated/<app_id>/downloads/` é espelhado para o R2 sob a chave `<app_id>/downloads/<filename>` (`server/engine/storage.py`), e os URLs públicos resultantes são escritos no `recipe.json` do app como mapa `downloads_cdn`.
2. **No download**, `GET /a/<id>/download/<platform>` prefere o URL CDN em `downloads_cdn` e devolve um **redirect 302** para o R2; se ausente, recorre ao streaming do ficheiro local. A origem gasta CPU nas builds, não banda em cada partilha ou leitura de QR.
3. **Na limpeza**, os objetos de um app sob `<app_id>/` são removidos do R2 junto com os dados locais.

Se qualquer variável `R2_*` não estiver definida a funcionalidade é no-op e os downloads são servidos localmente — nada quebra. Apps criadas antes de ativar o R2 podem ser migradas com `python -m server.scripts.backfill_r2`. Os passos completos (bucket, token de API, acesso público, domínio personalizado, backfill) estão em [DEPLOY.md §11](DEPLOY.md#11-cloudflare-r2-offload-optional).

## Notas de segurança

- Todos os segredos (R2, Cloudflare, palavras-passe de assinatura) são lidos de variáveis de ambiente; o repositório não contém credenciais reais.
- **As chaves privadas de assinatura (`certs/*.keystore`, `certs/app-keys/`) e os dados de runtime (`generated/`) estão excluídos pelo `.gitignore` por padrão — nunca os comita.**
- Cada app Android gerada usa o seu próprio certificado de assinatura independente, o que evita que a impressão digital do certificado seja sinalizada em massa e garante que a mesma app pode ser atualizada in situ.
- As imagens «Sobre» enviadas por criadores são verificadas por decodificação com Pillow, limitadas por tetos de tamanho bruto / píxeis / quantidade, despojadas de metadados e re-codificadas para WebP — nunca são servidas como foram enviadas.
- O texto gerado por utilizadores é escapado como HTML ao renderizar; as rotas de média por app só permitem nomes de ficheiro gerados pelo servidor.

## Licença

[MIT](../LICENSE)
