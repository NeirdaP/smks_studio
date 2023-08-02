from qtpy.QtWidgets import QLabel
from qtpy import QtWidgets, QtGui, QtCore


class UIColors:
    dark_gray = "#303233"
    mid_gray = "#474A4C"
    light_gray = "#5F6366"
    light_red = "#DF5441"
    dark_red = "#AA3F31"
    green = "#51AA31"
    orange = "#AA7631"


class UIFonts:
    category_font = QtGui.QFont()
    category_font.setPointSize(10)
    category_font.setBold(True)

    check_font = QtGui.QFont()
    check_font.setPointSize(10)

    log_font = QtGui.QFont()
    log_font.setPointSize(8)
    log_font.setBold(True)


class SanityButton(QtWidgets.QPushButton):

    def __init__(self, text, parent=None):
        super().__init__(parent)

        self.setText(text)
        self.setStyleSheet(
            """
            QPushButton {{
                background-color: {base_color};
                border-radius: 5px;
                font: bold 12px;
                padding: 5px;
            }}
            QPushButton:hover {{
                background-color: {hover_color};
            }}
            QPushButton:pressed {{
                background-color: {pressed_color};
            }}
            """.format(
                base_color=UIColors.dark_gray,
                hover_color=UIColors.light_gray,
                pressed_color=UIColors.mid_gray
            )
        )


class SanityResetButton(SanityButton):

    def __init__(self, text, parent=None):
        super().__init__(text, parent)

        base_style_sheet = self.styleSheet()
        self.setStyleSheet(
            base_style_sheet +
            """
            QPushButton:hover {{
                background-color: {warning};
            }}
            QPushButton:pressed {{
                background-color: {pressed_warning};
            }}
            """.format(
                warning=UIColors.light_red,
                pressed_warning=UIColors.dark_red
            )
        )


class LongOperation(QtCore.QThread):
    """
    Use to long operation
    """
    info = QtCore.Signal(int)  # update on progress

    def __init__(self, parent=None):
        super().__init__(parent)


def singleton(class_):
    """
    Define a singleton
    """
    instances = {}

    def getinstance(*args, delete_old=False, **kwargs):
        if instances.get(class_):
            instances[class_].deleteLater()
        instances[class_] = class_(*args, **kwargs)
        return instances[class_]

    return getinstance


@singleton
class SanityUI(QtWidgets.QDialog):

    def __init__(self, sanity_check_model, parent=None):
        """
        :param sanity_check_model:
        """
        super().__init__(parent)
        self.sanity_check_model = sanity_check_model
        self.__init_ui()

    def __init_ui(self):
        self.setWindowTitle("Sanity Checks")
        self.setMinimumSize(500, 500)
        self.vertical = QtWidgets.QHBoxLayout(self)
        self.link_list()

    def link_list(self):
        for cat in self.sanity_check_model.categories:
            self.vertical.addWidget(Link(self.clickable, cat.name, self))
            for sanity in cat.all_sanity:
                self.vertical.addWidget(Link(self.clickable, sanity.name, self))

    def clickable(self, name):
        import maya.cmds as cmds
        cmds.sphere(r=10)
        print(name)


class Link(QLabel):

    def __init__(self, when_clicked, text, parent=None):
        super().__init__("<a href=\".\">"+text+"</a>", parent)
        self.name = text
        self._when_clicked = when_clicked

    def mouseReleaseEvent(self, event):
        self._when_clicked(self.name)

