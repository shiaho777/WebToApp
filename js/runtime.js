(() => {
  const params = new URLSearchParams(location.search);
  const app = location.pathname.split("/")[2];
  const platform = params.get("platform");
  const version = Number(params.get("version"));
  const storage = "wta-install-" + app + "-" + platform;
  const content = document.getElementById("runtime-content");
  const t = (key) => I18n.t("cloud." + key);
  const fragment = new URLSearchParams(location.hash.slice(1));
  let token = fragment.get("installation") || localStorage.getItem(storage);
  if (!token || !/^[0-9a-f]{64}$/.test(token)) {
    token = Array.from(crypto.getRandomValues(new Uint8Array(32)), (n) =>
      n.toString(16).padStart(2, "0"),
    ).join("");
  }
  localStorage.setItem(storage, token);
  if (location.hash)
    history.replaceState(null, "", location.pathname + location.search);
  if ("serviceWorker" in navigator)
    navigator.serviceWorker
      .register("./runtime-worker", { scope: "./runtime" })
      .catch(() => {});

  function element(tag, text, parent = content) {
    const el = document.createElement(tag);
    el.textContent = text;
    parent.append(el);
    return el;
  }
  function button(text, action, primary = false) {
    const el = element("button", text);
    el.type = "button";
    el.className = primary ? "btn-primary" : "btn-secondary";
    el.addEventListener("click", async (event) => {
      el.disabled = true;
      try {
        await action(event);
      } catch (err) {
        element("p", err.message);
      } finally {
        el.disabled = false;
      }
    });
    return el;
  }
  async function api(path, body) {
    const res = await fetch("/api/apps/" + app + "/runtime/" + path, {
      method: "POST",
      credentials: "omit",
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer " + token,
      },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(8000),
    });
    if (!res.ok) {
      const info = await res.json().catch(() => ({}));
      const error = new Error(
        typeof info.detail === "string" ? info.detail : String(res.status),
      );
      error.status = res.status;
      throw error;
    }
    return res.json();
  }
  function openUrl(raw) {
    const url = new URL(raw, location.origin);
    if (["https:", "http:"].includes(url.protocol)) location.replace(url.href);
  }
  function input(parent, description) {
    const field = element("label", description, parent);
    field.className = "cloud-field";
    return element("input", "", field);
  }
  function help() {
    const section = element("details", "");
    element("summary", t("help"), section);
    const stage = element("select", "", section);
    for (const [key, name] of [
      ["startup", t("startup")],
      ["update", t("update")],
      ["activation", t("activation")],
      ["site", t("site")],
    ]) {
      const option = element("option", name, stage);
      option.value = key;
    }
    const note = input(section, t("describe"));
    note.maxLength = 240;
    element(
      "p",
      platform + " · v" + version + " · " + t("includesId"),
      section,
    );
    const send = button(t("sendReport"), async () => {
      const result = await api("diagnostics", {
        stage: stage.value,
        note: note.value,
      });
      element("p", t("reference") + " · " + result.reference, section);
      send.hidden = true;
    });
    section.append(send);
  }
  async function enter(policy, offline) {
    if (policy.license.required && !policy.license.active) {
      show(policy, offline);
      return;
    }
    if (offline && !policy.site_auth) {
      openUrl(policy.target);
      return;
    }
    const result = await api("launch", {});
    openUrl(result.url);
  }
  function activation(policy) {
    element("h2", t("activateDevice"));
    const code = input(content, t("code"));
    code.autocomplete = "off";
    button(
      t("activate"),
      async () => {
        const result = await api("redeem", { code: code.value.trim() });
        if (result.transfer) {
          element("p", t("replace"));
          for (const d of result.transfer)
            button(d.platform + " · " + d.device.slice(-8), async () => {
              await api("redeem", {
                code: code.value.trim(),
                replace_device: d.device,
              });
              await refresh();
            });
        } else await refresh();
      },
      "btn-primary",
    );
    help();
  }
  function show(policy, offline = false) {
    content.replaceChildren();
    document.getElementById("app-name").textContent = policy.name;
    document.title = policy.name;
    const next = policy.update;
    if (
      next &&
      (next.required ||
        localStorage.getItem(storage + "-skip") !== String(next.version))
    ) {
      element("h2", next.required ? t("requiredUpdate") : t("available"));
      element("p", next.notes);
      button(t("updatePage"), () => openUrl(next.page || next.url), true);
      button(t("checkAgain"), refresh);
      if (next.required) {
        help();
        return;
      }
      button(t("skip"), () => {
        localStorage.setItem(storage + "-skip", String(next.version));
        if (policy.license.required && !policy.license.active)
          activation(policy);
        else return enter(policy, offline);
      });
      button(t("later"), () => {
        if (policy.license.required && !policy.license.active)
          activation(policy);
        else return enter(policy, offline);
      });
      return;
    }
    if (policy.license.required && !policy.license.active) {
      activation(policy);
      return;
    }
    const messages = policy.messages || [];
    const selected = messages.find(
      (message) => message.id === Number(params.get("notice")),
    );
    if (selected && !selected.opened && !offline)
      api("receipt", { notice: selected.id, state: "opened" }).catch(() => {});
    if (
      params.get("panel") ||
      messages.some((m) => !m.displayed && m.mode === "popup")
    ) {
      const visible = params.get("panel")
        ? selected
          ? [selected, ...messages.filter((message) => message !== selected)]
          : messages
        : messages
            .filter((m) => !m.displayed && m.mode === "popup")
            .slice(0, 1);
      for (const m of visible) {
        element("h2", m.title);
        element("p", m.body);
        api("receipt", { notice: m.id, state: "displayed" }).catch(() => {});
        if (!m.opened)
          button(t("read"), async (event) => {
            await api("receipt", { notice: m.id, state: "opened" });
            event.currentTarget?.remove();
            refresh();
          });
      }
      element("p", t("device") + " · " + policy.device);
      if (platform === "android" && window.WebToApp) {
        button(policy.subscribed ? t("pushOff") : t("pushOn"), async () => {
          location.href = policy.subscribed
            ? "wta-cloud:disable"
            : "wta-cloud:enable";
          for (let attempt = 0; attempt < 12; attempt++) {
            await new Promise((resolve) => setTimeout(resolve, 2000));
            const next = await api("check-in", { platform, version });
            if (next.subscribed !== policy.subscribed) {
              show(next);
              return;
            }
          }
          await refresh();
        });
      }
      button(t("openApp"), () => enter(policy, offline), true);
      if (policy.subscribed)
        button(t("testPush"), async () => {
          await api("test-notification", {});
          element("p", t("queued"));
        });
      if (policy.license.active) {
        element(
          "p",
          t("license") +
            " · " +
            (policy.license.expires
              ? new Date(policy.license.expires * 1000).toLocaleDateString()
              : t("unlimited")),
        );
        button(t("unbind"), async () => {
          if (confirm(t("confirmUnbind"))) {
            await api("unbind", {});
            await refresh();
          }
        });
      }
      const channel = input(content, t("inviteCode"));
      button(t("applyInvite"), async () => {
        await api("channel", { code: channel.value.trim() });
        channel.disabled = true;
      });
      help();
    } else
      enter(policy, offline).catch((err) => {
        element("p", err.message);
        button(t("retry"), refresh);
        help();
      });
  }
  async function offlinePolicy() {
    const lease = JSON.parse(localStorage.getItem(storage + "-lease"));
    if (!lease) return null;
    const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
    const publicKey = await crypto.subtle.importKey(
      "raw",
      bytes(lease.public_key),
      "Ed25519",
      false,
      ["verify"],
    );
    if (
      !(await crypto.subtle.verify(
        "Ed25519",
        publicKey,
        bytes(lease.signature),
        bytes(lease.payload),
      ))
    )
      return null;
    const policy = JSON.parse(new TextDecoder().decode(bytes(lease.payload)));
    const hash = Array.from(
      new Uint8Array(
        await crypto.subtle.digest("SHA-256", new TextEncoder().encode(token)),
      ),
      (n) => n.toString(16).padStart(2, "0"),
    ).join("");
    return policy.device === hash.slice(0, 24) &&
      policy.platform === platform &&
      policy.installed_version === version &&
      policy.valid_until > Date.now() / 1000
      ? policy
      : null;
  }
  async function refresh() {
    content.setAttribute("aria-busy", "true");
    try {
      const pendingChannel = localStorage.getItem("wta-channel-" + app) || "";
      const policy = await api("check-in", {
        platform,
        version,
        channel: pendingChannel,
      });
      localStorage.setItem(storage + "-lease", JSON.stringify(policy.lease));
      show(policy);
    } catch (error) {
      const saved =
        !error.status || error.status >= 500
          ? await offlinePolicy().catch(() => null)
          : null;
      if (saved) {
        show(saved, true);
      } else {
        content.replaceChildren();
        element("p", error.status === 410 ? t("retired") : t("offline"));
        button(t("retry"), refresh, true);
      }
    } finally {
      content.removeAttribute("aria-busy");
    }
  }
  I18n.loadLanguage(I18n.current).then(refresh, refresh);
})();
