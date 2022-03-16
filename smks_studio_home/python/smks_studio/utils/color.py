def rgb_to_hex(color):
    return (color[0] << 24) + (color[1] << 16) + (color[2] << 8)

def reverse_QColor(color):
    """

    :param qtpy.QtGui.QColor color:
    :return:
    """
    from qtpy.QtGui import QColor
    r = 255 - color.red()
    g = 255 - color.green()
    b = 255 - color.blue()
    return QColor(r, g, b)


hex_from_rgb = rgb_to_hex

VALID_COLOR = "#28a745"
ERROR_COLOR = "#dc3545"
WARNING_COLOR = "#ffc107"
PRIMARY_COLOR = "#007bff"
SECONDARY_COLOR = "#6c757d"
INFO_COLOR = "#17a2b8"
