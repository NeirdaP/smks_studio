from qtpy import QtWidgets, QtGui

"""
Hold common widgets used multiple times in various part of the sanity check's GUI.
"""


class ButtonModel(QtWidgets.QPushButton):

    def __init__(self, title=None, icon=None, parent=None):
        """Generate basic button model.

        :param title: Define the actual title of the button, default to None
        :type title: str
        :param icon: The icon object to inject, default to None
        :type icon: QPixmap
        """
        super().__init__(parent=parent)

        self.title = title
        self.icon = icon

        self._build_ui()

    def _build_ui(self):
        self.setText(self.title)

        if self.icon:
            self.setIcon(QtGui.QIcon(self.icon))


class LineModel(QtWidgets.QFrame):

    def __init__(self, orient=0, style=0, parent=None):
        """Generate a simple line.

        :param orient: Set the line orientation style to be used (vertical = 0 or horizontal = 1),
            defaults to 0
        :type orient: int
        :param style: Set the line drawing style to be used (plain = 0 or raised = 1 ),
            default to 0
        :type style: int
        """
        super().__init__(parent=parent)

        self.orient = orient
        self.style = style

        self.p_line_style = QtWidgets.QFrame.Plain
        self.r_line_style = QtWidgets.QFrame.Raised

        self._build_ui()

    def _build_ui(self):
        self.setFrameStyle(self.HLine if self.orient else self.VLine)
        self.setFrameShadow(self.r_line_style if self.style else self.p_line_style)
