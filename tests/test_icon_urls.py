from server.icon_urls import app_icon_url


def test_local_icon_wins(tmp_path):
    app_dir = tmp_path / "app1"
    app_dir.mkdir()
    (app_dir / "icon.png").write_bytes(b"png")
    assert app_icon_url("app1", "https://example.com", tmp_path) == "/a/app1/icon.png"


def test_missing_icon_uses_site_favicon(tmp_path):
    assert app_icon_url("app1", "https://example.com/path", tmp_path) == (
        "https://www.google.com/s2/favicons?domain=example.com&sz=128"
    )


def test_favicon_host_ignores_port_and_path(tmp_path):
    assert app_icon_url("app1", "http://nas.local:5000/admin", tmp_path, size=512) == (
        "https://www.google.com/s2/favicons?domain=nas.local&sz=512"
    )


def test_missing_icon_without_host_returns_none(tmp_path):
    assert app_icon_url("app1", "", tmp_path) is None
    assert app_icon_url("app1", "not a url", tmp_path) is None
