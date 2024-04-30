"""
Module containing utils functions and classes for Qt
"""
from qtpy import QtGui, QtCore, QtWidgets

from smks_studio.utils import color as color_utils
DEFAULT_TEXT_COLOR = QtCore.Qt.white


def draw_text(painter, option, text, text_color=None, background_color=None, text_margin=0):
    """
    Draws the given text with a background colored rounded rect if background_color is not None
    :param QPainter painter: painter that will draw the text
    :param QOption option: option to get the text area
    :param str text: text to draw
    :param hex text_color: text color, can be None if you don't want a colored text
    :param hex background_color: background of the text, can be None if you don't want a colored background
    :param text_margin: margin to give to the text
    """

    # Set antialiasing
    painter.setRenderHint(QtGui.QPainter.Antialiasing)

    # Draw text and text background
    text_rect = QtCore.QRect(option.rect)
    text_rect.setLeft(text_margin)

    if not text_color:
        text_color = DEFAULT_TEXT_COLOR

    if background_color:
        background_color = QtGui.QColor(background_color)
        text_bounding_rect = painter.fontMetrics().boundingRect(text_rect, QtCore.Qt.AlignVCenter, text)
        color_rect_offset = painter.fontMetrics().xHeight()
        color_rect = text_bounding_rect.marginsAdded(QtCore.QMargins(color_rect_offset * 2,
                                                                     color_rect_offset,
                                                                     color_rect_offset * 2,
                                                                     color_rect_offset))
        # Draw Colored rounded rectangle
        painter.setPen(QtGui.QPen(QtCore.Qt.NoPen))
        painter.setBrush(QtGui.QBrush(background_color))
        painter.drawRoundedRect(color_rect, color_rect.height() / 2, color_rect.height() / 2)

        # Switch text color to black if luminance of text_background_color is too high
        background_luminance = background_color.lightness()/255.0

        if background_luminance >= 0.8 and text_color == DEFAULT_TEXT_COLOR:
            text_color = QtCore.Qt.black

    # Draw text

    painter.setPen(text_color)
    painter.drawText(text_rect, QtCore.Qt.AlignVCenter, text)


def sum_of_margins(*margins):
    total = QtCore.QMargins(0, 0, 0, 0)
    for margin in margins:
        total.setLeft(total.left() + margin.left())
        total.setRight(total.right() + margin.right())
        total.setTop(total.top() + margin.top())
        total.setBottom(total.bottom() + margin.bottom())
    return total


class QSeparator(QtWidgets.QFrame):
    """
    Shortcut to create a line in Qt
    See: https://stackoverflow.com/questions/10053839/how-does-designer-create-a-line-widget
    """

    def __init__(self):
        super(QSeparator, self).__init__()
        self.setFrameShape(QtWidgets.QFrame.HLine)
        self.setFrameShadow(QtWidgets.QFrame.Sunken)
