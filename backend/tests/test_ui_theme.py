"""Theme resolution for Admin > Branding > Look."""
import pytest

from rain.core.config_store import (
    DEFAULT_UI_THEME,
    UI_THEME_BUTTON_RADIUS,
    UI_THEME_CHOICES,
    ConfigStore,
    resolve_ui_theme,
)


def test_default_is_clean():
    assert DEFAULT_UI_THEME == "clean"
    assert resolve_ui_theme({}) == "clean"


@pytest.mark.parametrize("theme", [key for _, key in UI_THEME_CHOICES])
def test_saved_theme_wins(theme):
    assert resolve_ui_theme({"ui_theme": theme, "button_radius": "2px"}) == theme


@pytest.mark.parametrize(("radius", "theme"), [("2px", "straight"), ("999px", "classic")])
def test_legacy_button_radius_keeps_its_look(radius, theme):
    assert resolve_ui_theme({"button_radius": radius}) == theme


def test_unknown_values_fall_back_to_default():
    assert resolve_ui_theme({"ui_theme": "</style>", "button_radius": "1em"}) == "clean"


def test_as_dict_exposes_theme_and_matching_radius():
    store = ConfigStore()
    store._cache = {"button_radius": "2px"}
    branding = store.as_dict()
    assert branding["ui_theme"] == "straight"
    assert branding["button_radius"] == UI_THEME_BUTTON_RADIUS["straight"]

    store._cache = {"ui_theme": "clean"}
    assert store.as_dict()["button_radius"] == "999px"
