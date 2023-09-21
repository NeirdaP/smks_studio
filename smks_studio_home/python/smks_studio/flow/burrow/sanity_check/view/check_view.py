import enum

from qtpy import QtWidgets, QtCore

from smks_studio.flow.burrow.sanity_check.view.style import (icons,
                                                             fonts,
                                                             themes)
from smks_studio.flow.burrow.sanity_check.view import (mutual_widgets,
                                                       utils)

from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State

"""
Display the check tree to run and all the check's interactions (selection, run, reset, etc).
"""


class CheckState(enum.Enum):
    UNCHECKED = QtCore.Qt.CheckState.Unchecked
    PARTIAL = QtCore.Qt.CheckState.PartiallyChecked
    CHECKED = QtCore.Qt.CheckState.Checked


class CheckView(QtWidgets.QWidget):

    def __init__(self, window, sanity_check_model, infos_view, parent=None):
        """GUI part devoted to category > check tree display and all its interactions.

        :param window: The main window of the program
        :param sanity_check_model: Model that contain all the information about
            check and category objects
        :param infos_view: GUI part devoted to check and category information display
        :param parent: Parent of the widget
        """
        super().__init__(parent=parent)

        self.window = window
        self.sanity_check_model = sanity_check_model
        self.infos_view = infos_view

        self._init_widgets()
        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        self.check_all_button.clicked.connect(self.tree.check_all_action)
        self.uncheck_all_button.clicked.connect(self.tree.uncheck_all_action)
        self.expand_all_button.clicked.connect(self.tree.expand_all_action)
        self.collapse_all_button.clicked.connect(self.tree.collapse_all_action)
        # self.reset_all_button.clicked.connect(self.tree.reset_all_action)

    def result_per_check(self):
        """
        :return: dict of sanity check results
        """
        from qtpy import QtCore
        from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State

        result = dict()
        for check_item in self.sanity_ui.check_view.tree.checks_objects:
            name = check_item.name
            if not check_item.is_check():
                result[name] = (State.INIT, "")
                continue

            result[name] = (check_item.check.result.state, check_item.check.result.message)
        return result

    def result_per_status(self):
        """
        :return: dict of sanity check results grouped by logging levels
        """
        from qtpy import QtCore
        from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State

        result = dict({
            State.INIT.value: [], State.VALID.value: [], State.WARNING.value: [],
            State.ERROR.value: [], State.FIX.value: [], State.BLOCKING.value: []
        })
        for check_item in self.tree.checks_objects:
            name = check_item.name
            if not check_item.is_check() or not check_item.check.result.message:
                status = State.INIT.value
                log = ""
            else:
                log = check_item.check.result.message
                status = check_item.check.result.state.value
            result[status].append((name, log))
        return result

    def _init_widgets(self):
        self.tree = TreeModel(self.window, self.sanity_check_model, self.infos_view)

        self.check_all_button = mutual_widgets.ButtonModel(icon=icons.IconGUI.all_checked())
        self.uncheck_all_button = mutual_widgets.ButtonModel(icon=icons.IconGUI.all_unchecked())
        self.expand_all_button = mutual_widgets.ButtonModel(icon=icons.IconGUI.expand_all())
        self.collapse_all_button = mutual_widgets.ButtonModel(icon=icons.IconGUI.collapse_all())
        self.reset_all_button = mutual_widgets.ButtonModel(icon=icons.IconGUI.reset_all())
        self.run_all_button = mutual_widgets.ButtonModel("Run Check(s)",
                                                         icon=icons.IconGUI.run_check())

        self.separator_header = mutual_widgets.LineModel()

        self.header_widget = QtWidgets.QWidget()
        self.footer_widget = QtWidgets.QWidget()

        self.header_layout = QtWidgets.QHBoxLayout()
        self.footer_layout = QtWidgets.QHBoxLayout()
        self.main_layout = QtWidgets.QVBoxLayout(self)

    def _build_ui(self):
        self.reset_all_button.setObjectName("reset_button")

        self.run_all_button.setSizePolicy(QtWidgets.QSizePolicy.Expanding,
                                          QtWidgets.QSizePolicy.Preferred)

        self.header_layout.setContentsMargins(0, 0, 0, 0)
        self.header_layout.addWidget(self.check_all_button)
        self.header_layout.addWidget(self.uncheck_all_button)
        self.header_layout.addWidget(self.separator_header)
        self.header_layout.addWidget(self.expand_all_button)
        self.header_layout.addWidget(self.collapse_all_button)

        self.header_widget.setLayout(self.header_layout)

        self.footer_layout.setContentsMargins(0, 0, 0, 0)
        self.footer_layout.addWidget(self.reset_all_button)
        self.footer_layout.addWidget(self.run_all_button)

        self.footer_widget.setLayout(self.footer_layout)

        self.main_layout.setContentsMargins(5, 5, 0, 5)
        self.main_layout.addWidget(self.header_widget)
        self.main_layout.addWidget(self.tree)
        self.main_layout.addWidget(self.footer_widget)


class TreeModel(QtWidgets.QTreeWidget):

    def __init__(self, window, sanity_check_model, infos_view, parent=None):
        """Widget that contain the category > check tree and feed the Check View part.

        :param window: The main window of the program
        :param sanity_check_model: Model that contain all the information about
            check and category objects
        :param infos_view: GUI part devoted to check and category information display
        :param parent: Parent of the widget
        """
        super().__init__(parent=parent)

        self.window = window
        self.sanity_check_model = sanity_check_model
        self.infos_view = infos_view

        self.categories_objects = []
        self.checks_objects = []

        self.long_operation = None
        self.progress_dialog = None
        self.hovered_item = None

        self.setMouseTracking(True)

        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        for check_items in self.checks_objects:
            check_items.connect_to(self._update_checks_states)

        for category_items in self.categories_objects:
            category_items.connect_to(self._update_category_states)

    def _build_ui(self):
        self.setHeaderHidden(True)
        self.setColumnCount(1)
        self.setAlternatingRowColors(True)
        self.setFocusPolicy(QtCore.Qt.NoFocus)

        self._populate_model()
        self.resizeColumnToContents(0)

    def _populate_model(self):
        item_font = fonts.FontsGUI()

        for category in self.sanity_check_model.categories:
            category_item = QtWidgets.QTreeWidgetItem(self)
            category_item.setExpanded(True)
            category_item.setFont(0, item_font.category_font())
            category_item.setFlags(category_item.flags() | QtCore.Qt.ItemIsTristate)
            category_item.setBackgroundColor(0, themes.UITheme.mid_gray())
            category_item.setBackgroundColor(1, themes.UITheme.mid_gray())

            category_item_content = TreeCategoryItemWidget(category.name)
            self.setItemWidget(category_item, 0, category_item_content)
            item = CategoryItem(category, category_item_content, category_item)
            self.categories_objects.append(item)

            for check in category.all_sanity:
                check_item = QtWidgets.QTreeWidgetItem(category_item)
                check_item.setFont(0, item_font.check_font())
                check_item_content = TreeCheckItemWidget(check.name)

                self.setItemWidget(check_item, 0, check_item_content)
                item = CheckItem(check, check_item_content, check_item, category.name)
                self.checks_objects.append(item)

        self._init_checks_states()

    def _init_checks_states(self):
        for check_object in self.checks_objects:
            parent_object = self.sanity_check_model.get_parent_object(check_object.get_name())
            parent_initial_state = parent_object.initial_state if parent_object is not None \
                else True
            check_object.initialize(parent_initial_state)

        for category_object in self.categories_objects:
            category_object.initialize(self.get_numb_check_in_category(category_object))

    def _update_checks_states(self):
        with utils.block_method_signals(self):
            for check in self.sanity_check_model.ordered_checks:
                if check in self.sanity_check_model.family_tree.keys():
                    for check_object in self.checks_objects:
                        if check == check_object.check:
                            for child in self.sanity_check_model.family_tree[check]:
                                if not check_object.is_check():
                                    self.get_check_object(
                                        child).tree_check_item_widget.uncheck_and_disable()
                                else:
                                    self.get_check_object(child).tree_check_item_widget.undisabled()
            for category_object in self.categories_objects:
                category_object.initialize(self.get_numb_check_in_category(category_object))

    def _update_category_states(self):
        with utils.block_method_signals(self):
            for category_object in self.categories_objects:
                category_state = category_object.get_state()
                if category_state == CheckState.UNCHECKED.value:
                    for check in category_object.category.all_sanity:
                        self.get_check_object(check).tree_check_item_widget.uncheck()
                else:
                    for check in category_object.category.all_sanity:
                        if self.get_check_object(check).tree_check_item_widget.is_enabled():
                            self.get_check_object(check).tree_check_item_widget.check()
            for category_object in self.categories_objects:
                category_object.initialize(self.get_numb_check_in_category(category_object))

    def check_all_action(self):
        for check in self.sanity_check_model.ordered_checks:
            for check_object in self.checks_objects:
                if check == check_object.check:
                    check_object.tree_check_item_widget.check()

    def uncheck_all_action(self):
        for check_item in self.checks_objects:
            check_item.tree_check_item_widget.uncheck()

    def expand_all_action(self):
        for category_item in self.categories_objects:
            category_item.tree_category_tem_widget.setExpanded(True)

    def collapse_all_action(self):
        for category_item in self.categories_objects:
            category_item.tree_category_tem_widget.setExpanded(False)

    def reset_all_action(self):
        for check_object in self.checks_objects:
            if check_object.is_check():
                check_object.reset()

    def get_number_of_checked(self):
        result = 0
        for check_item in self.checks_objects:
            if check_item.is_check():
                result = result + 1
        return result

    def selected_item(self, name):
        for check_object in self.checks_objects:
            if check_object.get_name() == name:
                self.setCurrentItem(check_object.tree_widget)

    def get_check_object(self, check):
        for check_object in self.checks_objects:
            if check_object.check == check:
                return check_object

    def get_category_object(self, category):
        for category_object in self.categories_objects:
            if category_object.category == category:
                return category_object

    def get_numb_check_in_category(self, category):
        all_check = 0
        for check_item in self.checks_objects:
            if check_item.get_category_name() == category.get_name():
                if check_item.is_check():
                    all_check = all_check + 1
        return all_check


class CategoryItem:

    def __init__(self, category, tree_category_item_widget, tree_widget):
        self.category = category
        self.tree_category_item_widget = tree_category_item_widget
        self.tree_widget = tree_widget

    def is_check(self):
        return self.tree_category_item_widget.checkbox_state() == CheckState.CHECKED.value

    def get_name(self):
        return self.category.name

    def connect_to(self, function):
        self.tree_category_item_widget.state_category_changed.connect(function)

    def initialize(self, all_check):
        if all_check == len(self.category.all_sanity):
            self.tree_category_item_widget.checkbox_item.setCheckState(CheckState.CHECKED.value)
        elif all_check == 0:
            self.tree_category_item_widget.checkbox_item.setCheckState(CheckState.UNCHECKED.value)
        else:
            self.tree_category_item_widget.checkbox_item.setCheckState(CheckState.PARTIAL.value)

    def get_state(self):
        return self.tree_category_item_widget.checkbox_item.checkState()


class TreeCategoryItemWidget(QtWidgets.QWidget):
    state_category_changed = QtCore.Signal()

    def __init__(self, title, parent=None):
        """Define the TreeModel item to be dispatched as check item.

        :param title: Define the actual name of the item
        :type title: str
        :param is_a_check: Define if the element is a check or a category
        :type is_a_check: bool
        """

        super().__init__(parent=parent)

        self.checkbox_item = QtWidgets.QCheckBox()
        self.checkbox_item.setTristate(True)
        self.checkbox_item.setText(title)

        self.main_layout = QtWidgets.QHBoxLayout(self)

        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        self.checkbox_item.stateChanged.connect(self._on_state_changed)

    def _build_ui(self):
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.addWidget(self.checkbox_item)

    def checkbox_state(self):
        return self.checkbox_item.checkState()

    def force_checkbox_check(self):
        self.checkbox_item.setCheckState(CheckState.CHECKED.value)

    def force_checkbox_partial(self):
        self.checkbox_item.setCheckState(CheckState.PARTIAL.value)

    def force_checkbox_uncheck(self):
        self.checkbox_item.setCheckState(CheckState.UNCHECKED.value)

    def _on_state_changed(self):
        self.state_category_changed.emit()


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
    state_check_changed = QtCore.Signal()

    def __init__(self, title, parent=None):
        """Define the TreeModel item to be dispatched as check item.

        :param title: Define the actual name of the item
        :type title: str
        :param is_a_check: Define if the element is a check or a category
        :type is_a_check: bool
        """
        super().__init__(parent=parent)

        self.checkbox_item = QtWidgets.QCheckBox()
        self.checkbox_item.setText(title)
        self.line_item = None
        self.item_widget = QtWidgets.QLabel()

        self.main_layout = QtWidgets.QHBoxLayout(self)

        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        self.checkbox_item.stateChanged.connect(self._on_state_changed)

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

    def _on_state_changed(self):
        self.state_check_changed.emit()
