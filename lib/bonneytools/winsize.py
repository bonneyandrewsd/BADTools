# -*- coding: utf-8 -*-
"""Tool windows open at the smallest size where everything shows, can't be made smaller than that, and come
back at the size the person last left them (per user, in pyRevit's config).

The smallest height is measured from the window's own content each time it opens, so it stays right when the
window changes. Size only, not position: a window remembered on a second monitor that is gone would open off-screen.
"""

SECTION = "BADTools_windows"
LIST_HEIGHT = 140   # a scrolling list's smallest useful height (about five rows) when finding the window's smallest size


def text(width, height):
    return "{}x{}".format(int(round(width)), int(round(height)))


def fit(saved, minimum, screen):
    """'1300x900' -> (w, h) kept between the window's minimum and the screen. Nothing usable saved: the minimum."""
    try:
        w, h = [int(v) for v in saved.split("x")]
    except (AttributeError, ValueError):
        w, h = minimum
    return (min(max(w, minimum[0]), screen[0]), min(max(h, minimum[1]), screen[1]))


def _content_height(window, lists):
    """Height the content needs at the window's minimum width, with each scrolling list at LIST_HEIGHT."""
    from System.Windows import Size
    saved = [(el, el.Height) for el in lists]
    try:
        for el in lists:
            el.Height = LIST_HEIGHT
        window.Content.Measure(Size(window.MinWidth, float("inf")))
        return window.Content.DesiredSize.Height
    finally:
        for el, height in saved:
            el.Height = height


def remember(window, key, lists=()):
    """Call after the window is built and filled. `lists`: the elements that scroll and may be any height."""
    from pyrevit import script
    from System.Windows import SizeToContent, SystemParameters, WindowState
    config = script.get_config(SECTION)
    area = SystemParameters.WorkArea
    window.MinHeight = max(window.MinHeight, _content_height(window, lists))
    width, height = fit(config.get_option(key, ""), (window.MinWidth, window.MinHeight), (area.Width, area.Height))
    window.MinWidth, window.MinHeight = min(window.MinWidth, width), min(window.MinHeight, height)
    window.Width = width
    if window.SizeToContent != SizeToContent.Height:   # those windows grow to fit their content themselves
        window.Height = height

    def save(sender, args):
        if window.IsLoaded and window.WindowState == WindowState.Normal:   # never shown: nothing to remember
            setattr(config, key, text(window.ActualWidth, window.ActualHeight))
            script.save_config()
    window.Closing += save
