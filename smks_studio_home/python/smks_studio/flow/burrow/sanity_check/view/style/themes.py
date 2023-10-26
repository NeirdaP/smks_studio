
"""Hold colors used to style all the GUI elements."""


class UITheme:
    _dark_gray = None
    _mid_gray = None
    _light_gray = None
    _light_red = None
    _dark_red = None
    _green = None
    _orange = None
    _white = None

    @classmethod
    def dark_gray(cls):
        if not cls._dark_gray:
            cls._dark_gray = "#303233"

        return cls._dark_gray

    @classmethod
    def mid_gray(cls):
        if not cls._mid_gray:
            cls._mid_gray = "#474A4C"

        return cls._mid_gray

    @classmethod
    def light_gray(cls):
        if not cls._light_gray:
            cls._light_gray = "#5F6366"

        return cls._light_gray

    @classmethod
    def light_red(cls):
        if not cls._light_red:
            cls._light_red = "#DF5441"

        return cls._light_red

    @classmethod
    def dark_red(cls):
        if not cls._dark_red:
            cls._dark_red = "#AA3F31"

        return cls._dark_red

    @classmethod
    def green(cls):
        if not cls._green:
            cls._green = "#51AA31"

        return cls._green

    @classmethod
    def orange(cls):
        if not cls._orange:
            cls._orange = "#AA7631"

        return cls._orange

    @classmethod
    def white(cls):
        if not cls._white:
            cls._white = "#FFFFFF"

        return cls._white
