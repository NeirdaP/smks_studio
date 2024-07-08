import logging
import threading
import time
import os
import functools
from qtpy import QtWidgets, QtCore, QtGui
from kabaret import flow
from smks_kabaret.flow import SmksAction
from smks_studio.gui.progress_bar import SmksProgressDialog
from kabaret.app import resources

from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.common.action.maya_client_actions import MayaWorkContext
from smks_studio.flow.burrow.work_files.maya.anim import ShowActorsManager
from smks_studio.flow.burrow.project.asset import AddAsset
from smks_studio.flow.burrow.project.asset.mod import ModTask, MayaModAlembic
from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask, MayaRenderActor
from smks_studio.flow.burrow.project.asset.rig import RigTask, MayaGPUActor, MayaGPUCacheActor, MayaAnimActor

from smks_studio.utils import color
from smks_studio.flow.common.task.tasks import TaskTypes
from smks_studio.flow.burrow.project.asset import PackValue
from smks_studio.flow.burrow.project.asset.role import AssetRoleValue


class MessageBox(QtWidgets.QMessageBox):
    """
    Base message box for displaying a message
    Does not trigger anything
    """
    def __init__(self, title="Message", text="Warning", parent=None):
        super().__init__(parent=parent)
        self.setWindowTitle(title)
        self.setText(text)
        if parent:
            try:
                self.setWindowIcon(parent.icon())
            except AttributeError:
                pass
        self.addButton(QtWidgets.QMessageBox.Ok)


class CustomCheckBox(QtWidgets.QCheckBox):
    """
        Implemented to have toggle buttons instead of simple checkboxes
        """

    def __init__(self, parent=None):
        super(CustomCheckBox, self).__init__(parent)

        self.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))

        self.primary_color = QtCore.Qt.white
        self.secondary_color = QtGui.QColor("#AAAAAA")

        self.enabled_bg_color = QtGui.QColor("#007bff")
        self.disabled_bg_color = QtGui.QColor("#6c757d")

        self._current_bg_color = self.disabled_bg_color

        self.bg_animation = QtCore.QPropertyAnimation(self, b"background_color")
        self.bg_animation.setDuration(300)
        self.bg_animation.setStartValue(self.disabled_bg_color)
        self.bg_animation.setEndValue(self.enabled_bg_color)
        toggle_height = 18
        toggle_width = 35

        self.setMaximumSize(toggle_width, toggle_height)
        self.radius = int(self.height() / 2)
        self.circle_margin = int(self.radius / 5)

        self.circle_y_center = self.y() + self.radius
        self.disabled_point = QtCore.QPoint(self.x() + self.radius, self.circle_y_center)
        self.enabled_point = QtCore.QPoint(self.x() + self.width() - self.radius, self.circle_y_center)
        self.current_x_pos = self.disabled_point.x()

        self.switch_speed = 8
        self.switching = False
        self.timer = QtCore.QTimer()
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.switch_transition)
        self.stateChanged.connect(self.on_state_changed)
        QtCore.QTimer.singleShot(0, self.init_start_pos)

    def get_background_color(self):
        return self._current_bg_color

    def set_background_color(self, background_color):

        self._current_bg_color = background_color
        self.update()

    background_color = QtCore.Property(QtGui.QColor, get_background_color, set_background_color)

    def init_start_pos(self):
        if self.isChecked():
            self.current_x_pos = self.enabled_point.x()
            self._current_bg_color = self.enabled_bg_color
        else:
            self.current_x_pos = self.disabled_point.x()
            self._current_bg_color = self.disabled_bg_color

    def on_state_changed(self):
        """
        Trigger switching animation for color and circle pos
        """
        self.switching = True
        self.timer.start()
        self.bg_animation.setStartValue(self._current_bg_color)
        if self.isChecked():
            self.bg_animation.setEndValue(self.enabled_bg_color)
        else:
            self.bg_animation.setEndValue(self.disabled_bg_color)
        self.bg_animation.start()

    def switch_transition(self):
        """
        Updates the color of background and position of circle
        """
        if self.switching:
            if self.isChecked():
                self.current_x_pos += self.switch_speed
                if self.current_x_pos >= self.enabled_point.x():
                    self.current_x_pos = self.enabled_point.x()
                    self.switching = False
            else:
                self.current_x_pos -= self.switch_speed
                if self.current_x_pos <= self.disabled_point.x():
                    self.current_x_pos = self.disabled_point.x()
                    self.switching = False

            self.update()
        else:
            self.timer.stop()

    def mouseReleaseEvent(self, event):
        self.click()
        event.accept()

    def mousePressEvent(self, event):
        event.accept()

    def sizeHint(self):
        return self.maximumSize()

    def paintEvent(self, event):
        # Initialize options with app settings
        painter = QtWidgets.QStylePainter(self)

        # Set antialiasing
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        painter.setPen(QtGui.QPen(QtCore.Qt.NoPen))

        # Background
        toggle_rect = self.rect()
        painter.setBrush(QtGui.QBrush(self.background_color))
        painter.drawRoundedRect(toggle_rect, toggle_rect.height() / 2, toggle_rect.height() / 2)

        # Center of circle
        center = QtCore.QPoint(self.current_x_pos, self.radius)

        # Main circle
        outer_gradient = QtGui.QLinearGradient(
            center.x(),
            center.y(),
            center.x() + self.radius,
            center.y() + self.radius
        )
        outer_gradient.setColorAt(0, self.primary_color)
        outer_gradient.setColorAt(1, self.secondary_color)
        painter.setBrush(outer_gradient)
        painter.drawEllipse(center, self.radius - self.circle_margin, self.radius - self.circle_margin)

        # Inner circle
        inner_radius = self.radius - self.circle_margin * 2
        inner_gradient = QtGui.QLinearGradient(
            center.x() - inner_radius,
            center.y() - inner_radius,
            center.x(),
            center.y()
        )
        inner_gradient.setColorAt(0, self.secondary_color)
        inner_gradient.setColorAt(1, self.primary_color)
        painter.setBrush(inner_gradient)
        painter.drawEllipse(center, inner_radius, inner_radius)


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
        group = SettingsGroup(name, self)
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


class SettingsWidget(QtWidgets.QWidget, WidgetToolsMixin):
    """
    This widget can create a variety of control
    widget on itself (or sometimes another widget).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayout(QtWidgets.QFormLayout())


class SettingsGroup(QtWidgets.QGroupBox, WidgetToolsMixin):
    pass


class CollapsibleContent(QtWidgets.QWidget, WidgetToolsMixin):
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
        self._content_widget = CollapsibleContent()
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


class NameItem(QtWidgets.QTableWidgetItem):
    def __init__(self, name=""):
        super().__init__(name)
        self.setFlags(QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled)
        self.setTextAlignment(QtCore.Qt.AlignCenter)


class OldSceneSection(QtWidgets.QWidget):
    def __init__(self, manager, assets, casting, inputs, parent=None):
        super().__init__(parent)

        self.manager = manager
        self.assets = assets
        self.casting = casting
        self.inputs = inputs

        self.setLayout(QtWidgets.QVBoxLayout())
        self.references_table = ReferencesTable(self.casting)
        self.reference_infos = RefInfos(self.references_table)

        splitter = QtWidgets.QSplitter()
        splitter.addWidget(self.references_table)
        splitter.addWidget(self.reference_infos)
        splitter.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        splitter.setSizes([500, 100])
        self.layout().addWidget(splitter)

    def update_view(self):
        for widget in [self.references_table, self.reference_infos]:
            widget.update_view()


class ReferencesTable(QtWidgets.QTableWidget):
    
    def __init__(self, casting, parent=None):
        super().__init__(parent)
        self.casting = casting
        self.setColumnCount(2)
        self.verticalHeader().hide()

        self.setShowGrid(False)
        self.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.update_view()

    def update_view(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        self.clear()
        self.setHorizontalHeaderLabels(["Reference", "Actor"])

        references = utils.get_all_references()
        valid_color = "#28a745"
        not_in_casting_color = "#6c757d"
        error_color = "#FF0000"
        for ref_node in references:
            ref = ref_node
            if "sharedReferenceNode" in ref:
                continue
            if ref_node.endswith("RN"):
                ref = ref[:-len("RN")]
            try:
                file_path = utils.reference_path(ref_node)
            except RuntimeError:
                #  Reference is not valid
                file_path = None
            if not file_path:
                text_color = error_color
            else:
                try:
                    asset_name, asset_id = ref.rsplit('_id', 1)
                except ValueError:
                    text_color = not_in_casting_color
                else:
                    if self.casting.find(asset_name, asset_id):
                        text_color = valid_color
                    else:
                        text_color = not_in_casting_color

            row_index = self.rowCount()
            self.insertRow(row_index)
            name_item = NameItem(ref)
            name_item.setForeground(QtGui.QBrush(QtGui.QColor(text_color)))
            self.setItem(row_index, 0, name_item)

            # Actor
            if not file_path:
                continue
            basename = os.path.basename(file_path)
            valid_actors = [MayaAnimActor, MayaGPUActor]
            actor_name = ""
            for valid_actor in valid_actors:
                if valid_actor.TYPENAME in basename:
                    actor_name = valid_actor.TYPENAME
                    break

            actor_item = NameItem(actor_name)
            self.setItem(row_index, 1, actor_item)

    def get_selected_references(self):
        selected_rows = self.selectionModel().selectedRows()
        references = []
        for row_index in selected_rows:
            name_item = self.item(row_index.row(), 0)
            if not name_item:
                continue
            name = name_item.text()
            if not name:
                continue
            references.append(name)
        return references


class SceneSection(QtWidgets.QWidget):
    def __init__(self, casting, parent=None):
        super().__init__(parent=parent)
        self.casting = casting
        self.setLayout(QtWidgets.QVBoxLayout())
        self.scene_table = ReferencesTable(self.casting)
        self.casting_table = CastingTable(self.casting)
        scene_widget = QtWidgets.QWidget()
        scene_widget.setLayout(QtWidgets.QVBoxLayout())
        scene_label = QtWidgets.QLabel("Scene")
        scene_label.setAlignment(QtCore.Qt.AlignCenter)
        scene_widget.layout().addWidget(scene_label)
        scene_widget.layout().addWidget(self.scene_table)

        casting_widget = QtWidgets.QWidget()
        casting_widget.setLayout(QtWidgets.QVBoxLayout())
        casting_label = QtWidgets.QLabel("Casting")
        casting_label.setAlignment(QtCore.Qt.AlignCenter)
        casting_widget.layout().addWidget(casting_label)
        casting_widget.layout().addWidget(self.casting_table)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Vertical)
        splitter.addWidget(scene_widget)
        splitter.addWidget(casting_widget)

        self.layout().addWidget(splitter)

    def update_view(self):
        for widget in [self.scene_table, self.casting_table]:
            widget.update_view()


class ImportAssetsResult(QtWidgets.QWidget):

    def __init__(self, message_dict, parent=None):
        super().__init__(parent)
        self.message_dict = message_dict

        self.setWindowTitle("Import Assets Result")

        self.setLayout(QtWidgets.QVBoxLayout())

        self.table_widget = QtWidgets.QTableWidget()
        self.table_widget.setRowCount(len(message_dict.values()))
        self.table_widget.setColumnCount(2)
        self.table_widget.setHorizontalHeaderLabels(["Asset", "Status"])
        self.table_widget.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.table_widget.verticalHeader().hide()
        self.table_widget.setShowGrid(False)
        self.table_widget.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table_widget.setFocusPolicy(QtCore.Qt.NoFocus)
        self.table_widget.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)

        for i, (asset_name, message) in enumerate(self.message_dict.items()):
            self.table_widget.setItem(i, 0, NameItem(asset_name))
            message_item = NameItem(message)
            if message.startswith("Success"):
                message_item.setForeground(QtGui.QBrush(QtGui.QColor(0, 255, 0)))
            elif message.startswith("Warning"):
                message_item.setForeground(QtGui.QBrush(QtGui.QColor(255, 165, 0)))
            elif message.startswith("Error"):
                message_item.setForeground(QtGui.QBrush(QtGui.QColor(255, 50, 50)))
            self.table_widget.setItem(i, 1, message_item)

        self.ok_button = QtWidgets.QPushButton("OK")
        self.ok_button.clicked.connect(self.close)

        self.layout().addWidget(self.table_widget)
        self.layout().addWidget(self.ok_button)


class AssetsSection(QtWidgets.QWidget):
    def __init__(self, manager, assets, casting, inputs, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.assets = assets
        self.casting = casting
        self.inputs = inputs

        self.setLayout(QtWidgets.QVBoxLayout())

        self.create_asset_window = CreateAssetWindow(self.manager, self.assets, self.casting, self.inputs, self)

        self.assets_table_section = AssetsTableWithFilter(self.assets)
        self.assets_table_section.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)

        self.asset_infos = AssetInfos(self.assets, self.assets_table_section.assets_table)
        self.scene_section = SceneSection(self.casting)

        tab = QtWidgets.QTabWidget()
        tab.addTab(self.asset_infos, "Assets Infos")
        #tab.addTab(self.scene_section, "Scene")

        self.splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.splitter.addWidget(self.assets_table_section)
        self.splitter.addWidget(tab)
        self.splitter.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)

        self.layout().addWidget(self.splitter)

        buttons_widget = QtWidgets.QWidget()
        buttons_widget.setLayout(QtWidgets.QHBoxLayout())

        self.import_asset_button = QtWidgets.QPushButton("Import Asset")
        self.create_asset_button = QtWidgets.QPushButton("Create Asset")
        self.edit_asset_button = QtWidgets.QPushButton("Edit Asset")
        self.apply_changes_button = QtWidgets.QPushButton("Apply Changes")

        self.import_asset_button.clicked.connect(self._import_asset_button_pressed)
        self.create_asset_button.clicked.connect(self._show_create_asset_window)
        self.edit_asset_button.clicked.connect(self.edit_asset)
        self.apply_changes_button.clicked.connect(self._apply_changes_button_pressed)

        buttons_widget.layout().addWidget(self.import_asset_button)
        buttons_widget.layout().addWidget(self.create_asset_button)
        buttons_widget.layout().addWidget(self.edit_asset_button)
        buttons_widget.layout().addWidget(self.apply_changes_button)

        self.layout().addWidget(buttons_widget)

        self.update()
        self.splitter.splitterMoved.connect(self._on_splitter_moved)

    def showEvent(self, event):
        super().showEvent(event)
        settings = QtCore.QSettings("Supamonks", "Asset Manager")
        state = settings.value("assets/splitter/savedState")
        if state:
            self.splitter.restoreState(state)

    def _show_create_asset_window(self):
        self.create_asset_window.show()

    def _on_splitter_moved(self):
        settings = QtCore.QSettings("Supamonks", "Asset Manager")
        settings.setValue("assets/splitter/sizes", self.splitter.sizes())
        settings.setValue("assets/splitter/savedState", self.splitter.saveState())

    def _import_asset_button_pressed(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        selected_assets = self.assets_table_section.get_selected_assets()

        if not selected_assets:
            return
        progress_dialogue = SmksProgressDialog(
            utils.get_main_window(),
        )
        section_id = "Import Asset"
        progress_dialogue.add_progress_section(section_id, smooth=False)
        message_dict = {}
        for i, asset_name in enumerate(selected_assets):
            progress = float(i) / float(len(selected_assets)) * 100
            progress_dialogue.set_progress(section_id, progress)
            progress_dialogue.set_label_text(section_id, "Importing asset '{}'".format(asset_name))
            message = self.import_asset(asset_name)
            message_dict[asset_name] = message

        self.import_assets_result = ImportAssetsResult(message_dict)
        self.import_assets_result.show()

    def _apply_changes_button_pressed(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        selected = utils.cmds.ls(sl=True, dag=True, l=True)
        if not selected:
            MessageBox(
                title="Apply Changes",
                text="<font color='orange'>No edited asset selected</font>",
                parent=self
            ).show()

            return

        roots = utils.roots_of(selected, reference=False)
        edit_groups = [root for root in roots if root.endswith("_edit_group")]
        if not edit_groups:
            MessageBox(
                title="Apply Changes",
                text="<font color='orange'>No edited asset selected</font>",
                parent=self
            ).show()
            return
        for edit_group in edit_groups:
            edit_group = utils.get_object_name_from_path(edit_group)
            namespace = edit_group[:-len("_edit_group")]
            try:

                asset_name, asset_id = namespace.rsplit('_id', 1)
            except ValueError:
                MessageBox(
                    title="Apply Changes",
                    text="<font color='orange'>Namespace '{}' not handled by the pipe</font>".format(namespace),
                    parent=self
                ).show()
                continue
            casted = self.casting.find(asset_name, asset_id)
            if not casted:
                MessageBox(
                    title="Apply Changes",
                    text="<font color='orange'>'{}' was not found in casting</font>".format(namespace),
                    parent=self
                ).show()
                continue

            try:
                asset = self.assets.get_mapped(asset_name)
            except flow.MappedNameError:
                MessageBox(
                    title="Apply Changes",
                    text="<font color='orange'>Asset '{}' does not exist</font>".format(asset_name),
                    parent=self
                ).show()
                continue

            objects = utils.cmds.listRelatives(edit_group, c=True, f=True)

            # Check for forbidden names
            forbidden_names = []
            for obj in objects:
                if obj == "msh_grp":
                    forbidden_names.append(obj)

            if forbidden_names:
                forbidden_names_str = forbidden_names.join(", ")
                MessageBox(
                    title="Apply Changes",
                    text="<font color='orange'>Can't apply changes, following names are forbidden:</font><br>"
                         "{}".format(forbidden_names_str),
                    parent=self
                ).show()
                continue

            # Prepare asset
            objects, center_pos = self.manager.prepare_asset(objects)

            # Remove edit shader
            try:
                utils.cmds.delete(["{}_edit_shader".format(namespace)])
            except ValueError:
                pass

            # assign default shader
            utils.assign_lambert(objects, "lambert1")

            # Inject mod (before deleting history)
            self.manager.inject_mod(asset_name=asset_name, objects=objects)

            # Delete history for actors
            utils.cmds.delete(objects, ch=True)

            # Make actors
            self.manager.make_gpu_actor(asset, list(objects))
            self.manager.make_anim_actor(asset, list(objects))

            # Reload it back in scene
            utils.load_reference(namespace)

            casted.enabled.set(True)

            # Set asset pos
            self.set_asset_position(namespace, center_pos)

            # Remove edited asset
            utils.cmds.delete([edit_group])
            utils.cmds.delete(objects)

            # Make asset go through pipeline
            thread = threading.Thread(target=self.manager.process_asset, args=[asset_name])
            thread.start()

    def get_ref_path_from_namespace(self, namespace):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        return utils.reference_path(namespace)

    def import_asset(self, asset_name, position=None):
        """
        Imports in reference the asset in the scene, prioritizing Gpu actor if it exists,
        and place it at the given position
        Adds the asset to casting and inputs

        :param str asset_name: name of asset
        :param list[float, float, float] position: position of asset in scene
        :return: Success or failure message of the import
        :rtype: str
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils

        message = "Success"
        asset = self.assets.get_mapped(asset_name)
        rig_task = asset.get_task_of_type(RigTask)

        if not rig_task:
            message = "Error: No rig task found"
            return message

        actor = rig_task.get_product_of_type(MayaGPUActor)
        if not actor:
            message = "Warning: No Gpu Actor, imported Anim Actor"
            actor = rig_task.get_product_of_type(MayaAnimActor)
            if not actor:
                message = "Error: No actor found"
                return message

        actor_path = actor.file.get_direct_read_path()

        # Add asset to casting
        casting = self.casting
        casted = casting.add(asset, origin="Set Dress Task")
        namespace = casted.reference_id.get()

        # Add to inputs
        inputs = self.inputs
        inputs.update_from_casting()
        actor_input = inputs.get_mapped(namespace)
        actor_input.actor.set_actor_type(type(actor))

        # Make hierarchy
        asset_short_type = asset.ASSET_SHORT_TYPE
        parent_path = "|".join(["ASSETS", asset_short_type, asset_name])
        utils.make_transforms(parent_path)

        # Import as reference
        namespace = casted.reference_id.get()
        utils.add_reference(actor_path, namespace=namespace, parent=parent_path)

        if position:
            self.set_asset_position(namespace, position)

        self.manager.update_view()

        return message

    def set_asset_position(self, namespace, position):
        """
        Sets the asset related to the given namespace to the given position
        Args:
            namespace(str): namespace of the asset
            position(list[float, float, float]): new position of the asset
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_core.naming_conventions import DEFAULT_NAMING_CONVENTION
        from smks_core.rigging.elements import RigElements

        # Set asset position
        naming_convention = DEFAULT_NAMING_CONVENTION
        core_name = naming_convention.get_first_controller_name()

        first_controller_name = naming_convention.get_name(core_name=core_name, item_type=RigElements.CONTROLLER,
                                                           side=None, extra_part='')
        utils.cmds.xform("{}:{}".format(namespace, first_controller_name), t=position, ws=True)

    def edit_asset(self):
        """
        Makes the selected asset editable
        It will unload the reference of this asset, and will import the modeling work in the scene.
        The imported scene is moved so that it matches the asset's previous position.
        Applies a blue material to the meshes of the imported scene to show it's currently being edited.
        """
        from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import maya_functions
        from smks_studio.flow.common.dcc_scripts.maya import utils

        logger = logging.getLogger("kabaret.smks_studio")
        references = maya_functions.get_reference(selection=True)
        for ref in references:
            try:
                namespace = utils.cmds.referenceQuery(ref, namespace=True)
            except RuntimeError as e:
                logger.debug(
                    "Failed to query namespace of reference {}:{}\n" +
                    "Skipping asset editing for this reference".format(ref, e)
                )
                continue

            if not utils.cmds.referenceQuery(ref, isLoaded=True):
                logger.debug("Reference {} not loaded, skipping".format(ref))
                continue

            if namespace.startswith(":"):
                namespace = namespace[1:]
            namespace = namespace.split(":")[0]
            if namespace.startswith("CM_"):
                continue
            try:
                asset_name, asset_id = namespace.rsplit('_id', 1)
            except ValueError:
                MessageBox(
                    title="Edit Asset Error",
                    text="Namespace '{}' not handled by the pipe, skipping".format(namespace),
                    parent=self
                )
                continue

            asset_id = int(asset_id)
            casted = self.casting.find(asset_name, asset_id)
            if not casted:
                MessageBox(
                    title="Edit Asset Error",
                    text="Asset '{}' was not found in casting, skipping".format(namespace),
                    parent=self
                )
                continue

            # Here we disable the casting item corresponding to the asset being edited,
            # as we don't want the reference to be reloaded in case there's an update input.
            # We'll re-enable this casting item later when the edits will be applied by the user.

            casted.enabled.set(False)

            meshes = utils.filter_objects(ref, object_types=["mesh"])
            if meshes:
                asset_pos = utils.find_center_position_of_meshes(meshes)
            else:
                gpu = utils.filter_objects(ref, object_types=["gpuCache"])
                asset_pos = utils.cmds.xform(gpu, t=True, q=True, ws=True)

            utils.unload_reference(ref)
            asset = casted.casted.get()
            mod_task = asset.get_task_of_type(ModTask)
            edit_group = utils.cmds.group(w=True, em=True, n="{}_edit_group".format(namespace))

            mod_work = mod_task.get_default_work()
            utils.import_file(mod_work.get_direct_read_path(), parent=edit_group)

            # Remove bake output as it is created when applying changes in case some meshes are added
            bake_output_set = asset.get_bake_output_set_name()
            mod_output_set = asset.get_mod_output_set_name()
            for output_set in (bake_output_set, mod_output_set):
                if utils.cmds.objExists(output_set):
                    utils.cmds.delete([output_set])

            # Move content at the right position in scene
            mod_content = utils.cmds.listRelatives(edit_group, ad=True)
            utils.cmds.xform(edit_group, t=asset_pos, ws=True)

            # Assign blue shader to show asset is edited
            utils.assign_lambert(mod_content, "{}_edit_shader".format(namespace), color=(0, 0.5, 1))

    def update_view(self):
        self.assets_table_section.update_view()


class CreateAssetWindow(QtWidgets.QDialog):
    def __init__(self, manager, assets, casting, inputs, parent=None):
        super().__init__(parent)
        self.manager = manager
        self.assets = assets
        self.casting = casting
        self.inputs = inputs

        self.setWindowTitle("Create Asset")
        self.setLayout(QtWidgets.QVBoxLayout())
        self.add_asset_action = assets.add_asset

        self.create_asset_widget = SettingsWidget()
        self.asset_type = self.create_asset_widget.add_combo_box("Type", self.add_asset_action.task_type.choices())
        self.role = self.create_asset_widget.add_combo_box("Role", self.add_asset_action.role.choices())
        self.asset_name = self.create_asset_widget.add_line_edit("Name", self.add_asset_action.task_name.get())
        self.pack = self.create_asset_widget.add_combo_box("Pack", self.add_asset_action.pack.choices())
        self.connect = self.create_asset_widget.add_check_box("Connect to prod tracker")

        self.warning_label = QtWidgets.QLabel()
        self.warning_label.setAlignment(QtCore.Qt.AlignCenter)

        buttons_widget = QtWidgets.QWidget()
        buttons_widget.setLayout(QtWidgets.QHBoxLayout())

        self.create_button = QtWidgets.QPushButton("Create")
        self.cancel_button = QtWidgets.QPushButton("Cancel")

        buttons_widget.layout().addWidget(self.cancel_button)
        buttons_widget.layout().addWidget(self.create_button)

        self.layout().addWidget(self.create_asset_widget)
        self.layout().addWidget(self.warning_label)
        self.layout().addWidget(buttons_widget)

        self.create_button.clicked.connect(self.create_asset)

    def create_asset(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        selected_objects = utils.cmds.ls(sl=True, l=True, type="transform")
        if not selected_objects:
            MessageBox(
                title="Create Asset Error",
                text="<font color='orange'>Select at least one mesh</font>",
                parent=self
            ).show()
            return

        # Check for forbidden names
        forbidden_names = []
        for obj in selected_objects:
            if obj.endswith("|msh_grp"):
                forbidden_names.append(obj)

        if forbidden_names:
            forbidden_names_str = ", ".join(forbidden_names)
            MessageBox(
                title="Apply Changes",
                text="<font color='orange'>Can't create asset, following names are forbidden:</font><br>"
                     "{}".format(forbidden_names_str),
                parent=self
            ).show()
            return

        # Create asset in Kabaret, connect to kitsu etc... (what the add asset button normally do)
        self.add_asset_action.task_type.set(self.asset_type.currentText())
        self.add_asset_action.role.set(self.role.currentText())
        self.add_asset_action.task_name.set(self.asset_name.text())
        self.add_asset_action.pack.set(self.pack.currentText())
        self.add_asset_action.connect_to_prod_tracker.set(self.connect.isChecked())

        result = self.add_asset_action.run(self.add_asset_action.OK)

        if result.get("close") is False:
            self.warning_label.setText(self.add_asset_action._post_action_message.get())
            return
        else:
            self.warning_label.setText("")

        asset_name = self.asset_name.text()
        asset = self.assets.get_mapped(asset_name)

        # Prepare asset
        objects, center_pos = self.prepare_asset(selected_objects)

        # Inject mod (before deleting history)
        self.inject_mod(asset_name, list(objects))

        # Delete history for actors
        utils.cmds.delete(objects, ch=True)

        # Make rig actors first so we can import them right away in the scene,
        # so that artists don't wait the whole process
        self.make_gpu_actor(asset, list(objects))
        self.make_anim_actor(asset, list(objects))

        # Import asset in scene
        self.manager.import_asset(asset_name, center_pos)

        utils.cmds.delete(objects)

        # Make asset go through pipeline
        thread = threading.Thread(target=self.process_asset, args=[asset_name])
        thread.start()

        self.close()

    def prepare_asset(self, objects):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        """
        Prepares asset to inject in pipeline
        """
        world_objects = []
        for obj in objects:
            try:
                obj = utils.cmds.parent(objects, w=True)
            except RuntimeError:
                pass
            if isinstance(obj, list):
                obj = obj[0]
            world_objects.append(obj)

        # Freeze tranforms
        utils.cmds.makeIdentity(world_objects, apply=True)

        # Place objects in center
        base_pos = self.get_base_position(world_objects)
        objects = self.center_objects(world_objects)

        return objects, base_pos

    def get_center_position(self, objects):
        """
        Get the center position of all bounding boxes of meshes contained on given objects
        :param objects: list of dag objects
        :return: center position
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils

        meshes = utils.filter_objects(objects, object_types=["mesh"])
        center_pos = utils.find_center_position_of_meshes(meshes)
        return center_pos

    def get_base_position(self, objects):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        center_position = self.get_center_position(objects)
        meshes = utils.filter_objects(objects, object_types=["mesh"])
        meshes_shapes = utils.cmds.listRelatives(meshes, s=True, f=True)
        dimensions = self.get_dimensions(meshes_shapes)

        y_pos = center_position[1] - dimensions[1]/2.0
        base_position = (center_position[0], y_pos, center_position[2])

        return base_position

    def center_objects(self, objects):
        """
        Moves given objects at world center based on the meshes bouding boxes contained in given objects
        Meshes transforms must be frozen first and be parented to world to be accurate
        :param objects: list of dag objects
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils
        base_position = self.get_base_position(objects)

        mesh_grp = utils.cmds.group(w=True, em=True)

        utils.cmds.xform(mesh_grp, t=base_position, ws=True)
        objects = utils.cmds.parent(objects, mesh_grp)
        utils.cmds.xform(mesh_grp, t=(0, 0, 0), ws=True)
        objects = utils.cmds.parent(objects, w=True)
        objects = ["|" + obj if not obj.startswith("|") else obj for obj in objects]
        utils.cmds.makeIdentity(objects, apply=True)
        utils.cmds.delete(mesh_grp)
        return objects

    def make_anim_actor(self, asset, objects):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_core.rigging.actor import actorize
        meshes = utils.filter_objects(objects, object_types=["mesh"])
        meshes_shapes = utils.cmds.listRelatives(meshes, s=True, f=True)
        dimensions = self.get_dimensions(meshes_shapes)

        rig_task = asset.get_task_of_type(RigTask, create=True)
        anim_actor = rig_task.get_product_of_type(MayaAnimActor, create=True)
        utils.cmds.undoInfo(openChunk=True)
        world_ctrl = actorize(
            objects,
            size=max(dimensions[0], dimensions[2]),
            add_anim_grp=False,
            add_rig_root_grp=True,
            add_bake_output_set=False,
            add_fly=True
        )

        world_ctrl = [str(ctrl) for ctrl in world_ctrl]
        parent = utils.cmds.listRelatives(world_ctrl[0], p=True)
        utils.export_scene(anim_actor.file.path(), parent)

        utils.cmds.undoInfo(closeChunk=True)

        utils.cmds.undo()

        anim_actor.do_publish("", True)

    def make_gpu_cache(self, asset, objects):
        from smks_studio.flow.common.dcc_scripts.maya import bake

        rig_task = asset.get_task_of_type(RigTask, create=True)
        gpu_cache_actor = rig_task.get_product_of_type(MayaGPUCacheActor, create=True)
        bake.export_gpu_cache(
            gpu_cache_actor.file.local_path().replace("\\", "/"),
            objects=objects,
            start=1, end=1
        )

        gpu_cache_actor.file.push_to_remote(True)

        gpu_cache_actor.do_publish("", True, False)  # Don't validate otherwise he will make gpu actor himself

    def make_gpu_actor(self, asset, objects):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        from third_party.smks_core.api.smks_studio import actorize

        rig_task = asset.get_task_of_type(RigTask, create=True)
        gpu_actor = rig_task.get_product_of_type(MayaGPUActor, create=True)

        self.make_gpu_cache(asset, objects)
        cache_node = self.import_gpu_cache(asset, asset.name())

        dimensions = self.get_dimensions(objects)

        world_ctrl = actorize(
            [cache_node],
            size=max(dimensions[0], dimensions[2]),
            add_anim_grp=False,
            add_rig_root_grp=True,
            add_bake_output_set=False,
            add_fly=True
        )
        world_ctrl = [str(ctrl) for ctrl in world_ctrl]
        cache_node = utils.cmds.listRelatives(world_ctrl[-1], c=True, f=True)

        parent = utils.cmds.listRelatives(world_ctrl[0], p=True, f=True)

        utils.lock_transforms(cache_node)

        utils.export_scene(gpu_actor.file.path(), objects=world_ctrl)

        gpu_actor.do_publish("", True)

        utils.cmds.delete(parent)

    def import_gpu_cache(self, asset, prefix):
        from smks_studio.flow.common.dcc_scripts.maya import bake
        rig_task = asset.get_task_of_type(RigTask, create=True)
        gpu_cache = rig_task.get_product_of_type(MayaGPUCacheActor)

        cache_node = bake.import_gpu_cache(gpu_cache.file.get_direct_read_path(), prefix)
        return cache_node

    def get_dimensions(self, meshes):
        import maya.cmds as cmds
        from smks_core.api.smks_studio import get_node_dimensions

        dimension = [1, 1, 1]
        for shape in cmds.ls(meshes, shapes=True, long=True):
            parent_node = shape[1:].split('|')[0]
            parent_node = ('|' + parent_node) if parent_node else shape
            try:
                dimension = get_node_dimensions(parent_node)
            except Exception as e:
                print("Cannot process dimension of %s (%s): %r" % (parent_node, shape, e))
            else:
                print("Dimension of {}: {}".format(parent_node, dimension))
                break
        return dimension

    def inject_mod(self, asset_name, objects):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic

        # Create Mod Task, Work, and outputs

        asset = self.assets.get_mapped(asset_name)
        bake_output_name = asset.get_bake_output_set_name()
        mod_output_name = asset.get_mod_output_set_name()
        bake_output_set = utils.cmds.sets(objects, n=bake_output_name)
        mod_output_set = utils.cmds.sets(objects, n=mod_output_name)
        objects.append(bake_output_set)
        objects.append(mod_output_set)
        mod_task = asset.get_task_of_type(ModTask, create=True)

        # Inject alembic in mod work

        work = mod_task.get_default_work()
        work_path = work.file.path()
        utils.export_scene(work_path, objects=objects)

        work.do_publish("Created from {}".format(work.name()), True, trigger_on_validate=False)

        # Inject alembic in mod alembic
        mod_alembic = mod_task.get_product_of_type(MayaModAlembic, create=True)
        mod_alembic_path = mod_alembic.file.path()
        generate_alembic.export_alembic(mod_alembic_path, objects)
        mod_alembic.do_publish("Created from {}".format(work.name()), True)

    def process_asset(self, asset_name):

        asset = self.assets.get_mapped(asset_name)
        mod_task = asset.get_task_of_type(ModTask, create=True)
        work = mod_task.get_default_work()
        work.file.do_validate_last_version()

        # Wait for mod alembic to be created

        mod_alembic = mod_task.get_product_of_type(MayaModAlembic, strict=True)
        mod_alembic.make_product_jobs.wait_current_job()
        # Create rig task and outputs

        rig_task = asset.get_task_of_type(RigTask, create=True)
        rig_work = rig_task.get_default_work()
        rig_work.initialize(
            force=True,
            do_publish=True,
            do_validate=True
        )

        # Create shading

        shading_task = asset.get_task_of_type(MayaShadingTask, create=True)
        shading_work = shading_task.get_default_work()
        shading_work.initialize(
            force=True,
            do_publish=True,
            do_validate=False
        )


class AssetsTableWithFilter(QtWidgets.QWidget):

    def __init__(self, assets, parent=None):
        super().__init__(parent)
        self.setLayout(QtWidgets.QVBoxLayout())

        self.filter_line_edit = QtWidgets.QLineEdit()
        self.filter_line_edit.setPlaceholderText("Filter name")

        self.assets_table = AssetsTable(assets)

        self.filter_header = FilterHeader(self, [1], parent=self)

        self.assets_table.setHorizontalHeader(self.filter_header)
        self.filter_header.setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)

        self.filter_header.filter_changed.connect(self._filter_changed)
        self.filters = {}

        self.layout().addWidget(self.filter_line_edit)
        self.layout().addWidget(self.assets_table)
        self.filter_line_edit.textChanged.connect(self.name_filter_changed)

        self.update_view()

    def _filter_changed(self, column_index, text):
        self.filters[column_index] = text
        self.apply_filter()

    def name_filter_changed(self):
        self._filter_changed(0, self.filter_line_edit.text())

    def apply_filter(self):
        [self.assets_table.setRowHidden(row_index, False) for row_index in range(self.assets_table.rowCount())]

        for column_index in range(self.assets_table.columnCount()):
            filter_text = self.filters.get(column_index)
            if not filter_text or filter_text == self.filter_header.no_filter_choice:
                self.assets_table.model().setHeaderData(
                    column_index,
                    QtCore.Qt.Horizontal,
                   self.assets_table.headers_labels[column_index]
                )
                continue
            self.assets_table.model().setHeaderData(
                column_index,
                QtCore.Qt.Horizontal,
                "{}({})".format(self.assets_table.headers_labels[column_index], filter_text)
            )
            for row_index in range(self.assets_table.rowCount()):
                item = self.assets_table.item(row_index, column_index)
                name = item.text()
                if filter_text.lower() not in name.lower():
                    self.assets_table.setRowHidden(row_index, True)

    def get_selected_assets(self):
        return self.assets_table.get_selected_assets()

    def update_view(self):
        self.assets_table.update_view()
        # Update filter header data
        for column_index in range(self.assets_table.columnCount()):
            column_filter_choices = set()
            # Skip first column as it is filtered by the filter edit line
            if column_index == 0:
                continue
            for row_index in range(self.assets_table.rowCount()):
                item = self.assets_table.item(row_index, column_index)
                if not item:
                    continue
                text = item.text()
                if not text:
                    continue
                column_filter_choices.update([text])

            self.filter_header.set_filter_choices(column_index, list(column_filter_choices))
        self.apply_filter()


class FilterHeader(QtWidgets.QHeaderView):
    filter_changed = QtCore.Signal(int, str)

    def __init__(self, table, filter_indices, orientation=QtCore.Qt.Horizontal, parent=None):
        """
        :param QtWidgets.QTableWidget table: table widget
        :param orientation: Qt orientation
        :param parent: parent widget
        """
        super().__init__(orientation, parent)
        self.table = table
        self.filter_indices = filter_indices
        self.tool_buttons = []
        self.sectionCountChanged.connect(self.section_count_changed)
        self.no_filter_choice = "None"
        palette = QtGui.QPalette()
        self.setStyleSheet(
            """
            QToolButton
            {
                border: none;
                  
            }
            
            QToolButton::menu-arrow
            {
                image:none;
            } 
            
            QToolButton:pressed 
            {
                background-color: """ + palette.mid().color().name() + """;
                border: none;
            }
            """
        )

    def set_filter_choices(self, index, choices):
        tool_button = self.tool_buttons[index]
        menu = QtWidgets.QMenu(self)
        if self.no_filter_choice not in choices:
            choices.insert(0, self.no_filter_choice)
        for choice in choices:
            action = QtWidgets.QAction(choice, parent=self)
            action.setIconVisibleInMenu(False)
            action.triggered.connect(functools.partial(self._filter_changed, index, choice))
            menu.addAction(action)
        tool_button.setMenu(menu)
        tool_button.clicked.connect(tool_button.showMenu)

    def _filter_changed(self, index, choice):
        self.filter_changed.emit(index, choice)
        tool_button = self.tool_buttons[index]
        if choice == self.no_filter_choice:
            icon = resources.get_icon(("icons.flow", "filter"))
        else:
            icon = resources.get_icon(("icons.flow", "blue_filter"))
        tool_button.setIcon(icon)

    def section_count_changed(self, old_count, new_count):
        self.tool_buttons = []
        filter_icon = resources.get_icon(("icons.flow", "filter"))
        for i in range(new_count):
            tool_button = QtWidgets.QToolButton(self)
            menu = QtWidgets.QMenu()
            tool_button.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly)
            tool_button.setPopupMode(QtWidgets.QToolButton.MenuButtonPopup)
            tool_button.setIcon(filter_icon)
            tool_button.setMenu(menu)
            self.tool_buttons.append(tool_button)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        for i in range(self.count()):
            tool_button = self.tool_buttons[i]
            menu = tool_button.menu()
            if not menu:
                tool_button.setParent(None)
                continue
            actions = menu.actions()
            if not actions:
                tool_button.setParent(None)
                continue
            tool_button.setParent(self)
            pos = self.sectionPosition(i)
            tool_button.move(pos, 0)


class AssetsTable(QtWidgets.QTableWidget):
    def __init__(self, assets, parent=None):
        super().__init__(parent)
        self.assets = assets
        self.headers_labels = ["Asset", "Type"]
        self.setColumnCount(2)
        self.verticalHeader().hide()

        self.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)

        self.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)

        self.setShowGrid(False)

    def update_view(self):
        self.setRowCount(0)
        self.setHorizontalHeaderLabels(self.headers_labels)
        # Update table data
        for asset in self.assets.mapped_items():
            row_index = self.rowCount()
            self.insertRow(row_index)
            name_item = NameItem(asset.name())
            type_item = NameItem(asset.TYPENAME)
            self.setItem(row_index, 0, name_item)
            self.setItem(row_index, 1, type_item)

    def get_selected_assets(self):
        selected_rows = self.selectionModel().selectedRows()
        asset_names = []
        for row_index in selected_rows:
            name_item = self.item(row_index.row(), 0)
            if not name_item:
                continue
            name = name_item.text()
            if not name:
                continue
            asset_names.append(name)
        return asset_names


class RefInfos(SettingsWidget):
    def __init__(self, references_table, parent=None):
        super().__init__(parent)
        self.references_table = references_table
        self.asset = self.add_label("<b>Asset</b>")
        self.namespace = self.add_label("<b>Namespace</b>")
        self.actor = self.add_label("<b>Actor</b>")

        self.references_table.itemSelectionChanged.connect(self.update_view)
        self.update_view()

    def update_view(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        selected_references = self.references_table.get_selected_references()
        if not selected_references:
            return
        selected_reference = selected_references[0]
        self.namespace.setText(selected_reference)


class PreviewImage(QtWidgets.QWidget):
    def __init__(self, parent=None, pixmap=None):
        super().__init__(parent=parent)
        self._pixmap = QtGui.QPixmap()
        if pixmap:
            self._pixmap = pixmap
        self.setMinimumSize(100, 100)

    def set_pixmap(self, pixmap):
        self._pixmap = pixmap
        self.repaint()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        pixmap = self._pixmap.scaled(
            QtCore.QSize(event.rect().width(), event.rect().height()),
            QtCore.Qt.KeepAspectRatio
        )
        pixmap_rect = pixmap.rect()
        pixmap_rect.moveCenter(event.rect().center())
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        painter.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)
        painter.drawPixmap(pixmap_rect, pixmap)


class AssetInfosSection(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)


class AssetInfos(QtWidgets.QWidget):
    def __init__(self, assets, assets_table, parent=None):
        super().__init__(parent)
        self.assets = assets
        self.assets_table = assets_table
        self.setLayout(QtWidgets.QVBoxLayout())

        self.preview_image = PreviewImage()
        self.infos = SettingsWidget()
        self.infos_widget = QtWidgets.QWidget()
        self.infos_widget.setLayout(QtWidgets.QVBoxLayout())
        self.infos_widget.layout().addWidget(self.infos)
        self.infos_scroll = self.make_scroll_widget(self.infos_widget)

        self.asset_infos_group = self.infos.add_collapsible_group("Asset")
        self.asset_name = self.asset_infos_group.add_label("<b>Name</b>")
        self.type = self.asset_infos_group.add_label("<b>Type</b>")
        self.role = self.asset_infos_group.add_label("<b>Role</b>")
        self.pack = self.asset_infos_group.add_label("<b>Pack</b>")
        self.connected = self.asset_infos_group.add_label("<b>Connected</b>")

        self.actors_group = self.infos.add_collapsible_group("Actors")
        self.anim_actor = self.actors_group.add_label("<b>Anim</b>")
        self.gpu_actor = self.actors_group.add_label("<b>Gpu</b>")
        self.render_actor = self.actors_group.add_label("<b>Render</b>")

        self.preview_image.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        self.infos_scroll.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)

        self.layout().addWidget(self.preview_image)
        self.layout().addWidget(self.infos_scroll)

        self.set_no_preview_icon()
        self.assets_table.itemSelectionChanged.connect(self.update_view)

    def make_scroll_widget(self, widget):
        scroll_widget = QtWidgets.QScrollArea()
        scroll_widget.setWidgetResizable(True)
        scroll_widget.setWidget(widget)
        return scroll_widget

    def update_view(self):
        selected_assets = self.assets_table.get_selected_assets()
        if not selected_assets:
            return
        asset_name = selected_assets[0]
        asset = self.assets.get_mapped(asset_name)

        asset_preview_path = asset.get_thumbnail_path()
        if not asset_preview_path:
            self.set_no_preview_icon()
        else:
            self.set_preview_icon(asset_preview_path)
        self.asset_name.setText(asset_name)
        self.type.setText(asset.TYPENAME)
        self.role.setText(asset.role.get())
        self.pack.setText(asset.pack.get())

        valid = "<font color='#28a745'>{}<font/>"
        not_valid = "<font color='#6c757d'>{}<font/>"
        if asset.is_connected():
            connected = valid.format("Yes")
        else:
            connected = not_valid.format("No")

        self.connected.setText(connected)

        # Look for anim actor, gpu actor and render actor availability

        anim_actor_availability_display = \
            "Yes" if self.get_product_availability(asset, RigTask, MayaAnimActor) else "No"
        gpu_actor_availability_display = \
            "Yes" if self.get_product_availability(asset, RigTask, MayaGPUActor) else "No"
        render_actor_availability_display = \
            "Yes" if self.get_product_availability(asset, MayaShadingTask, MayaRenderActor) else "No"
        self.anim_actor.setText(anim_actor_availability_display)
        self.gpu_actor.setText(gpu_actor_availability_display)
        self.render_actor.setText(render_actor_availability_display)

    def get_product_availability(self, asset, task_type, product_type):
        task = asset.get_task_of_type(task_type)
        if not task:
            return False
        product = task.get_product_of_type(product_type)
        if not product:
            return False
        file_path = product.file.path()
        if not os.path.exists(file_path):
            return False
        return True

    def set_preview_icon(self, path):
        width = self.preview_image.width()
        height = self.preview_image.height()
        pixmap = QtGui.QPixmap(width, height)
        pixmap.load(path)
        self.preview_image.set_pixmap(pixmap)

    def set_no_preview_icon(self):

        pixmap = resources.get_pixmap("icons.flow", "no_image")
        self.preview_image.set_pixmap(pixmap)


class CastingTable(QtWidgets.QTableWidget):
    def __init__(self, casting, parent=None):
        super().__init__(parent)
        self.casting = casting
        self.setColumnCount(2)
        self.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.verticalHeader().hide()

        self.setShowGrid(False)

        self.update_view()

    def update_view(self):
        self.clear()
        self.setHorizontalHeaderLabels(["Asset", "Namespace"])
        for asset in self.casting.mapped_items():
            row_index = self.rowCount()
            self.insertRow(row_index)
            self.setItem(row_index, 0, NameItem(asset.casted.get().name()))
            self.setItem(row_index, 1, NameItem(asset.reference_id.get()))


class AssetManager(QtWidgets.QWidget):
    def __init__(self, project, casting_parent, task, work, parent=None):
        super().__init__(parent)
        self.work = work
        self.task = task
        self.casting_parent = casting_parent
        self.setLayout(QtWidgets.QVBoxLayout())

        #self.tab_widget = QtWidgets.QTabWidget()
        self.assets_section = AssetsSection(self, project.assets, casting_parent.casting, task.inputs)
        #self.scene_section = SceneSection(self, project.assets, casting_parent.casting, task.inputs)
        self.casting_table = CastingTable(casting_parent.casting)

        #self.tab_widget.addTab(self.assets_section, "Assets")
        #self.tab_widget.addTab(self.scene_section, "Scene")
        #self.tab_widget.addTab(self.casting_table, "Casting")

        settings = QtCore.QSettings("Supamonks", "Asset Manager")
        # saved_tab_index = settings.value("current_tab")
        #
        # if saved_tab_index:
        #     self.tab_widget.setCurrentIndex(saved_tab_index)

        self.layout().addWidget(self.assets_section)

        # self.tab_widget.currentChanged.connect(self._on_tab_changed)

        # Disable Kabaret dialogs

        try:
            project.root().session().disable_message_box()
        except AttributeError:
            pass

    def _on_tab_changed(self):
        settings = QtCore.QSettings("Supamonks", "Asset Manager")
        settings.setValue("current_tab", self.tab_widget.currentIndex())

    def import_asset(self, asset, asset_pos=None):
        self.assets_section.import_asset(asset, asset_pos)

    def process_asset(self, asset_name):
        self.assets_section.create_asset_window.process_asset(asset_name)

    def inject_mod(self, asset_name, objects):
        self.assets_section.create_asset_window.inject_mod(asset_name, objects)

    def make_gpu_actor(self, asset, objects):
        self.assets_section.create_asset_window.make_gpu_actor(asset, objects)

    def make_anim_actor(self, asset, objects):
        self.assets_section.create_asset_window.make_anim_actor(asset, objects)

    def group_in_world_center(self, objects):
        return self.assets_section.create_asset_window.center_objects(objects)

    def prepare_asset(self, objects):
        return self.assets_section.create_asset_window.prepare_asset(objects)

    def update_view(self):
        self.assets_section.update_view()


class AssetManagerAction(SmksAction):
    casting_parent = flow.Parent(6)
    task = flow.Parent(4)
    work = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        asset_manager = AssetManager(self.root().project(), self.casting_parent, self.task, self.work)
        utils.dock(asset_manager, title="Asset Manager", width=840, height=710)


class MayaSetDressContext(MayaWorkContext):
    actors_manager = flow.Child(ShowActorsManager)
    asset_manager = flow.Child(AssetManagerAction)

    def on_maya_save(self):
        super(MayaSetDressContext, self).on_maya_save()
        self.get_work().update_actors_types_from_scene()


class MayaSetDressWork(MayaWork):

    _maya_context = flow.Child(MayaSetDressContext).ui(hidden=True)

    def pre_build_work(self):
        self._task.inputs.update_from_casting()
        for i in self._task.inputs.mapped_items():

            if isinstance(i, AssetActorInput):
                i.actor.set_actor_type(MayaGPUActor)

    def get_valid_versions(self):
        return self.file.get_valid_versions()
