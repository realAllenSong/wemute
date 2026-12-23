"""The installer window (dmgbuild): Wemute on the left, Applications on the right."""
import os.path

app = defines["app"]  # noqa: F821 - dmgbuild provides `defines`
root = defines["root"]  # noqa: F821

format = "UDZO"
filesystem = "HFS+"
files = [app]
symlinks = {"Applications": "/Applications"}
badge_icon = os.path.join(app, "Contents/Resources", defines["icon"])  # noqa: F821
background = os.path.join(root, "packaging/dmg-background.tiff")
window_rect = ((240, 180), (660, 448))
default_view = "icon-view"
show_toolbar = show_sidebar = show_status_bar = show_tab_view = show_pathbar = False
include_icon_view_settings = True
arrange_by = None
label_pos = "bottom"
icon_size = 112
text_size = 13
icon_locations = {"Wemute.app": (170, 190), "Applications": (490, 190)}
