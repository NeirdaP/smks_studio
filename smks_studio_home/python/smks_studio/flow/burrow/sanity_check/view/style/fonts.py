from qtpy import QtGui


class FontsGUI:
    _category_font = None
    _check_font = None
    _title_font = None
    _log_font = None

    @staticmethod
    def default_message():
        return "All fonts initialized."

    @classmethod
    def category_font(cls):
        if not cls._category_font:
            cls._category_font = QtGui.QFont()
            cls._category_font.setPointSize(10)
            cls._category_font.setBold(True)
        return cls._category_font

    @classmethod
    def check_font(cls):
        if not cls._check_font:
            cls._check_font = QtGui.QFont()
            cls._check_font.setPointSize(10)
        return cls._check_font

    @classmethod
    def title_font(cls):
        if not cls._title_font:
            cls._title_font = QtGui.QFont()
            cls._title_font.setPointSize(40)
            cls._title_font.setBold(True)
        return cls._check_font

    @classmethod
    def log_font(cls):
        if not cls._log_font:
            cls._log_font = QtGui.QFont()
            cls._log_font.setPointSize(8)
            cls._log_font.setBold(True)
        return cls._log_font
