from qtpy import QtWidgets, QtCore, QtGui

from qt_utils.utils import draw_text
from smks_studio.utils import color as color_utils


class ColoredItemDelegate(QtWidgets.QItemDelegate):
    """
    Handles the View of a QStandardItem
    This will add a colored round rectangle to the text
    if it finds a color in the QtCore.Qt.BackgroundRole for this item
    """
    def __init__(self, parent=None):
        super(ColoredItemDelegate, self).__init__(parent)

    def paint(self, painter, option, index):

        # Save painter to restore it at the end
        painter.save()

        # Get text
        text = index.data(QtCore.Qt.DisplayRole)

        # Set margin to text
        margin = 10

        text_margin = option.rect.x() + margin

        painter.setPen(QtGui.QPen(QtCore.Qt.NoPen))

        # Change background color when mouse hovering
        if option.state & QtWidgets.QStyle.State_MouseOver:
            painter.setBrush(QtGui.QColor(color_utils.HIGHLIGHT_COLOR))

        # Draw Background
        painter.drawRect(option.rect)

        # Get text background color
        text_color = index.data(QtCore.Qt.TextColorRole)
        text_background_color = index.data(QtCore.Qt.BackgroundRole)

        # Draw text
        draw_text(painter, option, text, text_color, text_background_color, text_margin)

        # Restore painter
        painter.restore()

    def sizeHint(self, option, index):
        return QtCore.QSize(option.rect.width(), 35)