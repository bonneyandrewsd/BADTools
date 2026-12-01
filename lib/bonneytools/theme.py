# -*- coding: utf-8 -*-
"""Light and dark themes for the dialogs, following Revit's own theme setting.

Each dialog's XAML has a <!--THEME--> marker inside Window.Resources. load() puts the colour
brushes for the current theme there, then the shared control styles from Theme.xaml, and
returns the finished XAML string for forms.WPFWindow(..., literal_string=True).
"""
import io
import os

_HERE = os.path.dirname(__file__)

# Text colours meet WCAG AA (4.5:1) on Bg and Surface; borders around inputs meet 3:1.
PALETTES = {
    "light": {
        "Bg": "#FFFFFF", "Surface": "#F4F6F8", "Hover": "#EBF0F5", "Input": "#FFFFFF",
        "Text": "#1B2733", "Muted": "#56626E", "Faint": "#8C98A4",
        "Border": "#DCE2E8", "BorderStrong": "#8C98A4",
        "Accent": "#1F5F99", "AccentHover": "#174B7A", "OnAccent": "#FFFFFF",
        "AccentText": "#1F5F99", "AccentSoft": "#E8F0F8",
        "WarnBg": "#FFF4DC", "WarnText": "#7A4D00", "Success": "#2A7430", "Danger": "#B3261E",
        "Scroll": "#C3CBD3",
    },
    "dark": {
        "Bg": "#252A31", "Surface": "#2D333B", "Hover": "#343B44", "Input": "#1E2228",
        "Text": "#E8EDF2", "Muted": "#A9B4BF", "Faint": "#7D8893",
        "Border": "#3D4550", "BorderStrong": "#6B7682",
        "Accent": "#4C9BE0", "AccentHover": "#67AEEB", "OnAccent": "#0E1620",
        "AccentText": "#7DB8EC", "AccentSoft": "#1E3A55",
        "WarnBg": "#3A2F17", "WarnText": "#F2C46D", "Success": "#6CC070", "Danger": "#FF8A80",
        "Scroll": "#4E5864",
    },
}


def is_dark():
    """True when Revit is set to its dark theme (Revit 2024+). Light if it can't tell."""
    try:
        from Autodesk.Revit.UI import UITheme, UIThemeManager
        return UIThemeManager.CurrentTheme == UITheme.Dark
    except Exception:
        return False


def _read(path):
    with io.open(path, "r", encoding="utf-8") as f:
        return f.read()


def load(xaml_path, icon_dir, dark=None):
    """The dialog's XAML with the theme's brushes and styles filled in.
    icon_dir: the button folder whose icon.png / icon.dark.png goes in the title bar."""
    dark = is_dark() if dark is None else dark
    palette = PALETTES["dark" if dark else "light"]
    brushes = u"".join(u'<SolidColorBrush x:Key="{}" Color="{}"/>'.format(k, v) for k, v in sorted(palette.items()))
    icon = os.path.join(icon_dir, "icon.dark.png" if dark else "icon.png")
    xaml = _read(xaml_path).replace(u"<!--THEME-->", brushes + _read(os.path.join(_HERE, "Theme.xaml")))
    return xaml.replace(u"__ICON__", icon.replace(u"&", u"&amp;"))


def brush(window, key):
    """A theme colour as a brush, for setting colours from code (e.g. hint text)."""
    return window.FindResource(key)
