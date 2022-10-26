import os


def make_vertical_layout(ui, layout_id, ui_children, spacing=10, margin=0, **kwargs):
    h_dict = dict(ID=layout_id, Spacing=spacing, **kwargs)
    if margin:
        ui_children = [ui.VGap(margin)] + ui_children
    return ui.VGroup(h_dict, ui_children)


def make_horizontal_layout(ui, layout_id, ui_children, spacing=10, margin=0, **kwargs):
    h_dict = dict(ID=layout_id, Spacing=spacing, **kwargs)
    if margin:
        ui_children = [ui.HGap(margin)] + ui_children
    return ui.HGroup(h_dict, ui_children)


def get_resolve_stylesheet():
    with open(os.path.join(os.path.dirname(__file__), "resolve_stylesheet.css")) as fp:
        return fp.read()
