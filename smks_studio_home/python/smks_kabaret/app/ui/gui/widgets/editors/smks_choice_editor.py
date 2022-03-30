from qtpy import QtWidgets, QtCore, QtGui
import logging
from kabaret.app.ui.gui.widgets.editors.choice_value import ChoiceValueEditor
from smks_studio.utils import color as color_utils


class ComboBoxItemDelegate(QtWidgets.QItemDelegate):
    """
    Handles the View of a ComboBoxItem
    This will add a colored round rectangle to the text
    if it finds a color in the QtCore.Qt.BackgroundRole for this item
    """
    def __init__(self, parent):
        super(ComboBoxItemDelegate, self).__init__(parent)

    def paint(self, painter, option, index):

        # Save painter to restore it at the end
        painter.save()

        # Set antialiasing
        painter.setRenderHint(QtGui.QPainter.Antialiasing)

        # Get text
        text = index.data(QtCore.Qt.DisplayRole)

        # Set margin to text
        margin = 10
        text_rect = QtCore.QRect(option.rect)
        text_rect.setLeft(option.rect.x() + margin)

        painter.setPen(QtGui.QPen(QtCore.Qt.NoPen))

        # Change background color when mouse hovering
        if option.state & QtWidgets.QStyle.State_MouseOver:
            painter.setBrush(QtGui.QColor(color_utils.HIGHLIGHT_COLOR))

        # Draw Background
        painter.drawRect(option.rect)

        # Draw text and text background
        text_background_color = index.data(QtCore.Qt.BackgroundRole)
        text_color = QtCore.Qt.white

        if text_background_color:

            # Get bounding rect of text to create a colored rounded rect from it
            text_bounding_rect = painter.fontMetrics().boundingRect(text_rect, QtCore.Qt.AlignVCenter, text)
            color_rect_offset = painter.fontMetrics().xHeight()
            color_rect = text_bounding_rect.marginsAdded(QtCore.QMargins(color_rect_offset*2,
                                                                color_rect_offset,
                                                                color_rect_offset*2,
                                                                color_rect_offset))

            painter.setBrush(QtGui.QColor(text_background_color))
            painter.drawRoundedRect(color_rect, color_rect.height()/2, color_rect.height()/2)

            # Switch text color to black if luminance of text_background_color is too high
            background_luminance = color_utils.get_luminance_from_hex(text_background_color)

            if background_luminance >= 0.8:
                text_color = QtCore.Qt.black

        # Draw text
        painter.setPen(QtGui.QPen(text_color))
        painter.drawText(text_rect, QtCore.Qt.AlignVCenter, text)

        # Restore painter
        painter.restore()

    def sizeHint(self, option, index):
        return QtCore.QSize(option.rect.width(), 35)


class SmksChoiceEditor(ChoiceValueEditor):
    """
    Implemented to avoid the Choice Value to return None if the value is not changed by the user before
    running the action.
    """

    def __init__(self, parent, options):
        self._choice_colors = None
        super(SmksChoiceEditor, self).__init__(parent, options)
        self.setItemDelegate(ComboBoxItemDelegate(self))

    def apply(self):
        """
        Applies the value returned by self.get_edited_value() using
        the setter used on last configure() call.
        """
        if self._setter is None:
            raise Exception('Value cannot be edited. (no setter configured)')
        try:
            self._setter(self.get_edited_value())
        except Exception as err:
            import traceback
            traceback.print_exc()
            self.show_exception(err)
        else:
            self._show_applied()

    def update(self):
        '''
        Must be implemnented to show the value returned by self.fetch_value()
        Your code should call self._on_updated() at the end.
        '''
        value, choices = self.fetch_value()  # this is because needs_choices() returns True

        if self._sorted:
            choices.sort()

        self.clear()
        choice_undefined = True
        for i, choice in enumerate(choices):
            if choice is None:
                label = ''

            else:
                label = str(choice)

            try:
                icon_ref = self._choice_icons[choice]
            except KeyError:
                icon = self.get_icon_for(label)
            else:
                icon = self.get_icon_by_ref(icon_ref)

            if icon is not None:
                self.addItem(icon, label)
            else:
                self.addItem(label)
            try:
                color = self._choice_colors.get(choice)
            except IndexError:
                color = None
            self.setItemData(i, label, QtCore.Qt.DisplayRole)
            self.setItemData(i, color, QtCore.Qt.BackgroundRole)

            if choice == value:
                self.setCurrentIndex(i)
                choice_undefined = False

        if choice_undefined and self.currentText() in choices:
            self.apply()
            logger = logging.getLogger("kabaret")
            logger.debug("Warning : Default value has been set automatically. \n"
                         "You should define the default value")

    def apply_options(self, options):
        super(SmksChoiceEditor, self).apply_options(options)
        self._choice_colors = options.get("choice_colors") or dict()

    def _show_applied(self):
        super(SmksChoiceEditor, self)._show_applied()

    def paintEvent(self, event):

        # Initialize options with app settings
        painter = QtWidgets.QStylePainter(self)
        option = QtWidgets.QStyleOptionComboBox()
        option.initFrom(self)
        self.initStyleOption(option)

        # Set antialiasing
        painter.setRenderHint(QtGui.QPainter.Antialiasing)

        # Set text rectangle
        text_margin = 15
        text_rect = QtCore.QRect(option.rect)
        text_rect.setLeft(text_margin)

        # Draw combo box
        painter.drawComplexControl(QtWidgets.QStyle.CC_ComboBox, option)

        # Draw text and text background

        text_background_color = self.currentData(QtCore.Qt.BackgroundRole)
        text_color = QtCore.Qt.white

        if text_background_color:

            text = self.currentText()

            text_bounding_rect = painter.fontMetrics().boundingRect(text_rect, QtCore.Qt.AlignVCenter, text)
            color_rect_offset = painter.fontMetrics().xHeight()
            color_rect = text_bounding_rect.marginsAdded(QtCore.QMargins(color_rect_offset * 2,
                                                                         color_rect_offset,
                                                                         color_rect_offset * 2,
                                                                         color_rect_offset))
            # Draw Colored rounded rectangle
            painter.setPen(QtGui.QPen(QtCore.Qt.NoPen))
            painter.setBrush(QtGui.QBrush(QtGui.QColor(text_background_color)))
            painter.drawRoundedRect(color_rect, color_rect.height() / 2, color_rect.height() / 2)

            # Switch text color to black if luminance of text_background_color is too high
            background_luminance = color_utils.get_luminance_from_hex(text_background_color)

            if background_luminance >= 0.8:
                text_color = QtCore.Qt.black

        # Draw text
        painter.setPen(text_color)
        painter.drawText(text_rect, QtCore.Qt.AlignVCenter, self.currentText())








