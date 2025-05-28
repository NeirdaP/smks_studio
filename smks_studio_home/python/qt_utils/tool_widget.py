from qtpy import QtWidgets, QtCore, QtGui

from qt_utils.check_box import CustomCheckBox


class WidgetToolsMixin(object):
    """
    Tools mixin to mix with a QWidget that has a QFormLayout as its main layout
    Provides functions to add widgets associated with a label
    """
    LABEL_WIDTH = 60
    CTRL_WIDTH = 150
    VECTOR_WIDGET = 30
    MARGIN = 5
    SPACING = 5

    def add_group(self, name, checkable=False):

        group = SettingsGroup(
            title=name,
            parent=self
        )
        group.setCheckable(checkable)
        self.layout().addRow(group)
        group.setLayout(QtWidgets.QFormLayout())

        return group

    def add_label(self, name, text=""):
        label = self.make_field_label(name)
        label.setAlignment(QtCore.Qt.AlignCenter)
        text_label = QtWidgets.QLabel(text)
        text_label.setAlignment(QtCore.Qt.AlignCenter)
        self.layout().addRow(label, text_label)

        return text_label

    def add_line_edit(self, name, default_text=""):
        label = self.make_field_label(name)
        line_edit = QtWidgets.QLineEdit(default_text)
        self.layout().addRow(label, line_edit)

        return line_edit

    def add_collapsible_group(self, name, checkable=False):
        collapsible_group = CollapsibleWidget(name, checkable)
        content_widget = collapsible_group.content_widget

        self.layout().addWidget(collapsible_group)
        if checkable:
            check_box = collapsible_group.header_widget.check_box
            return check_box, content_widget
        return content_widget

    def make_field_label(self, label):
        label = QtWidgets.QLabel(label)
        label.setAlignment(QtCore.Qt.AlignCenter | QtCore.Qt.AlignRight)
        label.setMinimumWidth(self.LABEL_WIDTH)
        return label

    def add_combo_box(self, label, choices=None):
        label = self.make_field_label(label)
        combo_box = QtWidgets.QComboBox()
        combo_box.setMinimumWidth(self.CTRL_WIDTH)
        combo_box.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
        if choices:
            combo_box.addItems(choices)

        self.layout().addRow(label, combo_box)
        return combo_box

    def add_check_box(self, label, checked=False):
        label = self.make_field_label(label)
        check_box = CustomCheckBox()
        check_box.setChecked(checked)
        self.layout().addRow(label, check_box)
        return check_box

    def make_float(self, parent=None, value=0, multiplier=1.0, minimum=0, maximum=None, decimals=2, draggable=False):
        long_max = 2147483647
        if minimum is None:
            minimum = -long_max
        if maximum is None:
            maximum = long_max
        line_edit = FloatLineEdit(multiplier=multiplier,
                                  minimum=minimum, maximum=maximum,
                                  decimals=decimals, parent=parent,
                                  draggable=draggable)
        line_edit.setText(value)
        return line_edit

    def add_float(
            self,
            label,
            value=0,
            multiplier=0.01,
            minimum=None,
            maximum=None,
            decimals=2,
            draggable=False):

        label = self.make_field_label(label)

        line_edit = self.make_float(
            value=value,
            multiplier=multiplier,
            minimum=minimum,
            maximum=maximum,
            decimals=decimals,
            draggable=draggable
        )

        line_edit.setMinimumWidth(self.CTRL_WIDTH)
        self.layout().addRow(label, line_edit)

        return line_edit

    def add_vector_3(
            self,
            label,
            multiplier=0.01,
            minimum=None,
            maximum=None,
            decimals=2,
            draggable=False):

        label = self.make_field_label(label)
        vector_3 = Vector3(
            multiplier=multiplier,
            minimum=minimum,
            maximum=maximum,
            decimals=decimals,
            draggable=draggable
        )

        self.layout().addRow(label, vector_3)

        return vector_3

    def add_slider(self, label, minimum=0, maximum=100, default_value=100):
        label = self.make_field_label(label)

        slider = PercentSlider(minimum, maximum, default_value)
        self.layout().addRow(label, slider)
        return slider

    def set_widget_row_visibility(self, widget, visibility, parent=None):
        if not parent:
            parent = self
        layout = parent.layout()
        for index in range(layout.count()):
            item = layout.itemAt(index)
            if not item:
                continue
            row_widget = item.widget()
            if row_widget is not widget:
                continue
            label = layout.itemAt(index-1).widget()
            if visibility:
                row_widget.show()
                label.show()
            else:
                row_widget.hide()
                label.hide()


class FloatLineEdit(QtWidgets.QLineEdit):
    """
    A Line Edit accepting only digits
    You can drag horizontally to increase or decrease the value of line edit
    """
    def __init__(self,
                 default_value=0,
                 minimum=None,
                 maximum=None,
                 decimals=2,
                 multiplier=0.01,
                 draggable=False,
                 parent=None
                 ):
        """
        :param default_value: default value of line edit
        :param minimum: minimum value accepted by the line edit
        :param maximum: maximum value accepted by the line edit
        :param decimals: number of decimals (0 makes it an integer)
        :param multiplier: speed at which dragging will increase or decrease the value
        :param parent: parent widget
        """
        super().__init__(parent)
        long_max = 2147483647
        if minimum is None:
            minimum = - long_max
        if maximum is None:
            maximum = long_max
        self.draggable = draggable
        self.is_clicked = False
        self.is_dragging = False
        self.is_editing = False
        self.multiplier = multiplier
        self.ctrl_multiplier = multiplier / 10.0
        self.shift_multiplier = multiplier * 10.0
        self.current_multiplier = self.multiplier
        self.start_x_pos = 0
        self.start_value = default_value
        self.minimum = minimum
        self.maximum = maximum
        self.setText(default_value)
        if not decimals:
            validator = CustomValidator(minimum, maximum, self)
        else:
            validator = CustomDoubleValidator(minimum, maximum, decimals, self)
            validator.setNotation(QtGui.QDoubleValidator.StandardNotation)

        # Setting local to avoid scientific notation (like 3e^10)
        locale = QtCore.QLocale(QtCore.QLocale.English, QtCore.QLocale.UnitedStates)
        validator.setLocale(locale)
        self.setValidator(validator)

    def setText(self, text):
        """
        Override to convert int or float to string,
        :param int or float text: text
        """
        value = float(text)
        if value > self.maximum:
            value = self.maximum
        decimal = value - int(value)
        if decimal <= 0.0000001:
            value = int(value)
        super().setText(str(value))

    def text(self):
        """
        Override to convert the text from line edit to a float
        :return: line edit value
        :rtype: float
        """
        value = super().text()
        if value == "":
            value = 0
        return float(value)

    def mousePressEvent(self, e):
        super().mousePressEvent(e)
        if not self.draggable:
            return
        self.start_x_pos = e.pos().x()
        self.start_value = float(self.text())
        self.is_clicked = True

    def mouseMoveEvent(self, e):
        if not self.draggable:
            super().mouseMoveEvent(e)
            return
        if not self.is_editing:
            self.setCursor(QtCore.Qt.SizeHorCursor)
            if self.is_clicked:
                value_offset = (self.start_x_pos + e.pos().x()) * self.current_multiplier
                new_value = self.start_value + value_offset
                if new_value > self.maximum:
                    new_value = self.maximum
                elif new_value < self.minimum:
                    new_value = self.minimum
                self.setText(new_value)
                self.is_dragging = True
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if not self.draggable:
            return
        if not self.is_dragging:
            self.is_editing = True
        self.is_clicked = False
        self.is_dragging = False

        self.setCursor(QtGui.QCursor(QtCore.Qt.IBeamCursor))

    def keyPressEvent(self, event):
        """
        Implement Shift drag and Ctrl drag
        Shift will go faster, Ctrl slower
        :param event: QEvent
        """
        if event.key() == QtCore.Qt.Key_Control:
            self.current_multiplier = self.ctrl_multiplier
        elif event.key() == QtCore.Qt.Key_Shift:
            self.current_multiplier = self.shift_multiplier
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        """
        Reset speed back to normal when Shift and Ctrl ar released
        :param event: QEvent
        """
        if not self.draggable:
            super().keyReleaseEvent(event)
            return
        if event.key() in (QtCore.Qt.Key_Control, QtCore.Qt.Key_Shift):
            self.current_multiplier = self.multiplier

        super().keyReleaseEvent(event)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        if not self.draggable:
            return
        self.is_editing = False


class Vector3(QtWidgets.QWidget):
    """
    Widget composed of 3 horizontal FloatLineEdit
    """
    value_changed = QtCore.Signal(float, float, float)

    def __init__(self, default_value=None, minimum=None, maximum=None, multiplier=0.01, decimals=2,
                 draggable=False, parent=None):
        super().__init__(parent)
        if not default_value:
            default_value = (0, 0, 0)
        self.setLayout(QtWidgets.QHBoxLayout())
        self.layout().setMargin(0)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
        self.x_line_edit = FloatLineEdit(
            multiplier=multiplier,
            decimals=decimals,
            minimum=minimum,
            maximum=maximum,
            draggable=draggable,
            default_value=default_value[0]
        )

        self.y_line_edit = FloatLineEdit(
            multiplier=multiplier,
            decimals=decimals,
            minimum=minimum,
            maximum=maximum,
            draggable=draggable,
            default_value=default_value[1]
        )

        self.z_line_edit = FloatLineEdit(
            multiplier=multiplier,
            decimals=decimals,
            minimum=minimum,
            maximum=maximum,
            draggable=draggable,
            default_value=default_value[2]
        )

        for widget in (self.x_line_edit, self.y_line_edit, self.z_line_edit):
            widget.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
            widget.setMinimumWidth(20)
            widget.editingFinished.connect(self._on_value_changed)
            self.layout().addWidget(widget)

    def get_x(self):
        return self.x_line_edit.text()

    def get_y(self):
        return self.y_line_edit.text()

    def get_z(self):
        return self.z_line_edit.text()

    def set_x(self, value):
        self.x_line_edit.setText(value)

    def set_y(self, value):
        self.y_line_edit.setText(value)

    def set_z(self, value):
        self.z_line_edit.setText(value)

    def get_vector(self):
        return self.get_x(), self.get_y(), self.get_z()

    def set_vector(self, vector):
        # Blocking first two line edits to avoid signal sending with a vector not fully set yet
        self.x_line_edit.blockSignals(True)
        self.y_line_edit.blockSignals(True)
        self.set_x(vector[0])
        self.set_y(vector[1])
        self.set_z(vector[2])
        self.x_line_edit.blockSignals(False)
        self.y_line_edit.blockSignals(False)

    def _on_value_changed(self):
        self.value_changed.emit(*self.get_vector())


class SettingsGroup(QtWidgets.QGroupBox, WidgetToolsMixin):
    pass


class WidgetContent(QtWidgets.QWidget, WidgetToolsMixin):
    pass


class Header(QtWidgets.QWidget):
    """
    Header class for collapsible group
    """

    def __init__(self, name, content_widget, checkable=False):
        """
        :param str name: name of header
        :param QtWidgets.QWidget content_widget: widget that will be collapsed
        :param bool checkable: If true, adds a checkbox to the header
        """
        super(Header, self).__init__()
        self.content = content_widget
        self.expand_ico = QtGui.QPixmap(":teDownArrow.png")
        self.collapse_ico = QtGui.QPixmap(":teRightArrow.png")
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self._check_box = None
        if checkable:
            self._check_box = CustomCheckBox()
            self._check_box.toggled.connect(self._toggle)
        stacked = QtWidgets.QStackedLayout(self)
        stacked.setStackingMode(QtWidgets.QStackedLayout.StackAll)
        background = QtWidgets.QLabel()
        background.setStyleSheet("QLabel{ background-color: rgb(93, 93, 93); border-radius:2px}")

        widget = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(widget)

        self.icon = QtWidgets.QLabel()
        self.icon.setPixmap(self.expand_ico)

        layout.addWidget(self.icon)
        layout.setContentsMargins(11, 0, 11, 0)

        font = QtGui.QFont()
        font.setBold(True)
        self.label = QtWidgets.QLabel(name)
        self.label.setFont(font)

        layout.addWidget(self.label)
        layout.addItem(QtWidgets.QSpacerItem(0, 0, QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding))
        if checkable:
            layout.addWidget(self._check_box)
        stacked.addWidget(widget)
        stacked.addWidget(background)
        background.setMinimumHeight(layout.sizeHint().height() * 1.5)
        if checkable:
            self._toggle()

    @property
    def check_box(self):
        return self._check_box

    def mousePressEvent(self, *args):
        """
        Handle mouse events, call the function to toggle groups
        """
        self.expand() if not self.content.isVisible() else self.collapse()

    def expand(self):
        settings = QtCore.QSettings("Supamonks", "Asset Manager")
        settings.setValue("Asset Manager/{}/expanded".format(self.label.text()), 1)
        self.content.setVisible(True)
        self.icon.setPixmap(self.expand_ico)

    def collapse(self):
        settings = QtCore.QSettings("Supamonks", "Asset Manager")
        settings.setValue("Asset Manager/{}/expanded".format(self.label.text()), 0)
        self.content.setVisible(False)
        self.icon.setPixmap(self.collapse_ico)

    def is_expanded(self):
        return self.content.isVisible()

    def _toggle(self):
        self.content.setEnabled(self._check_box.isChecked())
        self.label.setEnabled(self._check_box.isChecked())


class CollapsibleWidget(QtWidgets.QWidget):
    """
    Class for creating a collapsible group similar to how it is implemented in Maya
    """
    def __init__(self, name, checkable, color_background=False):
        """
        Container Class Constructor to initialize the object
        :param str name: Name for the header
        :param bool color_background: if true, colors the background lighter like in maya
        """
        super(CollapsibleWidget, self).__init__()
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._content_widget = WidgetContent()
        self._content_widget.setLayout(QtWidgets.QFormLayout())
        if color_background:
            self._content_widget.setStyleSheet(".QWidget{background-color: rgb(73, 73, 73); "
                                               "margin-left: 2px; margin-right: 2px}")

        self._header_widget = Header(name, self._content_widget, checkable)
        layout.addWidget(self._header_widget)
        layout.addWidget(self._content_widget)
        self.setLayout(layout)

        # assign header methods to instance attributes so they can be called outside of this class
        self.collapse = self._header_widget.collapse
        self.expand = self._header_widget.expand
        self.toggle = self._header_widget.mousePressEvent
        self.is_expanded = self._header_widget.is_expanded

        settings = QtCore.QSettings("Supamonks", "Asset Manager")
        expanded = settings.value("Asset Manager/{}/expanded".format(name))
        if expanded:
            self.expand()
        else:
            self.collapse()

    @property
    def content_widget(self):
        return self._content_widget

    @property
    def header_widget(self):
        return self._header_widget


class SettingsWidget(QtWidgets.QWidget, WidgetToolsMixin):
    """
    This widget can create a variety of control
    widget on itself (or sometimes another widget).
    """

    def __init__(self, parent=None, window_flag=None):
        super().__init__(parent, window_flag)
        self.setLayout(QtWidgets.QFormLayout())
