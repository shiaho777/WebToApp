import json

import pytest

from server.engine.apk_builder import ACTIVITY_JAVA, MANIFEST_XML, THEME_RESOURCES, ApkBuilder
from server.engine.distiller import Distiller


@pytest.mark.parametrize(("options", "expected"), [
    ({}, "system"),
    ({"android-appearance": "system"}, "system"),
    ({"android-appearance": "light"}, "light"),
    ({"android-appearance": "dark"}, "dark"),
    ({"android_appearance": "light"}, "light"),
    ({"android-appearance": "auto"}, "system"),
    ({"android-appearance": ["dark"]}, "system"),
])
def test_android_appearance_in_recipe_and_apk(options, expected):
    features = Distiller()._feature_options(options)
    assert features["android-appearance"] == expected
    config = json.loads(ApkBuilder()._config_json("https://example.test/", features))
    assert config["appearance"] == expected


def test_android_appearance_uses_day_night_resources(monkeypatch):
    assert 'android:theme="@style/WebToApp"' in MANIFEST_XML
    assert "Theme.Material.Light.NoActionBar" in THEME_RESOURCES["values"]
    assert "Theme.Material.NoActionBar" in THEME_RESOURCES["values-night"]
    webview = ACTIVITY_JAVA.index("webView = new WebView(this)")
    assert ACTIVITY_JAVA.index("config = loadConfig()") < webview
    for theme in ("Theme_Material_Light_NoActionBar", "Theme_Material_NoActionBar"):
        assert ACTIVITY_JAVA.index(f"setTheme(android.R.style.{theme})") < webview
    revision = ApkBuilder._template_revision()
    monkeypatch.setitem(THEME_RESOURCES, "values-night", THEME_RESOURCES["values"])
    assert ApkBuilder._template_revision() != revision
