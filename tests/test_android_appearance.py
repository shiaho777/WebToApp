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


def test_immersive_layout_passes_cutout_and_transient_bars_to_webview():
    layout = ACTIVITY_JAVA.split("setDecorFitsSystemWindows(false);", 1)[1]
    listener = layout.split("else if (config.immersiveFullscreen)", 1)[0]
    assert (
        "int handled = WindowInsets.Type.ime(); "
        "if (!config.immersiveFullscreen) { "
        "handled |= WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout(); } "
        "android.graphics.Insets edges = insets.getInsets(handled);"
    ) in " ".join(listener.split())
    assert "new WindowInsets.Builder(insets)" in listener
    assert listener.count(".setInsets(") == 1
    assert ".setDisplayCutout(" not in listener


def test_immersive_cutout_mode_matches_android_version():
    immersive = ACTIVITY_JAVA.split("private void applyImmersiveMode()", 1)[1].split("private boolean handleNavigation", 1)[0]
    guarded = immersive.split("if (config == null || !config.immersiveFullscreen) return;", 1)[1]
    cutout = guarded.split("if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P)", 1)[1]
    assert (
        "Build.VERSION.SDK_INT >= Build.VERSION_CODES.R "
        "? WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS "
        ": WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES"
    ) in " ".join(cutout.split())
    assert cutout.index("attrs.layoutInDisplayCutoutMode = mode;") < cutout.index("window.setAttributes(attrs);")
