import enum

from qtpy import QtWidgets, QtCore

from smks_studio.flow.burrow.sanity_check.view.category_items import CategoryItem, \
    CategoryItemWidget
from smks_studio.flow.burrow.sanity_check.view.check_items import CheckItem, CheckItemWidget
from smks_studio.flow.burrow.sanity_check.view.style import (icons,
                                                             fonts,
                                                             themes)
from smks_studio.flow.burrow.sanity_check.view import (mutual_widgets,
                                                       utils)
from smks_studio.flow.burrow.sanity_check.view.utils import CheckState

"""
Display the check tree to run and all the check's interactions (selection, run, reset, etc).
"""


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

    def result_per_check(self):
        """
        :return: dict of sanity check results
        """
        from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State

        result = dict()
        for sanity_check, check_item in self.sanity_ui.check_view.tree.checks_objects.items():
            name = sanity_check.name
            if check_item.checkState(0) != QtCore.Qt.Checked:
                result[name] = (State.INIT, "")
                continue

            result[name] = (sanity_check.result.state, sanity_check.result.message)
        return result

    def result_per_status(self):
        """
        :return: dict of sanity check results grouped by logging levels
        """
        from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State

        result = dict({
            State.INIT.value: [], State.VALID.value: [], State.WARNING.value: [],
            State.ERROR.value: [], State.FIX.value: [], State.BLOCKING.value: []
        })
        for sanity_check, check_item in self.tree.checks_objects.items():
            name = sanity_check.name
            if check_item.checkState(0) != QtCore.Qt.Checked or not sanity_check.result.message:
                status = State.INIT.value
                log = ""
            else:
                log = sanity_check.result.message
                status = sanity_check.result.state.value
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

        self.spacer_item = QtWidgets.QSpacerItem(0,
                                                 0,
                                                 QtWidgets.QSizePolicy.Expanding,
                                                 QtWidgets.QSizePolicy.Preferred)

        self.header_widget = QtWidgets.QWidget()
        self.footer_widget = QtWidgets.QWidget()

        self.header_layout = QtWidgets.QHBoxLayout()
        self.footer_layout = QtWidgets.QHBoxLayout()
        self.main_layout = QtWidgets.QVBoxLayout(self)

    def _build_ui(self):
        self.reset_all_button.setObjectName("reset_button")
        # self.reset_all_button.setDisabled(True)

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

        self.categories_objects = {}
        self.checks_objects = {}

        self.long_operation = None
        self.progress_dialog = None
        self.hovered_item = None

        self.setMouseTracking(True)

        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        self.itemChanged.connect(self._update_checks_states)

    def get_hovered_item(self, cursor_position):
        """Get the current mouse hovered item of the widget (CURRENTLY UNUSED).

        :param cursor_position: The current position of the cursor
        """
        return self.itemFromIndex(self.indexAt(cursor_position))

    def _build_ui(self):
        self.setHeaderHidden(True)
        self.setColumnCount(2)
        self.setAlternatingRowColors(True)
        self.setFocusPolicy(QtCore.Qt.NoFocus)

        self._populate_model()
        self.resizeColumnToContents(0)

    def _populate_model(self):
        item_font = fonts.FontsGUI()

        for category in self.sanity_check_model.categories:
            category_item = QtWidgets.QTreeWidgetItem(self, [category.name])
            category_item.setExpanded(True)
            category_item.setFont(0, item_font.category_font())
            category_item.setFlags(category_item.flags() | QtCore.Qt.ItemIsTristate)
            category_item.setBackgroundColor(0, themes.UITheme.mid_gray())
            category_item.setBackgroundColor(1, themes.UITheme.mid_gray())

            self.categories_objects[category] = category_item

            for check in category.all_sanity:
                check_item = QtWidgets.QTreeWidgetItem(category_item, [check.name])
                check_item.setFont(0, item_font.check_font())

                self.checks_objects[check] = check_item

        self._init_checks_states()

    def _init_checks_states(self):
        for check_object, check_item in self.checks_objects.items():
            initial_state = check_object.initial_state
            parent_initial_state = True
            parent_object = self.sanity_check_model.get_parent_object(check_object.name)

            if parent_object is not None:
                parent_initial_state = parent_object.initial_state

            check_state = initial_state and parent_initial_state

            check_item.setCheckState(0, utils.WidgetStates.checked() if check_state else States.unchecked())
            check_item.setDisabled(not parent_initial_state)

    def _update_checks_states(self):
        with utils.block_method_signals(self):
            for check in self.sanity_check_model.ordered_checks:
                if check in self.sanity_check_model.family_tree.keys():
                    for check_object, check_item in self.checks_objects.items():
                        if check == check_object:
                            for child in self.sanity_check_model.family_tree[check]:
                                if self.checks_objects[check].checkState(0) == States.unchecked():
                                    self.checks_objects[child].setCheckState(0, States.unchecked())
                                    self.checks_objects[child].setDisabled(True)
                                else:
                                    self.checks_objects[child].setDisabled(False)

    def check_all_action(self):
        """
        Action for button Check all : all elements are checked
        """
        for check in self.sanity_check_model.ordered_checks:
            for check_object, check_item in self.checks_objects.items():
                if check == check_object:
                    check_item.setCheckState(0, utils.WidgetStates.checked())

    def uncheck_all_action(self):
        """
        Action for button Uncheck all : all elements are unchecked
        """
        for check_item in self.checks_objects.values():
            check_item.setCheckState(0, utils.WidgetStates.unchecked())

    def expand_all_action(self):
        """
        Action for button Expand all : expand all category widget
        """
        for category_item in self.categories_objects.values():
            category_item.setExpanded(True)

    def collapse_all_action(self):
        """
        Action for button Collapse all : collapse all category widget
        """
        for category_item in self.categories_objects.values():
            category_item.setExpanded(False)

    def reset_all_action(self):
        """
        Reset the results of the checked lines
        """
        for check_object, check_item in self.checks_objects.items():
            if check_item.checkState(0) == utils.WidgetStates.checked():
                check_object.reset_result()
                self.removeItemWidget(check_item, 1)
                self.window.update_view()

    def get_number_of_checked(self):
        """
        Return the number of check
        """
        result = 0
        for check_item in self.checks_objects.values():
            if check_item.checkState(0) == utils.WidgetStates.checked():
                result = result + 1
        return result

    def selected_item(self, name):
        """
        Select a check, it's used for link in rapport
        :param name: name of the check
        :type name: str
        """
        for check_object, check_item in self.checks_objects.items():
            if check_object.name == name:
                self.setCurrentItem(check_item)
    def get_check_object(self, check):
        """
        Return CheckItem by the check data
        :param check:current Check
        :type check: CheckItem
        """
        for check_object in self.checks_objects:
            if check_object.check == check:
                return check_object

    def get_check_object_by_name(self, name):
        """
        Return CheckItem by the check name
        :param name: name of the check
        :type name: str
        """
        for check_object in self.checks_objects:
            if check_object.get_name() == name:
                return check_object

    def get_category_object(self, category):
        """
        Return CategoryItem by the category data
        :param category: current category
        :type category: Category
        """
        for category_object in self.categories_objects:
            if category_object.category == category:
                return category_object

    def get_check_category_by_name(self, name):
        """
        Return CategoryItem by the category name
        :param name: name of the category
        :type name: str
        """
        for category_object in self.categories_objects:
            if category_object.get_name() == name:
                return category_object

    def get_numb_check_in_category(self, category):
        """
        Return the number of check's check for a category
        :param category: the specific category
        :param category: CategoryItem
        """
        all_check = 0
        for check in category.get_all_sanity():
            if self.get_check_object(check).is_checked():
                all_check = all_check + 1
        return all_check


class TreeItemWidget(QtWidgets.QWidget):

    def __init__(self, is_hovered, parent=None):
        """Widget that display either a check's status icon or a run solo button.
        The run solo button is currently unused.

        :param is_hovered: Determine if the widget is mouse hovered
        :type is_hovered: bool
        """
        super().__init__(parent=parent)

        self.is_hovered = is_hovered

        self._init_widgets()
        self._build_ui()

    def _init_widgets(self):
        if not self.is_hovered:
            self.item_widget = QtWidgets.QLabel()
        else:
            self.item_widget = mutual_widgets.ButtonModel(icon=icons.IconGUI.run_check())

        self.main_layout = QtWidgets.QHBoxLayout(self)

        self.type_check = type(self.item_widget) is QtWidgets.QLabel

    def _build_ui(self):
        if self.type_check:
            self.item_widget.setAlignment(QtCore.Qt.AlignCenter)

        self.main_layout.addWidget(self.item_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)

    def set_icon(self, icon):
        icon_size = 17

        if self.type_check:
            self.item_widget.setPixmap(icon.scaled(icon_size,
                                                   icon_size,
                                                   QtCore.Qt.KeepAspectRatio,
                                                   QtCore.Qt.SmoothTransformation))
