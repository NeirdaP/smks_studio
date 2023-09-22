from qtpy import QtWidgets, QtCore
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State
from smks_studio.flow.burrow.sanity_check.view import mutual_widgets
from smks_studio.flow.burrow.sanity_check.view.style import icons


class CheckItem:

    def __init__(self, check, tree_check_item_widget, tree_widget, category_name):
        self.check = check
        self.tree_check_item_widget = tree_check_item_widget
        self.tree_widget = tree_widget
        self.category_name = category_name

    def is_check(self):
        return self.tree_check_item_widget.is_checked()

    def get_name(self):
        return self.check.name

    def connect_to(self, function):
        self.tree_check_item_widget.state_check_changed.connect(function)

    def initialize(self, parent_initial_state):
        check_state = self.check.initial_state and parent_initial_state
        self.tree_check_item_widget.checkbox_item.setChecked(check_state)
        self.tree_check_item_widget.checkbox_item.setDisabled(not parent_initial_state)

    def get_category_name(self):
        return self.category_name

    def run_check(self):
        if self.check.result.state == State.VALID:
            self.tree_check_item_widget.set_icon(icons.IconGUI.check_valid())
        elif self.check.result.state == State.WARNING:
            self.tree_check_item_widget.set_icon(icons.IconGUI.check_warning())
        elif self.check.result.state == State.BLOCKING:
            self.tree_check_item_widget.set_icon(icons.IconGUI.check_blocking())

    def reset(self):
        self.check.reset_result()
        self.tree_check_item_widget.reset_line()


class TreeCheckItemWidget(QtWidgets.QWidget):
    state_check_changed = QtCore.Signal(str)

    def __init__(self, title, parent=None):
        """Define the TreeModel item to be dispatched as check item.

        :param title: Define the actual name of the item
        :type title: str
        :param is_a_check: Define if the element is a check or a category
        :type is_a_check: bool
        """
        super().__init__(parent=parent)

        self.checkbox_item = QtWidgets.QCheckBox()
        self.name = title
        self.checkbox_item.setText(title)
        self.line_item = None
        self.item_widget = QtWidgets.QLabel()

        self.main_layout = QtWidgets.QHBoxLayout(self)

        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        self.checkbox_item.stateChanged.connect(self._on_state_changed)

    def _on_state_changed(self):
        self.state_check_changed.emit(self.name)

    def _build_ui(self):
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.addWidget(self.checkbox_item)

    def is_checked(self):
        return self.checkbox_item.isChecked()

    def set_icon(self, icon):
        if self.line_item is None:
            self.line_item = mutual_widgets.LineModel(1, 1)
            self.line_item.setSizePolicy(QtWidgets.QSizePolicy.Expanding,
                                         QtWidgets.QSizePolicy.Preferred)
            self.main_layout.addWidget(self.line_item)
        self.item_widget.setPixmap(icon)
        self.main_layout.addWidget(self.item_widget)

    def reset_line(self):
        if self.line_item is not None:
            self.line_item.deleteLater()
            self.line_item = None
        self.item_widget.deleteLater()
        self.item_widget = QtWidgets.QLabel()

    def uncheck_and_disable(self):
        self.checkbox_item.setChecked(False)
        self.checkbox_item.setDisabled(True)

    def check_and_undisabled(self):
        self.checkbox_item.setChecked(True)
        self.checkbox_item.setDisabled(False)

    def undisabled(self):
        self.checkbox_item.setDisabled(False)

    def disabled(self):
        self.checkbox_item.setDisabled(True)

    def check(self):
        self.checkbox_item.setChecked(True)

    def uncheck(self):
        self.checkbox_item.setChecked(False)

    def is_enabled(self):
        return self.checkbox_item.isEnabled()
