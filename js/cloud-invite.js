(() => {
  const app = location.pathname.split("/")[2];
  const code = new URLSearchParams(location.search).get("invite");
  if (!code || !/^[a-f0-9]{10}$/.test(code)) return;
  const el = document.getElementById("managed-invite");
  if (!el) return;
  el.hidden = false;
  el.textContent =
    (navigator.language.startsWith("zh")
      ? "首次打开时输入邀请码"
      : "Enter this invitation on first launch") +
    " · " +
    code;
  localStorage.setItem("wta-channel-" + app, code);
})();
