from qtpy import QtWidgets, QtCore
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State
from smks_studio.flow.burrow.sanity_check.view import mutual_widgets
from smks_studio.flow.burrow.sanity_check.view.style import icons


class CheckItem:

    def __init__(self, check, check_item_widget, tree_widget, category_name):
        """Define the check model use by the view.

        :param SanityCheck check: The actual check object
        :param CheckItemWidget check_item_widget: The combined elements that constitute the QWidget
        :param QTreeWidgetItem tree_widget: QTreeItem that hold the check_item_widget
        :param str category_name: The check's category name
        """
        self.check = check
        self.check_item_widget = check_item_widget
        self.tree_widget = tree_widget
        self.category_name = category_name

    def connect_to(self, function):
        """Connect the check_item_widget to update the check state.
        """
        self.check_item_widget.state_check_changed.connect(function)

    def initialize(self, parent_initial_state):
        """Initialize the checkboxes initial states.
        """
        check_state = self.check.initial_state and parent_initial_state
        self.check_item_widget.checkbox_item.setChecked(check_state)
        self.check_item_widget.checkbox_item.setDisabled(not parent_initial_state)

    def update_check_icon(self):
        """Update the icon and widget state used depending of the result state.
        """
        if self.check.result.state == State.VALID:
            self.check_item_widget.set_icon(icons.IconGUI.check_valid(), False)
        elif self.check.result.state == State.WARNING:
            self.check_item_widget.set_icon(icons.IconGUI.check_warning(), self.check.has_a_fix())
        elif self.check.result.state == State.BLOCKING:
            self.check_item_widget.set_icon(icons.IconGUI.check_blocking(), self.check.has_a_fix())
        elif self.check.result.state == State.EXCEPTION:
            self.check_item_widget.set_icon(icons.IconGUI.check_error(), self.check.has_a_fix())
        elif self.check.result.state == State.ERROR:
            self.check_item_widget.set_icon(icons.IconGUI.check_blocking(), False)
            self.check_item_widget.text.setEnabled(False)

    def reset(self):
        """Reset all elements to their initial state.
        """
        self.check.reset_result()
        self.check_item_widget.reset_line()
        self.check_item_widget.text.setEnabled(True)

    def is_checked(self):
        """Get the current check state of the widget checkbox.
        """
        return self.check_item_widget.is_checked()

    def is_enabled(self):
        """Get the current state of the widget checkbox.
        """
        return self.check_item_widget.is_enabled()

    def get_name(self):
        """Get the name of the current check object.
        """
        return self.check.name

    def get_category_name(self):
        """Get the name of the current check object.
        """
        return self.category_name

    def set_check(self):
        """Set the checkbox check state as True.
        """
        self.check_item_widget.set_check(True)

    def set_uncheck(self):
        """Set the checkbox check state as False.
        """
        self.check_item_widget.set_check(False)

    def set_disabled(self, state):
        """Set the checkbox widget state.

        :param bool state: The wanted checkbox state
        """
        self.check_item_widget.setDisabled(state)


class CheckItemWidget(QtWidgets.QWidget):
    state_check_changed = QtCore.Signal(str)

    def __init__(self, name, parent=None):
        """Combined widgets that compose a QTreeWidgetItem.

        :param str name: Name of the current check
        """
        super().__init__(parent=parent)

        self.name = name
        self.checkbox_item = QtWidgets.QCheckBox()
        self.text = QtWidgets.QLabel(name)
        self.line_item = None
        self.auto_fix_item = QtWidgets.QLabel()
        self.item_widget = QtWidgets.QLabel()
        self.icon_size = 17

        self.main_layout = QtWidgets.QHBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.addWidget(self.checkbox_item)
        self.main_layout.addWidget(self.text)
        self.main_layout.setAlignment(QtCore.Qt.AlignLeft)

        self.checkbox_item.stateChanged.connect(self._on_state_changed)

    def _on_state_changed(self):
        """Emits a signal that is passed to the parent category.
        """
        self.state_check_changed.emit(self.name)

    def set_icon(self, icon, has_a_fix):
        """Set the icon and a line to the current check.

        :param QPixmap icon: The icon to be set
        """
        if self.line_item is None:
            self.line_item = mutual_widgets.LineModel(1, 1)
            self.line_item.setSizePolicy(
                QtWidgets.QSizePolicy.Expanding,
                QtWidgets.QSizePolicy.Preferred
            )
            self.main_layout.addWidget(self.line_item)

        if has_a_fix:
            auto_fix_icon = icons.IconGUI.auto_fix()
            self.auto_fix_item.setPixmap(auto_fix_icon.scaled(
                self.icon_size,
                self.icon_size,
                QtCore.Qt.KeepAspectRatio,
                QtCore.Qt.SmoothTransformation
            ))
            self.main_layout.addWidget(self.auto_fix_item)

        self.item_widget.setPixmap(icon.scaled(
            self.icon_size,
            self.icon_size,
            QtCore.Qt.KeepAspectRatio,
            QtCore.Qt.SmoothTransformation
        ))
        self.main_layout.addWidget(self.item_widget)

    def reset_line(self):
        """Reset the line and icon widgets to None
        """
        self.item_widget.deleteLater()
        self.item_widget = QtWidgets.QLabel()

        if self.line_item is not None:
            self.line_item.deleteLater()
            self.line_item = None

    def is_checked(self):
        """Get the current check state of the widget checkbox.

        :return: The checkbox widget check state
        :rtype: bool
        """
        return self.checkbox_item.isChecked()

    def is_enabled(self):
        """Get the current state of the widget checkbox.

        :return: The state of the checkbox widget
        :rtype: bool
        """
        return self.checkbox_item.isEnabled()

    def set_check(self, check_state):
        """Set the checkbox widget check state.

        :param bool check_state: The wanted check state
        """
        self.checkbox_item.setChecked(check_state)
