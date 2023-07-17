from qtpy import QtWidgets


def get_default_font(level=0):
    font = QtWidgets.QApplication.font()
    font.setPointSize(font.size() * (1 + level / 10))
    return font
