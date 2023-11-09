from qtpy import QtWidgets, QtCore

from smks_studio.flow.burrow.sanity_check.view.category_items import (
    CategoryItem, CategoryItemWidget
)
from smks_studio.flow.burrow.sanity_check.view.check_items import (
    CheckItem, CheckItemWidget
)
from smks_studio.flow.burrow.sanity_check.view.style import (
    icons, fonts, themes
)
from smks_studio.flow.burrow.sanity_check.view import (
    mutual_widgets, utils
)
from smks_studio.flow.burrow.sanity_check.view.utils import CheckState


"""Draw the tree panel that contains all the checks to run and their interactions
(selection, run, reset, etc).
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
        self.tree = None  # type: TreeModel
        self.sanity_ui = None  # type: SanityUI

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

        for check_item in self.tree.checks_objects:
            name = check_item.check.name
            if not check_item.is_checked():
                result[name] = (State.INIT, "")
                continue

            result[name] = (check_item.check.result.state, check_item.check.result.message)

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

        for check_item in self.tree.checks_objects:
            name = check_item.check.name
            if not check_item.is_checked() or not check_item.check.result.message:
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
        self.reset_initial_state_button = mutual_widgets.ButtonModel(
            icon=icons.IconGUI.reset_initial_state()
        )
        self.run_all_button = mutual_widgets.ButtonModel(
            "Run Check(s)", icon=icons.IconGUI.run_check()
        )
        self.line_separator = mutual_widgets.LineModel(0, 1)

        self.header_widget = QtWidgets.QWidget()
        self.footer_widget = QtWidgets.QWidget()

        self.header_layout = QtWidgets.QHBoxLayout()
        self.footer_layout = QtWidgets.QHBoxLayout()
        self.main_layout = QtWidgets.QVBoxLayout(self)

    def _build_ui(self):
        self.reset_all_button.setObjectName("reset_button")
        self.reset_all_button.setDisabled(True)

        self.reset_initial_state_button.setObjectName("reset_initial_state")
        self.reset_initial_state_button.setDisabled(True)

        self.run_all_button.setSizePolicy(
            QtWidgets.QSizePolicy.Expanding,
            QtWidgets.QSizePolicy.Preferred
        )

        self.header_layout.setContentsMargins(0, 0, 0, 0)
        self.header_layout.addWidget(self.check_all_button)
        self.header_layout.addWidget(self.uncheck_all_button)
        self.header_layout.addWidget(self.line_separator)
        self.header_layout.addWidget(self.reset_initial_state_button)
        self.header_layout.addSpacerItem(QtWidgets.QSpacerItem(
            0, 0,
            QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred
        ))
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
        self.checks_objects = []  # type: list[CheckItem]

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

    def get_hovered_item(self, cursor_position):
        """Get the current mouse hovered item of the widget (CURRENTLY UNUSED).

        :param cursor_position: The current position of the cursor
        """
        return self.itemFromIndex(self.indexAt(cursor_position))

    def _build_ui(self):
        self.setHeaderHidden(True)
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

            category_item_content = CategoryItemWidget(category.name)
            self.setItemWidget(category_item, 0, category_item_content)
            item = CategoryItem(category, category_item_content, category_item)
            self.categories_objects.append(item)

            for check in category.all_sanity:
                check_item = QtWidgets.QTreeWidgetItem(category_item)
                check_item.setFont(0, item_font.check_font())
                check_item_content = CheckItemWidget(check.name)

                self.row_original_foreground = check_item.foreground(0)
                self.setItemWidget(check_item, 0, check_item_content)
                item = CheckItem(check, check_item_content, check_item, category.name)
                self.checks_objects.append(item)

        self.init_checks_states()

    def init_checks_states(self):
        """
        Initialize all check's state and category's state for the beginning
        """
        for check_object in self.checks_objects:
            parent_object = self.sanity_check_model.get_parent_object(check_object.get_name())
            parent_initial_state = parent_object.initial_state if parent_object is not None \
                else True
            check_object.initialize(parent_initial_state)

        for category_object in self.categories_objects:
            category_object.initialize(self.get_numb_check_in_category(category_object))

    def _update_checks_states(self, check_name):
        """
        Update check's state when user clicks
        :param check_name:str name of the current check
        """
        with utils.block_method_signals(self):
            current_check = self.get_check_object_by_name(check_name)

            if current_check.check in self.sanity_check_model.family_tree.keys():
                for child in self.sanity_check_model.family_tree[current_check.check]:
                    if not current_check.is_checked():
                        self.get_check_object(child).set_disabled(True)
                        self.get_check_object(child).set_uncheck()
                    else:
                        self.get_check_object(child).set_disabled(False)

            for category in self.categories_objects:
                category.initialize(self.get_numb_check_in_category(category))

        self.window.update_run_button_state()

    def _update_category_states(self, category_name):
        """
        Update category's state when user clicks
        :param category_name:str name of the current category
        """
        with utils.block_method_signals(self):
            current_category = self.get_check_category_by_name(category_name)
            category_state = current_category.get_state()

            if category_state == CheckState.UNCHECKED.value:
                for check in current_category.get_all_sanity():
                    self.get_check_object(check).set_uncheck()
            elif category_state == CheckState.CHECKED.value:
                if self.check_all_in_category(current_category) == 0:
                    current_category.pass_partial(True)
            elif category_state == CheckState.PARTIAL.value:
                nb_changed = self.get_nb_change_in_category(current_category)

                if nb_changed == len(current_category.get_all_sanity()):
                    current_category.pass_partial(False)
                else:
                    self.check_all_in_category(current_category)

    def check_all_in_category(self, category):
        """
        Check all check box of the current category if there are enable and return the change number
        :param category:current Category
        :type category: CategoryItem
        """
        nb_changed = 0

        for check in category.get_all_sanity():
            check_object = self.get_check_object(check)

            if not check_object.is_checked() and check_object.is_enabled():
                check_object.set_check()
                nb_changed = nb_changed + 1

        return nb_changed

    def get_nb_change_in_category(self, category):
        """
        Return the number of check boxes that can be ticked
        :param category:current Category
        :type category: CategoryItem
        """
        nb_changed = 0

        for check in category.get_all_sanity():
            check_object = self.get_check_object(check)

            if not check_object.is_checked() and check_object.is_enabled():
                nb_changed = nb_changed + 1

        return nb_changed

    def check_all_action(self):
        """
        Action for button Check all : all elements are checked
        """
        for check in self.sanity_check_model.ordered_checks:
            for check_object in self.checks_objects:
                if check == check_object.check:
                    check_object.set_check()

        for category_item in self.categories_objects:
            category_item.set_check()

    def uncheck_all_action(self):
        """
        Action for button Uncheck all : all elements are unchecked
        """
        for check_item in self.checks_objects:
            check_item.set_uncheck()

        for category_item in self.categories_objects:
            category_item.set_uncheck()

    def expand_all_action(self):
        """
        Action for button Expand all : expand all category widget
        """
        for category_item in self.categories_objects:
            category_item.set_expanded(True)

    def collapse_all_action(self):
        """
        Action for button Collapse all : collapse all category widget
        """
        for category_item in self.categories_objects:
            category_item.set_expanded(False)

    def reset_all_action(self):
        """
        Reset the results of the checked lines
        """
        for check_object in self.checks_objects:
            check_object.reset()
            self.sanity_check_model.set_list.remove_a_set(check_object.check.set_name)

    def get_number_of_checked(self):
        """
        Return the number of check
        """
        result = 0
        for check_item in self.checks_objects:
            if check_item.is_checked():
                result = result + 1

        return result

    def selected_item(self, name):
        """
        Select a check, it's used for link in rapport
        :param name: name of the check
        :type name: str
        """
        for check_object in self.checks_objects:
            if check_object.get_name() == name:
                self.setCurrentItem(check_object.tree_widget)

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
