import logging

from kabaret.app.ui.gui.widgets.editors.choice_value import ChoiceValueEditor
from qtpy import QtWidgets, QtCore, QtGui

from qt_utils.item_delegate import ColoredItemDelegate
from qt_utils.utils import draw_text

from smks_studio.utils import color as color_utils


class SmksChoiceEditor(ChoiceValueEditor):
    """
    Implemented to avoid the Choice Value to return None if the value is not changed by the user before
    running the action.
    """

    def __init__(self, parent, options):
        self._choice_colors = None
        self._placeholder = ""
        super(SmksChoiceEditor, self).__init__(parent, options)
        self.setItemDelegate(ColoredItemDelegate(self))
        self.installEventFilter(self)
        self.view().setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
        self.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))

        self.options = options

    def eventFilter(self, source, event):
        if event.type() == QtCore.QEvent.Wheel:
            return True
        return super(SmksChoiceEditor, self).eventFilter(source, event)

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

    def fetch_value(self):
        """
        Returns the value to display using the getter used
        on last configure() call.
        Override because original fetch_value make kabaret crash if getter
        does not work
        """
        if self._getter is None:
            raise Exception('Editor getter not configured. (use configure())')
        try:
            return self._getter()
        except Exception as err:
            self.show_exception(err)
        return "", [""]

    def update_value(self):
        """
        Must be implemented to show the value returned by self.fetch_value()
        Your code should call self._on_updated() at the end.
        """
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
        self._on_updated()

    def apply_options(self, options):
        super(SmksChoiceEditor, self).apply_options(options)

        self.options = options
        self._choice_colors = options.get("choice_colors") or dict()
        if options.get("placeholder"):
            try:
                self.setPlaceholderText(options.get("placeholder"))
            except AttributeError:  # Qt compatibility
                self._placeholder = options.get("placeholder")
        if options.get("tooltip"):
            self.setToolTip(options.get("tooltip"))

    def _show_applied(self):
        super(SmksChoiceEditor, self)._show_applied()

    def paintEvent(self, event):
        # Initialize options with app settings
        painter = QtWidgets.QStylePainter(self)
        style = self.style()
        option = QtWidgets.QStyleOptionComboBox()
        option.initFrom(self)
        self.initStyleOption(option)

        # Text Margin
        text_margin = 12

        # Draw combo box
        painter.drawComplexControl(QtWidgets.QStyle.CC_ComboBox, option)

        # Get text and background color
        if option.currentText:
            text = option.currentText
            text_color = None
            text_background_color = self.currentData(QtCore.Qt.BackgroundRole)
            is_default_value = self.options.get("default_value") == text
            if not is_default_value and self.options.get("display_overwrite"):
                text_color = color_utils.INFO_COLOR

            draw_text(painter, option, text, text_color, text_background_color, text_margin)
        else:
            try:
                placeholder = self.placeholderText()
            except AttributeError:  # Qt compatibility
                placeholder = self._placeholder
            if placeholder:
                text_color = option.palette.color(QtGui.QPalette.Text)
                text_color.setAlpha(125)
                painter.setPen(text_color)
                rect = style.subControlRect(
                    style.CC_ComboBox, option, style.SC_ComboBoxEditField, self
                )
                painter.drawText(
                    rect, QtCore.Qt.AlignVCenter, placeholder
                )

    def sizeHint(self):
        style = self.style()
        font_metrics = self.fontMetrics()

        option = QtWidgets.QStyleOptionComboBox()
        option.initFrom(self)
        rect = style.subElementRect(
            QtWidgets.QStyle.SE_LineEditContents, option, self
        )
        rect.setWidth(max(rect.width(), font_metrics.width(self._placeholder)))
        rect.setHeight(max(rect.height(), font_metrics.height() + 15))
        return QtCore.QSize(rect.width()+rect.x(), rect.height())
