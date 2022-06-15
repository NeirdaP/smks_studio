import colorsys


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
HIGHLIGHT_COLOR = INFO_COLOR


def hex_to_rgb(color):
    """
    Converts a hex color to rgb
    :param str color: hex color
    :return: rgb color
    :rtype: tuple(int, int, int)
    """

    if color.startswith("#"):
        color = color[1:]
    rgb = []
    for i in (0, 2, 4):
        decimal = int(color[i:i + 2], 16)
        rgb.append(decimal)

    return tuple(rgb)


def get_luminance_from_hex(color):
    """
    Gets the luminance of a hex color
    :param str color: color to get the luminance from
    :return: luminance (between 0 and 1)
    :rtype: float
    """

    rgb = hex_to_rgb(color)

    hls = colorsys.rgb_to_hls(rgb[0], rgb[1], rgb[2])
    luminance = hls[1] / 255.0
    return luminance



