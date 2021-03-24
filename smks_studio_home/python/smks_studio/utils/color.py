def rgb_to_hex(color):
    return (color[0] << 24) + (color[1] << 16) + (color[2] << 8)


hex_from_rgb = rgb_to_hex

VALID_COLOR = "#5F8"
ERROR_COLOR = "#F05656"
WARNING_COLOR = "#F0A056"
