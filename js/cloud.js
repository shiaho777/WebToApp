window.WtaCloud = (() => {
  const root = document.getElementById("cloud-console");
  const t = (key) => I18n.t("cloud." + key);
  const label = (key) => () => t(key);
  const historyLinkText = () => (document.dir === "rtl" ? "→ " : "← ") + I18n.t("history.title");
  const localizedText = new WeakMap();
  const tabs = [
    "overview",
    "releases",
    "notices",
    "devices",
    "licenses",
    "operations",
  ];
  const platforms = ["android", "windows", "linux"];
  const platformName = {
    android: "Android",
    windows: "Windows",
    linux: "Linux",
  };
  let app,
    credential,
    helpers,
    data,
    body,
    status,
    epoch = 0;
  let page = "overview";

  function setText(el, text) {
    if (typeof text === "function") {
      localizedText.set(el, text);
      el.dataset.cloudLabel = "";
      el.textContent = text();
    } else {
      el.textContent = text;
      localizedText.delete(el);
      delete el.dataset.cloudLabel;
    }
  }
  window.addEventListener("i18n:changed", () => {
    for (const el of root.querySelectorAll("[data-cloud-label]")) {
      el.textContent = localizedText.get(el)();
    }
  });

  function node(parent, tag, text, cls) {
    const el = document.createElement(tag);
    if (text != null) setText(el, text);
    if (cls) el.className = cls;
    parent.append(el);
    return el;
  }
  function button(parent, text, action, style = "btn-secondary") {
    const el = node(parent, "button", text, style);
    el.type = "button";
    el.onclick = async () => {
      const generation = epoch;
      el.disabled = true;
      try {
        await action();
      } catch (err) {
        if (generation === epoch) message(err.message);
      } finally {
        el.disabled = false;
      }
    };
    return el;
  }
  function card(parent, title, style = "") {
    const box = node(parent, "section", null, "cloud-box " + style);
    node(box, "h2", title);
    return box;
  }
  function field(parent, label, type = "text", initial = "", options) {
    const wrap = node(parent, "label", null, "cloud-field");
    node(wrap, "span", label);
    const input = node(
      wrap,
      options ? "select" : type === "textarea" ? "textarea" : "input",
    );
    if (options)
      for (const [value, name] of options) {
        const option = node(input, "option", name);
        option.value = value;
      }
    else if (type !== "textarea") input.type = type;
    if (initial !== "") input.value = initial;
    return input;
  }
  function list(parent, items, draw) {
    if (!items.length) {
      node(parent, "p", label("empty"), "cloud-muted");
      return;
    }
    for (const item of items)
      draw(node(parent, "div", null, "cloud-item"), item);
  }
  function message(value) {
    setText(status, value);
    status.hidden = !value;
  }
  async function request(id, token, path = "", method = "GET", payload, extra = {}) {
    const res = await fetch(
      "/api/apps/" + encodeURIComponent(id) + "/cloud" + path,
      {
        method,
        cache: "no-store",
        headers: {
          "Content-Type": "application/json",
          "X-Edit-Token": token,
          ...extra,
        },
        body: payload === undefined ? undefined : JSON.stringify(payload),
      },
    );
    const result = await res.json();
    if (!res.ok) {
      const detail =
        typeof result.detail === "string" ? result.detail : t("invalid");
      const err = new Error(detail);
      if (path === "/claim") {
        if (res.status === 403 || res.status === 409) err.message = t("claimDenied");
        if (detail === "Daily limit reached") err.message = t("claimDaily");
        if (detail === "Managed app limit reached") err.message = t("claimLimit");
      }
      err.status = res.status;
      throw err;
    }
    return result;
  }
  function api(...args) {
    return request(app, credential, ...args);
  }
  function claim(id, token) {
    return request(id, token, "/claim", "POST", {});
  }
  async function changed(path, method, value) {
    await api(path, method, value);
    await load();
    message(label("saved"));
  }
  function date(value) {
    return value
      ? new Date(value * 1000).toLocaleDateString(I18n.current)
      : t("unlimited");
  }
  function panelLink(tab) {
    const url = new URL(location.href);
    url.searchParams.set("section", tab);
    history.replaceState(null, "", url);
    page = tab;
    render();
    root.querySelector(".cloud-tab[aria-current]")?.focus({ preventScroll: true });
  }
  function table(parent, columns, rows) {
    const scroller = node(parent, "div", null, "cloud-scroll");
    const tab = node(scroller, "table");
    const head = node(node(tab, "thead"), "tr");
    for (const name of columns) node(head, "th", name).scope = "col";
    const tbody = node(tab, "tbody");
    for (const row of rows) {
      const tr = node(tbody, "tr");
      for (const val of row) node(tr, "td", val);
    }
    if (!rows.length) node(parent, "p", label("empty"), "cloud-muted");
  }
  function aud(parent) {
    const box = node(parent, "details", null, "cloud-audience");
    node(box, "summary", label("audience"));
    const fields = node(box, "div", null, "cloud-grid");
    const platform = field(fields, label("platform"), "text", "", [
      ["", label("all")],
      ...platforms.map((p) => [p, platformName[p]]),
    ]);
    const channel = field(fields, label("channel"), "text", "", [
      ["", label("all")],
      ...data.channels.map((c) => [c.code, c.name]),
    ]);
    const device = field(fields, label("device"), "text", "", [
      ["", label("all")],
      ...data.devices.map((d) => [
        d.device,
        d.device.slice(-8) + " · " + platformName[d.platform],
      ]),
    ]);
    const tag = field(fields, label("tag"));
    const percent = field(fields, label("percent"), "number", "100");
    const max = field(fields, label("oldVersion"), "number");
    return () => ({
      platform: platform.value,
      channel: channel.value,
      device: device.value,
      tag: tag.value.trim(),
      percent: Number(percent.value),
      max_version: Number(max.value) || 2147483647,
    });
  }
  function preview(box, path, read) {
    const stage = node(box, "div", null, "cloud-actions");
    const confirmation = node(box, "div", null, "cloud-preview");
    button(stage, label("preview"), async () => {
      const payload = read();
      const impact = await api(path + "?preview=true", "POST", payload);
      confirmation.replaceChildren();
      node(
        confirmation,
        "p",
        () => t("reach") +
          " · " +
          impact.reachable +
          (impact.required == null
            ? ""
            : " / " + t("requiredUpdate") + " · " + impact.required),
      );
      button(
        confirmation,
        label("publish"),
        async () => {
          if (JSON.stringify(read()) !== JSON.stringify(payload))
            throw new Error(t("previewAgain"));
          await changed(path, "POST", payload);
        },
        "btn-primary",
      );
    });
  }
  function overview() {
    const grid = node(body, "div", null, "cloud-grid cloud-metrics");
    for (const [key, value, tab] of [
      ["devices", data.total_devices, "devices"],
      ["releases", data.releases.filter((r) => r.active).length, "releases"],
      ["diagnostics", data.diagnostics.length, "operations"],
    ]) {
      const metric = button(grid, "", () => panelLink(tab), "cloud-metric");
      node(metric, "strong", String(value));
      node(metric, "span", label(key));
    }
    const next = card(body, label("next"));
    if (!data.builds.length) {
      node(next, "p", label("firstBuild"));
      button(next, label("build"), () => helpers.build(app), "btn-primary");
    } else if (data.diagnostics.length) {
      const d = data.diagnostics[0];
      node(
        next,
        "p",
        () => platformName[d.platform] + " · v" + d.version + " · " + t(d.stage),
      );
      button(next, label("diagnostics"), () => panelLink("operations"));
    } else {
      node(next, "p", label("releaseHint"));
      button(next, label("releases"), () => panelLink("releases"));
    }
    const activity = card(body, label("audit"));
    list(activity, data.audit.slice(0, 6), (row, a) => {
      node(row, "time", () => date(a.happened));
      node(row, "span", a.action === "claim" ? label("claim") : a.action);
    });
  }
  function releases() {
    const editor = card(body, label("release"));
    button(editor, label("build"), () => helpers.build(app));
    if (data.builds.length) {
      const build = field(
        editor,
        label("buildVersion"),
        "text",
        "",
        data.builds.map((b) => [
          b.platform + "/" + b.version,
          platformName[b.platform] + " · " + b.label + " (" + b.version + ")",
        ]),
      );
      const share = node(editor, "output");
      button(editor, label("devicePreview"), async () => {
        const [platform, version] = build.value.split("/");
        const result = await api(
          "/builds/" + version + "/" + platform + "/preview",
          "POST",
          {},
        );
        share.replaceChildren();
        const link = node(
          share,
          "a",
          new URL(result.url, location.origin).href,
        );
        link.href = result.url;
      });
      const notes = field(editor, label("notes"), "textarea");
      const minimum = field(editor, label("minimum"), "number", "0");
      const audience = aud(editor);
      preview(editor, "/releases", () => {
        const [platform, v] = build.value.split("/");
        return {
          platform,
          version: Number(v),
          notes: notes.value,
          minimum: Number(minimum.value),
          audience: audience(),
        };
      });
    }
    list(card(body, label("timeline")), data.releases, (row, r) => {
      node(row, "strong", platformName[r.platform] + " · v" + r.version);
      node(row, "p", r.notes || label("baseline"));
      if (r.active)
        button(row, label("withdraw"), () =>
          changed("/releases/" + r.id, "DELETE"),
        );
      else node(row, "small", label("withdrawn"));
    });
    const drafts = [...new Set(data.builds.map((b) => b.version))].filter(
      (v) => !data.releases.some((r) => r.version === v && r.active),
    );
    if (drafts.length)
      list(card(body, label("drafts")), drafts, (row, v) => {
        node(row, "span", "v" + v);
        button(row, label("remove"), async () => {
          if (await helpers.confirm(t("confirm")))
            await changed("/builds/" + v, "DELETE");
        });
      });
  }
  function notices() {
    const editor = card(body, label("compose"));
    const cols = node(editor, "div", null, "cloud-compose");
    const form = node(cols, "div");
    const sample = node(cols, "aside", null, "cloud-sample");
    node(sample, "small", label("devicePreview"));
    const sampleTitle = node(sample, "strong", data.name);
    const sampleBody = node(sample, "p");
    const title = field(form, label("title"));
    const text = field(form, label("message"), "textarea");
    title.oninput = () => {
      sampleTitle.textContent = title.value || data.name;
    };
    text.oninput = () => {
      sampleBody.textContent = text.value;
    };
    const delivery = node(editor, "div", null, "cloud-grid cloud-delivery");
    const modes = ["inbox", "popup", "system"];
    const mode = field(
      delivery,
      label("delivery"),
      "text",
      "",
      modes.map((k) => [k, label(k)]),
    );
    const rule = field(
      delivery,
      label("rule"),
      "text",
      "",
      ["always", "first", "expiry", "old"].map((k) => [k, label(k)]),
    );
    const times = node(editor, "div", null, "cloud-grid cloud-schedule");
    const starts = field(times, label("starts"), "datetime-local");
    const ends = field(times, label("ends"), "datetime-local");
    const audience = aud(editor);
    preview(editor, "/notices", () => ({
      title: title.value,
      body: text.value,
      mode: mode.value,
      rule: rule.value,
      audience: audience(),
      starts: Date.parse(starts.value) / 1000 || 0,
      ends: Date.parse(ends.value) / 1000 || 0,
    }));
    list(card(body, label("notices")), data.notices, (row, n) => {
      node(row, "strong", n.title);
      node(
        row,
        "small",
        () => [
          t(n.mode),
          date(n.starts),
          t("accepted") + " " + n.accepted,
          t("displayed") + " " + n.displayed,
          t("opened") + " " + n.opened,
        ].join(" · "),
      );
      if (n.active)
        button(row, label("withdraw"), () => changed("/notices/" + n.id, "DELETE"));
    });
  }
  function devices() {
    const group = card(body, label("regions"));
    for (const r of data.regions) {
      const row = node(group, "div", null, "cloud-region");
      node(row, "span", () => {
        if (!r.region) return t("unknown");
        try {
          return new Intl.DisplayNames([I18n.current], { type: "region" }).of(r.region);
        } catch {
          return r.region;
        }
      });
      const meter = node(row, "meter");
      meter.max = Math.max(1, data.total_devices);
      meter.value = r.devices;
      node(row, "span", String(r.devices));
    }
    if (data.country_database) {
      const credit = node(group, "a", "IP Geolocation by DB-IP");
      credit.href = "https://db-ip.com/";
    }
    const box = card(body, label("devices"));
    const query = field(box, label("search"));
    const results = node(box, "div");
    async function filter() {
      const q = query.value.trim();
      const rows = q
        ? (await api("/devices?q=" + encodeURIComponent(q))).devices
        : data.devices;
      if (query.value.trim() !== q) return;
      results.replaceChildren();
      list(results, rows, (row, d) => {
        node(
          row,
          "strong",
          platformName[d.platform] +
            " · v" +
            d.version +
            " · " +
            d.device.slice(-8),
        );
        node(
          row,
          "small",
          () => [
            d.region || t("unknown"),
            d.channel || t("direct"),
            d.code || t("unlicensed"),
            date(d.seen),
            d.subscribed ? t("system") : t("inbox"),
          ].join(" · "),
        );
        const input = field(row, label("tag"), "text", d.tag);
        button(row, label("save"), () =>
          changed("/devices/" + d.device, "POST", { tag: input.value }),
        );
        if (d.code)
          button(row, label("unbind"), () =>
            changed("/codes/" + d.code, "POST", {
              action: "unbind",
              device: d.device,
            }),
          );
      });
    }
    let timer;
    query.oninput = () => {
      clearTimeout(timer);
      timer = setTimeout(() => filter().catch((e) => message(e.message)), 200);
    };
    filter().catch((e) => message(e.message));
  }
  function licenses() {
    const box = card(body, label("licensing"));
    node(box, "p", data.required ? label("activationOn") : label("activationOff"));
    button(box, data.required ? label("disable") : label("enable"), async () => {
      if (await helpers.confirm(t("confirm")))
        await changed("/licensing", "POST", { enabled: !data.required });
    });
    const issue = card(body, label("issue"));
    const grid = node(issue, "div", null, "cloud-grid cloud-codes");
    const kind = field(
      grid,
      label("kind"),
      "text",
      "",
      ["trial", "standard", "internal"].map((k) => [k, label(k)]),
    );
    const count = field(grid, label("quantity"), "number", "1"),
      slots = field(grid, label("slots"), "number", "1"),
      days = field(grid, label("days"), "number", "30");
    button(
      issue,
      label("issue"),
      async () => {
        const result = await api("/codes", "POST", {
          kind: kind.value,
          count: +count.value,
          slots: +slots.value,
          days: +days.value,
        });
        await load();
        const fresh = card(body, label("copyCodes"));
        const output = node(fresh, "textarea");
        output.readOnly = true;
        output.value = result.codes.join("\n");
        output.select();
        fresh.scrollIntoView({ block: "center" });
      },
      "btn-primary",
    );
    list(card(body, label("licenses")), data.codes, (row, c) => {
      node(row, "strong", () => "•••• " + c.id + " · " + t(c.kind));
      node(
        row,
        "small",
        () => c.used +
          "/" +
          c.slots +
          " · " +
          date(c.expires) +
          " · " +
          (c.paused ? t("paused") : t("active")),
      );
      button(row, c.paused ? label("resume") : label("pause"), () =>
        changed("/codes/" + c.id, "POST", {
          action: c.paused ? "resume" : "pause",
        }),
      );
      const extend = field(row, label("days"), "number", "30");
      button(row, label("extend"), () =>
        changed("/codes/" + c.id, "POST", {
          action: "extend",
          days: Number(extend.value),
        }),
      );
    });
  }
  function operations() {
    const channels = card(body, label("channels"));
    const name = field(channels, label("channel")),
      days = field(channels, label("days"), "number", "30");
    button(channels, label("create"), () =>
      changed("/channels", "POST", {
        name: name.value,
        days: Number(days.value),
      }),
    );
    list(channels, data.channels, (row, c) => {
      node(row, "strong", c.name);
      const link = node(row, "a", c.code);
      link.href = "/a/" + app + "/invite/" + c.code;
      node(
        row,
        "small",
        () => [
          t("visits") + " " + c.visits,
          t("downloads") + " " + c.downloads,
          t("devices") + " " + c.installs,
          t("activated") + " " + c.activated,
          t("upgraded") + " " + c.upgraded,
        ].join(" · "),
      );
      if (c.active)
        button(row, label("withdraw"), () =>
          changed("/channels/" + c.code, "DELETE"),
        );
    });
    const dns = card(body, label("domains"));
    const url = field(dns, label("website"), "url", data.target);
    const testDevice = field(dns, label("device"), "text", "", [
      ["", label("all")],
      ...data.devices.map((d) => [
        d.device,
        platformName[d.platform] + " · " + d.device.slice(-8),
      ]),
    ]);
    const proof = node(dns, "output");
    button(dns, label("verifyFile"), async () => {
      const r = await api("/domains", "POST", { url: url.value });
      proof.textContent = r.file + "\n" + r.content;
    });
    button(dns, label("verify"), () =>
      changed("/domains/verify", "POST", { url: url.value }),
    );
    button(dns, label("switchTarget"), async () => {
      if (await helpers.confirm(url.value))
        await changed("/target", "POST", {
          url: url.value,
          device: testDevice.value,
        });
    });
    button(dns, label("restore"), () =>
      changed("/target", "POST", { url: data.original }),
    );
    button(dns, label("siteKey"), async () => {
      if (await helpers.confirm(t("confirm")))
        proof.textContent = (await api("/site-key", "POST", {})).key;
    });
    const diagnostics = card(body, label("diagnostics"));
    table(
      diagnostics,
      [label("reference"), label("stage"), label("device"), label("message")],
      data.diagnostics.map((d) => [
        d.ref,
        label(d.stage),
        platformName[d.platform] + " · " + d.device.slice(-8),
        d.note,
      ]),
    );
    const retire = card(body, label("retire"));
    const confirmation = field(retire, () => t("typeId") + " · " + app);
    button(retire, label("retire"), async () => {
      if (confirmation.value !== app) throw new Error(t("typeId"));
      if (await helpers.confirm(t("confirm"))) {
        await api("", "DELETE", undefined, { "X-Confirm-Retire": app });
        WtaPages.go("?view=history");
      }
    });
  }
  function render() {
    root.replaceChildren();
    const header = node(root, "header", null, "cloud-head");
    const back = node(header, "a", historyLinkText);
    back.href = "?view=history";
    back.dataset.viewLink = "";
    node(header, "h1", data.name || app, "page-heading");
    const publicLink = node(header, "a", label("downloadPage"));
    publicLink.href = "/a/" + app;
    const nav = node(root, "nav", null, "cloud-tabs");
    nav.dataset.i18nAriaLabel = "cloud.manage";
    nav.setAttribute("aria-label", t("manage"));
    for (const tab of tabs) {
      const b = button(nav, label(tab), () => panelLink(tab), "cloud-tab");
      if (tab === page) b.setAttribute("aria-current", "page");
    }
    status = node(root, "output", null, "cloud-status");
    status.hidden = true;
    status.setAttribute("aria-live", "polite");
    body = node(root, "div", null, "cloud-body");
    ({ overview, releases, notices, devices, licenses, operations })[page]();
  }
  async function load() {
    const current = ++epoch;
    try {
      const result = await api();
      if (current !== epoch) return;
      if (result.managed === false) {
        if (!root.hidden) location.replace("?view=history");
        return;
      }
      data = result;
      render();
    } catch (err) {
      if (current !== epoch) return;
      root.replaceChildren();
      const box = card(root, err.status === 403 ? label("recover") : label("manage"));
      const back = node(box, "a", historyLinkText);
      back.href = "?view=history";
      back.dataset.viewLink = "";
      if (err.status === 403) {
        const recovery = field(box, label("recovery"));
        button(box, label("recover"), async () => {
          const result = await api("/recover", "POST", {
            code: recovery.value.trim(),
          });
          helpers.save(app, result.edit_token);
          credential = result.edit_token;
          await load();
        });
      } else node(box, "p", err.message);
      status = node(box, "output");
      status.setAttribute("aria-live", "polite");
    }
  }
  function start(context) {
    root.replaceChildren();
    helpers = context;
    const params = new URLSearchParams(location.search);
    app = params.get("app") || "";
    if (!/^[A-Za-z0-9_-]{4,64}$/.test(app)) {
      node(root, "p", label("invalid"));
      return;
    }
    credential = context.token(app);
    page = tabs.includes(params.get("section"))
      ? params.get("section")
      : "overview";
    load();
  }
  return { start, claim };
})();
