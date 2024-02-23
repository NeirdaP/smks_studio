"""
https://www.color-blindness.com/color-name-hue/ to find color names
"""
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
REMOVE_COLOR = "#dc3545"
ERROR_COLOR = "#F05656"
WARNING_COLOR = "#ffc107"
WARNING_DARK_COLOR = "#992d07"
SUCCESS_COLOR = "#28a745"
PRIMARY_COLOR = "#007bff"
SECONDARY_COLOR = "#6c757d"
INFO_COLOR = "#17a2b8"
HIGHLIGHT_COLOR = INFO_COLOR

GREEN_BUTTON_COLOR = "#57ae72"
RED_BUTTON_COLOR = ERROR_COLOR
ORANGE_BUTTON_COLOR = "#eeb107"
LIGHT_ORANGE_BUTTON_COLOR = "#cf9e16"
GRAY_BUTTON_COLOR = "#4d4d4d"

# BLUE
MIDNIGHT_EXPRESS = "#1E1E32"  # rgb(30, 30, 50) Hue: Blue
BLACK_ROCK = "#323246"  # rgb(50, 50, 70) Hue: Blue
LICORICE = "#323250"  # rgb(50, 50, 80) Hue: Blue
GOVERNOR_BAY = "#575993"  # rgb(90, 90, 150) Hue: Blue
POSEIDON = "#133955"  # rgb (19, 57, 85) Hue: Blue
COMET = "#505078"

# VIOLET
VALHALLA = "#28283C"  # rgb(40, 40, 60) Hue: Violet
GUN_POWDER = "#46465A"  # rgb(70, 70, 90) Hue: Violet

# YELLOW
LIGHT_YELLOW = "#FFFFE0"  # rgb(255, 255, 224) Hue: Yellow

# GREEN
FOREST_GREEN = "#228B22"  # rgb(34, 139, 34) Hue: Green
SEA_GREEN = "#2E8B57"  # rgb(46, 139, 87) Hue: Green

# RED
COGNAC = "#A0503C"  # rgb(160, 80, 60) Hue: Red

# BROWN
BURNT_UMBER = "#82321E"  # rgb(130, 50, 30) Hue: Brown

# ORANGE
BOURBON = "#B4643C"  # rgb(180, 100, 60) Hue: Orange
SUPERNOVA = "#FFB432" # rgb(255, 180, 50) Hue: Orange / Yellow

# WHITE
WHITE = "#FFFFFF"  # rgb(255, 255, 255) Hue: White
SILVER_CHALICE = "#AAAAAA"  # rgb(170, 170, 170) Hue: Light Grey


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



