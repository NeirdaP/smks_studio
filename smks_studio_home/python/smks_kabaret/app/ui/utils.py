from kabaret.app import resources
from qtpy import QtWidgets
from six import string_types as basestring


def get_default_font(level=0):
    font = QtWidgets.QApplication.font()
    font.setPointSizeF(font.pointSizeF() * (1 + level / 10))
    return font


def _get_icon(icon_name, resource_folder="icons.gui", for_widget=None):
    if isinstance(icon_name, basestring):
        icon_ref = (resource_folder, icon_name)
    else:
        icon_ref = icon_name
    try:
        icon = resources.get_icon(icon_ref, for_widget)
    except resources.NotFoundError:
        return None
    return icon
