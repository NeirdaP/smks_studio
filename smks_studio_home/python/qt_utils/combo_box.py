from qtpy import QtWidgets, QtCore


class ColoredComboBox(QtWidgets.QComboBox):
    """
    Handles the View of a QComboBox
    This will add a colored round rectangle to the text
    Colors are given with the choices_colors param as so: dict{text: color_in_hex}
    Give the key of the text the same name as the one you gave in the choices parameter
    No key for a choice or setting its value to None will not display any color for this choice
    ex:
    choices = ["choice 1", "choice 2", "choice 3"]
    choices_colors = {"choice 1": "#A0503C", "choice 2", "#FFFFE0"}

    Here "choice 1" will have the color "#A0503C",
    "choice 2" the color "#FFFFE0",
    and "choice 3 will have no color.
    """

    def __init__(self, choices, choices_colors, parent=None):
        from qt_utils.item_delegate import ColoredItemDelegate
        super(ColoredComboBox, self).__init__(parent)

        self.addItems(choices)
        for i, choice in enumerate(choices):
            choice_color = choices_colors.get(choice)
            self.setItemData(i, choice_color, QtCore.Qt.BackgroundRole)

        self.setItemDelegate(ColoredItemDelegate())

    def paintEvent(self, event):
        from qt_utils.utils import draw_text
        # Initialize options with app settings
        painter = QtWidgets.QStylePainter(self)
        option = QtWidgets.QStyleOptionComboBox()
        option.initFrom(self)

        self.initStyleOption(option)

        # Text Margin
        text_margin = 12

        # Draw combo box
        painter.drawComplexControl(QtWidgets.QStyle.CC_ComboBox, option)

        # Get background color
        text_background_color = self.currentData(QtCore.Qt.BackgroundRole)
        text_color = "#FFFFFF"

        draw_text(painter, option, self.currentText(), text_color, text_background_color, text_margin)

    def sizeHint(self):
        return QtCore.QSize(100, 35)
