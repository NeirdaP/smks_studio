import logging
import time
import os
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
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFlags(QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled)
        self.setTextAlignment(QtCore.Qt.AlignCenter)


class SceneSection(QtWidgets.QWidget):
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
        self.setHorizontalHeaderLabels(["Reference", "Actor"])
        self.setShowGrid(False)
        self.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.update_view()

    def update_view(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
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

        self.splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.splitter.addWidget(self.assets_table_section)
        self.splitter.addWidget(self.asset_infos)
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
        for i, asset_name in enumerate(selected_assets):
            progress = float(i) / float(len(selected_assets)) * 100
            progress_dialogue.set_progress(section_id, progress)
            progress_dialogue.set_label_text(section_id, "Importing asset '{}'".format(asset_name))
            self.import_asset(asset_name)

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
                    text="Namespace '{}' not handled by the pipe, skipping".format(namespace),
                    parent=self
                ).show()
                continue

            asset = self.assets.get_mapped(asset_name)
            # Center objects
            children = utils.cmds.listRelatives(edit_group, c=True, f=True)
            center_group = self.manager.group_in_world_center(children)
            children = utils.cmds.listRelatives(center_group, c=True, f=True)

            # Remove edit shader
            try:
                utils.cmds.delete(["{}_edit_shader".format(namespace)])
            except ValueError:
                pass

            self.manager.make_gpu_actor(asset, list(children))
            self.manager.make_anim_actor(asset, list(children))

            # Reload it back in scene
            path = self.get_ref_path_from_namespace(namespace)
            utils.load_reference(path, namespace)

            # Inject asset
            self.manager.inject_asset(asset_name=asset_name, objects=children)

            # Remove edited asset
            utils.cmds.delete([edit_group])
            utils.cmds.delete([center_group])

    def get_ref_path_from_namespace(self, namespace):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        return utils.reference_path(namespace)

    def import_asset(self, asset_name, position=None):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_core.naming_conventions import DEFAULT_NAMING_CONVENTION
        from smks_core.rigging.elements import RigElements

        asset = self.assets.get_mapped(asset_name)
        rig_task = asset.get_task_of_type(RigTask)

        if not rig_task:
            MessageBox(title="Import Error", text="Asset '{}' has no rig available", parent=self)
            return

        gpu_actor = rig_task.get_product_of_type(MayaGPUActor)
        gpu_actor.make_product_jobs.last_job().wait()
        gpu_actor_path = gpu_actor.file.get_direct_read_path()

        # Add asset to casting
        casting = self.casting
        casted = casting.add(asset, origin="Set Dress Task")

        # Add to inputs
        inputs = self.inputs
        inputs.update_from_casting()

        # Make hierarchy
        asset_short_type = asset.TYPENAME
        parent_path = "|".join(["ASSETS", asset_short_type, asset_name])
        utils.make_transforms(parent_path)

        # Import as reference
        namespace = casted.reference_id.get()
        utils.add_reference(gpu_actor_path, namespace=namespace, parent=parent_path)

        if position:
            # Set asset position
            naming_convention = DEFAULT_NAMING_CONVENTION
            core_name = naming_convention.get_first_controller_name()

            first_controller_name = naming_convention.get_name(core_name=core_name, item_type=RigElements.CONTROLLER,
                                                               side=None, extra_part='')
            utils.cmds.xform("{}:{}".format(namespace, first_controller_name), t=position, ws=True)

        self.manager.update_view()

    def edit_asset(self):
        from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import maya_functions
        from smks_studio.flow.common.dcc_scripts.maya import utils

        references = maya_functions.get_reference(selection=True)
        for ref in references:
            try:
                namespace = utils.cmds.referenceQuery(ref, namespace=True)
            except RuntimeError:
                continue
            if not utils.cmds.referenceQuery(ref, isLoaded=True):
                continue

            if namespace.startswith(':'):
                namespace = namespace[1:]
            namespace = namespace.split(':')[0]
            if namespace.startswith('CM_'):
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

            meshes = utils.filter_objects(ref, object_types=["mesh"])
            if meshes:
                asset_pos = utils.find_center_position_of_meshes(meshes)
            else:
                gpu = utils.filter_objects(ref, object_types=["gpuCache"])
                asset_pos = utils.cmds.xform(gpu, t=True, q=True, ws=True)

            utils.unload_reference(ref)
            asset = casted.casted.get()
            mod_task = asset.get_task_of_type(ModTask)
            mod_alembic = mod_task.get_product_of_type(MayaModAlembic)
            edit_group = utils.cmds.group(w=True, em=True, n="{}_edit_group".format(namespace))

            utils.import_alembic(
                mod_alembic.file.path(),
                parent=edit_group
            )
            # Remove bake output as it is created when applying changes in case some meshes are added
            bake_output_set = asset.get_bake_output_set_name()
            mod_output_set = asset.get_mod_output_set_name()
            for output_set in (bake_output_set, mod_output_set):
                if utils.cmds.objExists(output_set):
                    utils.cmds.delete([output_set])

            # Move content at the right position in scene
            alembic_content = utils.cmds.listRelatives(edit_group, ad=True)
            utils.cmds.xform(edit_group, t=asset_pos, ws=True)

            # Assign blue shader to show asset is edited
            utils.assign_lambert(alembic_content, "{}_edit_shader".format(namespace), color=(0, 0.5, 1))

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
        self.add_asset_action = assets.add_task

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
        selected_objects = utils.cmds.ls(sl=True, l=True, type="transform")
        if not selected_objects:
            return
        asset_name = self.asset_name.text()
        asset = self.assets.get_mapped(asset_name)

        # Store center pos of bounding box of objects
        asset_pos = self.get_center_position(selected_objects)

        # Place objects in center
        center_group = self.group_in_world_center(selected_objects)
        selected_objects = utils.cmds.listRelatives(center_group, c=True, f=True)

        # Make rig actors first so we can import them right away in the scene,
        # so that artists don't wait the whole process
        self.make_gpu_actor(asset, list(selected_objects))
        self.make_anim_actor(asset, list(selected_objects))

        # Import asset in scene
        self.manager.import_asset(asset_name, asset_pos)

        # Inject in pipeline
        # self.inject_asset(asset_name, selected_objects)

        utils.cmds.delete([center_group])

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

    def group_in_world_center(self, objects):
        """
        Moves given objects at world center based on the meshes bouding boxes contained in given objects
        :param objects: list of dag objects
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils
        objects_center = self.get_center_position(objects)
        mesh_grp = utils.cmds.group(w=True, em=True)
        utils.cmds.xform(mesh_grp, t=objects_center, ws=True)
        utils.cmds.parent(objects, mesh_grp)
        utils.cmds.xform(mesh_grp, t=(0, 0, 0), ws=True)

        return mesh_grp

    def make_anim_actor(self, asset, objects):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_core.rigging.actor import actorize
        dimensions = self.get_dimensions(objects)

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
            gpu_cache_actor.file.local_path(),
            objects=objects,
            start=1, end=1
        )

        gpu_cache_actor.file.push_to_remote(True)

        gpu_cache_actor.do_publish("", True)

    def make_gpu_actor(self, asset, objects):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        from smks_core.rigging.actor import actorize

        rig_task = asset.get_task_of_type(RigTask, create=True)
        gpu_actor = rig_task.get_product_of_type(MayaGPUActor, create=True)

        self.make_gpu_cache(asset, objects)
        cache_node = self.import_gpu_cache(asset, asset.name())

        dimensions = self.get_dimensions(cache_node)
        world_ctrl = actorize(
            [cache_node],
            size=max(dimensions[0], dimensions[2]),
            add_anim_grp=False,
            add_rig_root_grp=True,
            add_bake_output_set=False,
            add_fly=True
        )

        world_ctrl = [str(ctrl) for ctrl in world_ctrl]
        parent = utils.cmds.listRelatives(world_ctrl[0], p=True)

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

    def get_dimensions(self, objects):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_core.utils.maya.bounding_boxes import get_node_dimensions

        dimension = [1, 1, 1]
        for shape in utils.cmds.ls(objects, shapes=True, long=True):
            parent_node = shape[1:].split('|')[0]
            parent_node = ('|' + parent_node) if parent_node else shape
            try:
                dimension = get_node_dimensions(parent_node)
            except Exception:
                pass
            else:
                break
        return dimension

    def inject_asset(self, asset_name, objects):
        from smks_studio.flow.common.dcc_scripts.maya import utils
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

        work.do_publish("Created from {}".format(work.name()), True)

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
        self.layout().addWidget(self.filter_line_edit)
        self.layout().addWidget(self.assets_table)
        self.filter_line_edit.textChanged.connect(self._apply_filter)

    def _apply_filter(self):
        text_filter = self.filter_line_edit.text()
        [self.assets_table.setRowHidden(row_index, False) for row_index in range(self.assets_table.rowCount())]
        if not text_filter:
            return

        for row_index in range(self.assets_table.rowCount()):
            item = self.assets_table.item(row_index, 0)
            name = item.text()
            if text_filter.lower() not in name.lower():
                self.assets_table.setRowHidden(row_index, True)

    def get_selected_assets(self):
        return self.assets_table.get_selected_assets()

    def update_view(self):
        self.assets_table.update_view()


class FilterHeader(QtWidgets.QHeaderView):
    def __init__(self, orientation=QtCore.Qt.Horizontal, parent=None):
        super().__init__(orientation, parent)
        self.filter_buttons_rects = {}
        self.active_combo_box_indices = []

    def paintSection(self, painter, rect, index):
        filter_icon = resources.get_icon(("icons.flow", "filter"))
        style_painter = QtWidgets.QStylePainter(self)
        style = self.style()

        filter_button_rect = QtCore.QRect(rect.x(), rect.y(), rect.height(), rect.height())
        combo_box_option = QtWidgets.QStyleOptionComboBox()

        combo_box_option.initFrom(self)
        combo_box_option.rect = filter_button_rect
        combo_box_option.currentIcon = filter_icon
        combo_box_option.iconSize = QtCore.QSize(rect.height(), rect.height())
        #combo_box_option.editable = True
        # button_option = QtWidgets.QStyleOptionButton()
        # button_option.rect = filter_button_rect
        # button_option.icon = filter_icon
        #
        # button_option.state = QtWidgets.QStyle.State_On
        style.drawComplexControl(QtWidgets.QStyle.CC_ComboBox, combo_box_option, painter)
        self.filter_buttons_rects[index] = filter_button_rect
        text = self.model().headerData(index, self.orientation(), QtCore.Qt.DisplayRole)
        painter.drawText(rect, QtCore.Qt.AlignCenter, text)

    # def mousePressEvent(self, event):
    #     self.active_combo_box_indices = []
    #     mouse_pos = event.pos()
    #     for index, rect in self.filter_buttons_rects.items():
    #         if rect.contains(mouse_pos):
    #             self.active_combo_box_indices.append(index)
    #     super().mousePressEvent(event)
    #
    # def mouseMoveEvent(self, event):
    #     mouse_pos = event.pos()
    #     super().mouseMoveEvent(event)


class AssetsTable(QtWidgets.QTableWidget):
    def __init__(self, assets, parent=None):
        super().__init__(parent)
        self.assets = assets
        self.setColumnCount(2)
        self.verticalHeader().hide()
        self.setHorizontalHeaderLabels(["Asset", "Type"])
        #self.setHorizontalHeader(FilterHeader(parent=self))

        self.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)

        self.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)

        self.setShowGrid(False)
        self.update_view()

    def update_view(self):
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


class AssetInfos(QtWidgets.QWidget):
    def __init__(self, assets, assets_table, parent=None):
        super().__init__(parent)
        self.assets = assets
        self.assets_table = assets_table
        self.setLayout(QtWidgets.QVBoxLayout())

        self._pixmap = QtGui.QPixmap()
        self.preview_image = QtWidgets.QLabel()
        self.preview_image.setAlignment(QtCore.Qt.AlignCenter)
        self.infos = SettingsWidget()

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

        self.layout().addWidget(self.preview_image)
        self.layout().addWidget(self.infos)
        self.set_no_preview_icon()

        self.assets_table.itemSelectionChanged.connect(self.update_view)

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

        # Look for anim actor and gpu actor
        rig_task = asset.get_task_of_type(RigTask)
        if not rig_task:
            self.anim_actor.setText(not_valid.format("No"))
            self.gpu_actor.setText(not_valid.format("No"))
        else:
            anim_actor = rig_task.get_product_of_type(MayaAnimActor)
            if not anim_actor:
                self.anim_actor.setText(not_valid.format("No"))
            else:
                filepath = anim_actor.file.get_direct_read_path()
                if not os.path.exists(filepath):
                    self.anim_actor.setText(not_valid.format("No"))
                else:
                    self.anim_actor.setText(valid.format("Yes"))

            gpu_actor = rig_task.get_product_of_type(MayaGPUActor)
            if not gpu_actor:
                self.gpu_actor.setText(not_valid.format("No"))
            else:
                filepath = gpu_actor.file.get_direct_read_path()
                if not os.path.exists(filepath):
                    self.gpu_actor.setText(not_valid.format("No"))
                else:
                    self.gpu_actor.setText(valid.format("Yes"))

        # Look for render actor
        shading_task = asset.get_task_of_type(MayaShadingTask)
        if not shading_task:
            self.render_actor.setText(not_valid.format("No"))
        else:
            render_actor = shading_task.get_product_of_type(MayaRenderActor)
            if not render_actor:
                self.render_actor.setText(not_valid.format("No"))
            else:
                filepath = render_actor.file.path()
                if not os.path.exists(filepath):
                    self.render_actor.setText(not_valid.format("No"))
                else:
                    self.render_actor.setText(valid.format("Yes"))

    def set_preview_icon(self, path):
        width = self.preview_image.width()
        height = self.preview_image.height()
        pixmap = QtGui.QPixmap(width, height)
        pixmap.load(path)
        scaled_pixmap = pixmap.scaled(width, height, QtCore.Qt.KeepAspectRatio)
        self.preview_image.setPixmap(scaled_pixmap)
        self._pixmap = pixmap

    def set_no_preview_icon(self):

        pixmap = resources.get_icon(("icons.flow", "no_image")).pixmap(self.preview_image.width(), self.preview_image.height())
        self.preview_image.setPixmap(pixmap)
        self._pixmap = pixmap

    def resizeEvent(self, event):
        pixmap = self._pixmap.scaled(self.preview_image.width(), self.preview_image.height(), QtCore.Qt.KeepAspectRatio)
        self.preview_image.setPixmap(pixmap)


class CastingTable(QtWidgets.QTableWidget):
    def __init__(self, casting, parent=None):
        super().__init__(parent)
        self.casting = casting
        self.setColumnCount(2)
        self.verticalHeader().hide()
        self.setHorizontalHeaderLabels(["Asset", "Namespace"])
        self.setShowGrid(False)

        self.update_view()

    def update_view(self):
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

        self.tab_widget = QtWidgets.QTabWidget()
        self.assets_section = AssetsSection(self, project.assets, casting_parent.casting, task.inputs)
        self.scene_section = SceneSection(self, project.assets, casting_parent.casting, task.inputs)
        self.casting_table = CastingTable(casting_parent.casting)

        self.tab_widget.addTab(self.assets_section, "Assets")
        self.tab_widget.addTab(self.scene_section, "Scene")
        self.tab_widget.addTab(self.casting_table, "Casting")

        settings = QtCore.QSettings("Supamonks", "Asset Manager")
        saved_tab_index = settings.value("current_tab")
        if saved_tab_index:
            self.tab_widget.setCurrentIndex(saved_tab_index)

        self.layout().addWidget(self.tab_widget)

        self.tab_widget.currentChanged.connect(self._on_tab_changed)

    def _on_tab_changed(self):
        settings = QtCore.QSettings("Supamonks", "Asset Manager")
        settings.setValue("current_tab", self.tab_widget.currentIndex())

    def import_asset(self, asset, asset_pos=None):
        self.assets_section.import_asset(asset, asset_pos)

    def inject_asset(self, asset_name, objects):
        self.assets_section.create_asset_window.inject_asset(asset_name, objects)

    def make_gpu_actor(self, asset, objects):
        self.assets_section.create_asset_window.make_gpu_actor(asset, objects)

    def make_anim_actor(self, asset, objects):
        self.assets_section.create_asset_window.make_anim_actor(asset, objects)

    def group_in_world_center(self, objects):
        return self.assets_section.create_asset_window.group_in_world_center(objects)

    def update_view(self):
        for widget in [self.assets_section, self.scene_section, self.casting_table]:
            widget.update_view()


class AssetManagerAction(SmksAction):

    casting_parent = flow.Parent(6)
    task = flow.Parent(4)
    work = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        asset_manager = AssetManager(self.root().project(), self.casting_parent, self.task, self.work)
        utils.dock(asset_manager, title="Asset Manager")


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
