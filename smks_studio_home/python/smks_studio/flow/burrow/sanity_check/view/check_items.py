from qtpy import QtWidgets, QtCore
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State
from smks_studio.flow.burrow.sanity_check.view import mutual_widgets
from smks_studio.flow.burrow.sanity_check.view.style import icons


class CheckItem:

    def __init__(self, check, check_item_widget, tree_widget, category_name):
        """
        Define the check model use by the view.

        :param check: the check data
        :type check: smks_studio.flow.burrow.sanity_check.sanity_check_model.SanityCheck
        :param check_item_widget: Define all visuel elements
        :type check_item_widget: CheckItemWidget
        :param tree_widget: tree element
        :type tree_widget: QTreeWidgetItem
        :param category_name: check's category name
        :type category_name: str
        """
        self.check = check
        self.check_item_widget = check_item_widget
        self.tree_widget = tree_widget
        self.category_name = category_name

    def connect_to(self, function):
        """
        Connect check_item_widget to the check_view's function
        """
        self.check_item_widget.state_check_changed.connect(function)

    def initialize(self, parent_initial_state):
        """
        Initialize the checkbox
        """
        check_state = self.check.initial_state and parent_initial_state
        self.check_item_widget.checkbox_item.setChecked(check_state)
        self.check_item_widget.checkbox_item.setDisabled(not parent_initial_state)

    def update_check_icon(self):
        """
        Define icon in function of the result state
        """
        if self.check.result.state == State.VALID:
            self.check_item_widget.set_icon(icons.IconGUI.check_valid())
        elif self.check.result.state == State.WARNING:
            self.check_item_widget.set_icon(icons.IconGUI.check_warning())
        elif self.check.result.state == State.BLOCKING:
            self.check_item_widget.set_icon(icons.IconGUI.check_blocking())
        elif self.check.result.state == State.ERROR:
            self.check_item_widget.set_icon(icons.IconGUI.check_blocking())
            self.check_item_widget.text.setEnabled(False)

    def reset(self):
        """
        Reset all elements
        """
        self.check.reset_result()
        self.check_item_widget.reset_line()
        self.check_item_widget.text.setEnabled(True)

    def is_checked(self):
        """
        Return if the checkbox is checked
        """
        return self.check_item_widget.is_checked()

    def is_enabled(self):
        """
        Return if the checkbox is enabled
        """
        return self.check_item_widget.is_enabled()

    def get_name(self):
        """
        Return Check name
        """
        return self.check.name

    def get_category_name(self):
        """
        Return category name
        """
        return self.category_name

    def set_check(self):
        """
        Check the checkbox
        """
        self.check_item_widget.set_check(True)

    def set_uncheck(self):
        """
        Check the checkbox
        """
        self.check_item_widget.set_check(False)

    def set_disabled(self, is_disabled):
        """
        Make checkbox usable or not
        :param is_disabled: define if checkbox is usable
        :type is_disabled: bool
        """
        self.check_item_widget.checkbox_item.setDisabled(is_disabled)


class CheckItemWidget(QtWidgets.QWidget):
    state_check_changed = QtCore.Signal(str)

    def __init__(self, name, parent=None):
        """
        Define all visual elements use in the check line.
        :param name: Define the check name
        :type name: str
        """
        super().__init__(parent=parent)

        self.name = name

        self.checkbox_item = QtWidgets.QCheckBox()
        self.text = QtWidgets.QLabel(name)
        self.line_item = None
        self.item_widget = QtWidgets.QLabel()
        self.icon_size = 17

        self.main_layout = QtWidgets.QHBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.addWidget(self.checkbox_item)
        self.main_layout.addWidget(self.text)
        self.main_layout.setAlignment(QtCore.Qt.AlignLeft)

        self.checkbox_item.stateChanged.connect(self._on_state_changed)

    def _on_state_changed(self):
        """
        Emits a signal to announce a change for the category
        """
        self.state_check_changed.emit(self.name)

    def set_icon(self, icon):
        """
        Add Line (if it's not actually here) and Icon
        :param icon: the icon
        :type icon: IconGUI
        """
        if self.line_item is None:
            self.line_item = mutual_widgets.LineModel(1, 1)
            self.line_item.setSizePolicy(
                QtWidgets.QSizePolicy.Expanding,
                QtWidgets.QSizePolicy.Preferred
            )
            self.main_layout.addWidget(self.line_item)

        self.item_widget.setPixmap(icon.scaled(
            self.icon_size,
            self.icon_size,
            QtCore.Qt.KeepAspectRatio,
            QtCore.Qt.SmoothTransformation
        ))
        self.main_layout.addWidget(self.item_widget)

    def reset_line(self):
        """
        Delete Line and Icon
        """
        self.item_widget.deleteLater()
        self.item_widget = QtWidgets.QLabel()

        if self.line_item is not None:
            self.line_item.deleteLater()
            self.line_item = None

    def is_checked(self):
        return self.checkbox_item.isChecked()

    def is_enabled(self):
        return self.checkbox_item.isEnabled()

    def set_disabled(self, is_disabled):
        self.checkbox_item.setDisabled(is_disabled)

    def set_check(self, is_check):
        self.checkbox_item.setChecked(is_check)
