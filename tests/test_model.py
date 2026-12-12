import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from framejamb import model  # noqa: E402
from framejamb.cli import build_parser  # noqa: E402

ARC = model.TitlebarStyle(color="#2f343f", backdrop_color="#323843", padding=(0, 3, 0, 3))


def rule(css, selector):
    """Body of the first rule whose selector list ends with ``selector``."""
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    return m.group(1) if m else None


class ThemeCss(unittest.TestCase):
    def css(self, **kw):
        s = model.Settings(**kw).validate()
        return model.theme_css(s, ARC)

    def test_frame_is_padding_not_border(self):
        body = rule(self.css(frame=10), "window.ssd decoration")
        self.assertIn("border-width: 0;", body)
        self.assertIn("padding: 0 10px 10px 10px;", body)

    def test_titlebar_colour_by_default(self):
        css = self.css(frame=6)
        self.assertIn("background-color: #2f343f;", rule(css, "window.ssd decoration"))
        self.assertIn("background-color: #323843;", rule(css, "window.ssd decoration:backdrop"))

    def test_custom_colours(self):
        css = self.css(frame=6, color="#ff00ff", unfocused="#00ffff")
        self.assertIn("#ff00ff", rule(css, "window.ssd decoration"))
        self.assertIn("inset 0 6px #00ffff", rule(css, "window.ssd headerbar.titlebar:backdrop"))

    def test_titlebar_padding_adds_theme_padding(self):
        body = rule(self.css(frame=5), "window.ssd headerbar.titlebar")
        self.assertIn("padding: 5px 8px 0px 8px;", body)

    def test_title_height_sets_min_height_and_compacts_buttons(self):
        css = self.css(frame=0, title=40)
        self.assertIn("min-height: 40px;", rule(css, "window.ssd headerbar.titlebar"))
        self.assertIn("button.titlebutton image", css)

    def test_set_height_is_exact(self):
        css = self.css(frame=4, title=40)
        bar = rule(css, "window.ssd headerbar.titlebar")
        self.assertIn("padding: 4px 7px 0 7px;", bar)       # theme's vertical padding dropped
        self.assertIn("border-bottom-width: 0;", bar)       # e.g. Adwaita's 1 px line
        self.assertIn("margin-top: -100px;", rule(css, "label.title"))

    def test_title_band(self):
        self.assertEqual(model.title_band(model.Settings(frame=20, title=5)), 25)
        self.assertEqual(model.title_band(model.Settings(frame=20, title=5,
                                                         color="#ff00ff")), 5)

    def test_small_title_uses_icon_buttons(self):
        css = self.css(frame=0, title=8)
        self.assertIn("margin-top: -4px;", rule(css, "button.titlebutton image"))
        self.assertIn("margin-bottom: -4px;", rule(css, "button.titlebutton image"))
        self.assertIn("-gtk-icontheme", css)
        self.assertIn(model.CLOSE_DOT, css)

    def test_buttons_grow_into_a_solid_band(self):
        css = self.css(frame=6, title=5)                    # band 11 px: 11 px icons
        self.assertIn("margin-top: -2px;", rule(css, "button.titlebutton image"))
        self.assertIn("margin-bottom: -3px;", rule(css, "button.titlebutton image"))
        btn = rule(css, "window.ssd headerbar.titlebar button.titlebutton")
        self.assertIn("margin-top: -3px;", btn)             # ...counting only 5 px
        self.assertIn("margin-bottom: -3px;", btn)
        self.assertIn("-gtk-icontheme", css)

    def test_band_of_16_or_more_keeps_theme_buttons(self):
        css = self.css(frame=20, title=5)
        self.assertNotIn("-gtk-icontheme", css)
        btn = rule(css, "window.ssd headerbar.titlebar button.titlebutton")
        self.assertIn("margin-top: -6px;", btn)
        self.assertIn("margin-bottom: -5px;", btn)

    def test_separate_colour_keeps_buttons_in_the_bar(self):
        css = self.css(frame=20, title=5, color="#ff00ff", unfocused="#00ffff")
        self.assertIn("margin-top: -5px;", rule(css, "button.titlebutton image"))
        self.assertIn("-gtk-icontheme", css)

    def test_maximised_keeps_the_solid_band(self):
        css = self.css(frame=10, title=5)
        self.assertIn("padding: 5px 3px 5px 3px;",
                      rule(css, "window.ssd.fullscreen headerbar.titlebar:backdrop"))
        css = self.css(frame=10, title=5, color="#ff00ff")
        self.assertIn("padding: 0 3px 0 3px;",
                      rule(css, "window.ssd.fullscreen headerbar.titlebar:backdrop"))

    def test_small_buttons_use_window_control_icons(self):
        css = self.css(frame=0, title=10)
        self.assertIn("window-minimize-symbolic", rule(css, "button.titlebutton.minimize:backdrop:checked"))
        self.assertIn("window-maximize-symbolic", rule(css, "button.titlebutton.maximize:backdrop:checked"))
        self.assertIn("window-close-symbolic", rule(css, "button.titlebutton.close:backdrop:checked"))
        self.assertIn("background-size: 13px 13px;", css)
        self.assertIn(model.CLOSE_DOT, rule(css, "button.titlebutton.close:backdrop:active"))

    def test_odd_deficit_splits_margins(self):
        body = rule(self.css(frame=0, title=5), "button.titlebutton image")
        self.assertIn("margin-top: -5px;", body)
        self.assertIn("margin-bottom: -6px;", body)

    def test_title_of_16_or_more_keeps_theme_buttons(self):
        for t in (16, 30):
            css = self.css(frame=0, title=t)
            self.assertNotIn("-gtk-icontheme", css)
            self.assertIn("margin-top: 0px;", rule(css, "button.titlebutton image"))

    def test_theme_default_title_leaves_height_and_buttons_alone(self):
        css = self.css(frame=6)
        self.assertNotIn("min-height", rule(css, "window.ssd headerbar.titlebar"))
        self.assertNotIn("button.titlebutton", css)

    def test_zero_frame_keeps_theme_corners(self):
        css = self.css(frame=0)
        self.assertNotIn("border-radius", css)
        self.assertNotIn("box-shadow", css)

    def test_maximized_has_no_frame(self):
        css = self.css(frame=12)
        self.assertIn("padding: 0;", rule(css, "window.ssd.fullscreen decoration:backdrop"))
        self.assertIn("padding: 0px 3px 0px 3px;",
                      rule(css, "window.ssd.fullscreen headerbar.titlebar:backdrop"))

    def test_block_is_marked(self):
        css = self.css(frame=6)
        self.assertIn(model.BEGIN_MARK, css)
        self.assertIn(model.END_MARK, css)


class Validation(unittest.TestCase):
    def test_limits(self):
        bad = [dict(frame=-1), dict(frame=model.FRAME_MAX + 1), dict(title=model.TITLE_MIN - 1),
               dict(title=model.TITLE_MAX + 1), dict(color="red"), dict(title_font_size=2),
               dict(title_font_size="huge")]
        for kw in bad:
            with self.subTest(kw=kw), self.assertRaises(model.SettingsError):
                model.Settings(**kw).validate()

    def test_title_zero_means_default(self):
        model.Settings(title=0).validate()

    def test_fit_and_small_titles_are_valid(self):
        model.Settings(title=model.TITLE_MIN, title_font_size=model.FIT).validate()

    def test_round_trip_ignores_unknown_keys(self):
        s = model.Settings(frame=20, title=35, title_font_size=8.0)
        d = s.to_dict()
        d["from_the_future"] = 1
        self.assertEqual(model.Settings.from_dict(d), s)


class UserCss(unittest.TestCase):
    def test_insert_replace_remove(self):
        user = "label { color: red; }\n"
        gtk3, _ = model.csd_css(model.Settings(frame=4), ARC)
        once = model.with_managed(user, gtk3)
        twice = model.with_managed(once, gtk3)
        self.assertEqual(once, twice)
        self.assertEqual(once.count(model.BEGIN_MARK), 1)
        self.assertEqual(model.with_managed(once, ""), user)

    def test_csd_off_or_nothing_to_do_writes_nothing(self):
        self.assertEqual(model.csd_css(model.Settings(frame=4, csd=False), ARC), ("", ""))
        self.assertEqual(model.csd_css(model.Settings(frame=0, title=0), ARC), ("", ""))

    def test_csd_ring_uses_app_headerbar_colour_in_gtk4(self):
        gtk3, gtk4 = model.csd_css(model.Settings(frame=4), ARC)
        self.assertIn(f"0 0 0 4px {ARC.color}", gtk3)
        self.assertIn(f"var(--headerbar-bg-color, {ARC.color})", gtk4)
        _, gtk4 = model.csd_css(model.Settings(frame=4, color="#ff00ff", unfocused="#00ffff"), ARC)
        self.assertNotIn("var(", gtk4)

    def test_csd_title_height_compacts_headerbars(self):
        gtk3, gtk4 = model.csd_css(model.Settings(frame=0, title=10), ARC)
        for css in (gtk3, gtk4):
            self.assertIn("min-height: 10px;", rule(css, "headerbar"))
        self.assertIn("windowcontrols > button", gtk4)


class Snap(unittest.TestCase):
    def test_snap(self):
        self.assertEqual(model.snap(12), 10)
        self.assertEqual(model.snap(13), 15)
        self.assertEqual(model.snap(3, lo=19, hi=100), 19)
        self.assertEqual(model.snap(250, hi=100), 100)


class Cli(unittest.TestCase):
    def test_parse_apply(self):
        a = build_parser().parse_args(
            ["apply", "--frame", "10", "--title", "default", "--color", "FF00ff",
             "--title-font-size", "8", "--no-csd"])
        b = build_parser().parse_args(["apply", "--title", "5", "--title-font-size", "fit"])
        self.assertEqual((b.title, b.title_font_size), (5, model.FIT))
        self.assertEqual((a.frame, a.title, a.color, a.title_font_size, a.csd),
                         (10, 0, "#ff00ff", 8.0, False))




class LegacyNames(unittest.TestCase):
    def test_legacy_theme_names(self):
        from framejamb import desktop
        for n in ("Arc-Dark (Framejamb 3)", "Arc-Dark (Framejamb 3) (switching)",
                  "Framejamb-4af80fd1-9683127532", "Framejamb-4af80fd1-9683127532-b",
                  "Framejamb-revert-12"):
            self.assertTrue(desktop.is_legacy_theme(n), n)
        for n in ("Arc-Dark", "Adwaita", "My (Framejamb) theme", ""):
            self.assertFalse(desktop.is_legacy_theme(n), n)

if __name__ == "__main__":
    unittest.main()


class AtLogin(unittest.TestCase):
    def test_default_and_round_trip(self):
        self.assertTrue(model.Settings().at_login)
        s = model.Settings(at_login=False)
        self.assertFalse(model.Settings.from_dict(s.to_dict()).at_login)

    def test_cli_flags(self):
        p = build_parser()
        self.assertFalse(p.parse_args(["apply", "--no-at-login"]).at_login)
        self.assertTrue(p.parse_args(["apply", "--at-login"]).at_login)
        self.assertIsNone(p.parse_args(["apply"]).at_login)
        self.assertEqual(p.parse_args(["suspend"]).command, "suspend")

