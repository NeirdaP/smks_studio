from ..utils import get_fusion_object, get_resolve_object


def make_vertical_layout(ui, layout_id, ui_children, spacing=2):
    ui = get_fusion_object().UIManager
    v_dict = dict(ID=layout_id)

    i = 1
    for child in ui_children:
        v_dict[i] = child
        v_dict[i+1] = ui.VGap(spacing)
        i += 2

    return ui.VGroup(v_dict)


def make_horizontal_layout(ui, layout_id, ui_children, spacing=2):
    ui = get_fusion_object().UIManager
    h_dict = dict(ID=layout_id)

    i = 1
    for child in ui_children:
        h_dict[i] = child
        h_dict[i+1] = ui.HGap(spacing)
        i += 2

    return ui.HGroup(h_dict)

