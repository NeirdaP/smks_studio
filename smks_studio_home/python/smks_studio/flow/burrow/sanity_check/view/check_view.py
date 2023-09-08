from qtpy import QtWidgets, QtCore, QtGui

from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State
from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckResult
from smks_studio.flow.burrow.sanity_check.view import mutual_widgets
from smks_studio.flow.burrow.sanity_check.view import utils

"""
Display the check tree to run and all the check's interactions (selection, run, reset, etc).
"""


class UIColors:
    dark_gray = "#303233"
    mid_gray = "#474A4C"
    light_gray = "#5F6366"
    light_red = "#DF5441"
    dark_red = "#AA3F31"
    green = "#51AA31"
    orange = "#AA7631"


class CheckView(QtWidgets.QWidget):

    def __init__(self, sanity_check_model, infos_view, parent=None):
        super().__init__(parent=parent)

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
        self.reset_all_button.clicked.connect(self.tree.reset_all_action)

    def _init_widgets(self):
        self.tree = TreeModel(self.sanity_check_model, self.infos_view)

        self.check_all_button = mutual_widgets.ButtonModel("Check All")
        self.uncheck_all_button = mutual_widgets.ButtonModel("Uncheck All")
        self.expand_all_button = mutual_widgets.ButtonModel("Expand All")
        self.collapse_all_button = mutual_widgets.ButtonModel("Collapse All")
        self.reset_all_button = mutual_widgets.ButtonModel("Reset All")
        self.run_all_button = mutual_widgets.ButtonModel("Run Check(s)")

        self.separator_header = mutual_widgets.LineModel()

        self.header_widget = QtWidgets.QWidget()
        self.footer_widget = QtWidgets.QWidget()

        self.header_layout = QtWidgets.QHBoxLayout()
        self.footer_layout = QtWidgets.QHBoxLayout()
        self.main_layout = QtWidgets.QVBoxLayout(self)

    def _build_ui(self):
        self.header_layout.addWidget(self.check_all_button)
        self.header_layout.addWidget(self.uncheck_all_button)
        self.header_layout.addWidget(self.separator_header)
        self.header_layout.addWidget(self.expand_all_button)
        self.header_layout.addWidget(self.collapse_all_button)

        self.header_widget.setLayout(self.header_layout)

        self.footer_layout.addWidget(self.reset_all_button)
        self.footer_layout.addWidget(self.run_all_button)

        self.footer_widget.setLayout(self.footer_layout)

        self.main_layout.addWidget(self.header_widget)
        self.main_layout.addWidget(self.tree)
        self.main_layout.addWidget(self.footer_widget)


class TreeModel(QtWidgets.QTreeWidget):

    def __init__(self, sanity_check_model, infos_view, parent=None):
        super().__init__(parent=parent)

        self.sanity_check_model = sanity_check_model
        self.infos_view = infos_view

        self.categories_objects = {}
        self.checks_objects = {}
        self.children_states = {}
        self.categories_states = {}

        self.unchecked = QtCore.Qt.CheckState.Unchecked
        self.partial = QtCore.Qt.CheckState.PartiallyChecked
        self.checked = QtCore.Qt.CheckState.Checked

        self.long_operation = None
        self.progress_dialog = None

        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        self.currentItemChanged.connect(self._update_view)

        for check_items in self.checks_objects.values():
            check_items[1].state_changed.connect(self._update_checks_states)

        for category_items in self.categories_objects.values():
            category_items[1].state_changed.connect(self._update_categories_states)

    def _build_ui(self):
        self.setHeaderHidden(True)
        self.setFocusPolicy(QtCore.Qt.NoFocus)

        self._populate_model()

    def _populate_model(self):
        for category in self.sanity_check_model.categories:
            category_item = QtWidgets.QTreeWidgetItem(self)
            category_item.setExpanded(True)
            category_item_content = TreeCategoryItemWidget(category.name)

            self.setItemWidget(category_item, 0, category_item_content)

            self.categories_objects[category] = [category_item, category_item_content]

            for check in category.all_sanity:
                check_item = QtWidgets.QTreeWidgetItem(category_item)
                check_item_content = TreeCheckItemWidget(check.name, True)

                self.setItemWidget(check_item, 0, check_item_content)

                self.checks_objects[check] = [check_item, check_item_content]

        self._init_checks_states()

    def _init_checks_states(self):
        for category_object, category_item in self.categories_objects.items():
            if not self.children_states.get(category_object.name, None):
                self.children_states[category_object.name] = []

            for check_object, check_items in self.checks_objects.items():
                if check_object in category_object.all_sanity:
                    initial_state = check_object.initial_state
                    parent_initial_state = True
                    parent_object = self.sanity_check_model.get_parent_object(check_object.name)

                    if parent_object is not None:
                        parent_initial_state = parent_object.initial_state

                    check_state = initial_state and parent_initial_state

                    check_items[1].set_checked(check_state)
                    check_items[1].setDisabled(not parent_initial_state)

                    self.children_states[category_object.name].append(check_items[1].is_checked())

            if all(self.children_states[category_object.name]):
                category_state = self.checked
            elif any(self.children_states[category_object.name]):
                category_state = self.partial
            else:
                category_state = self.unchecked

            category_item[1].set_check_state(category_state)

    def _update_checks_states(self):
        with utils.block_method_signals(self):
            list_parents = list(self.sanity_check_model.family_tree.keys())

            while len(list_parents) > 0:
                key = list_parents[0]

                if key in self.sanity_check_model.family_tree.keys():
                    for child in self.sanity_check_model.family_tree[key]:
                        list_parents.append(child)

                        if not self.checks_objects[key][1].is_checked():
                            self.checks_objects[child][1].set_checked(False)
                            self.checks_objects[child][1].setDisabled(True)
                        else:
                            self.checks_objects[child][1].setDisabled(False)

                list_parents.remove(key)

            self.children_states.clear()

            for category_object, category_item in self.categories_objects.items():
                if not self.children_states.get(category_object.name, None):
                    self.children_states[category_object.name] = []

                for check_object, check_items in self.checks_objects.items():
                    if check_object in category_object.all_sanity:
                        self.children_states[category_object.name].append(check_items[1].is_checked())

                if all(self.children_states[category_object.name]):
                    category_state = self.checked
                elif any(self.children_states[category_object.name]):
                    category_state = self.partial
                else:
                    category_state = self.unchecked

                category_item[1].set_check_state(category_state)

    def _update_categories_states(self):
        with utils.block_method_signals(self):
            for category_object, category_item in self.categories_objects.items():
                self.categories_states[category_object.name] = category_item[1].get_check_state()

                for check_object, check_items in self.checks_objects.items():
                    if check_object in category_object.all_sanity:
                        check_items[1].set_checked(self.categories_states[category_object.name])

    def _update_view(self):
        for check_object, check_items in self.checks_objects.items():
            if self.currentItem() == check_items[0]:
                self.infos_view.update_description(check_object.name,
                                                   check_object.description,
                                                   check_object.result)

        for category_object, category_items in self.categories_objects.items():
            if self.currentItem() == category_items[0]:
                self.infos_view.update_description(category_object.name,
                                                   category_object.description,
                                                   SanityCheckResult(State.INIT, "", []))

    def check_all_action(self):
        for check_items in self.checks_objects.values():
            check_items[1].set_checked(True)

    def uncheck_all_action(self):
        for check_items in self.checks_objects.values():
            check_items[1].set_checked(False)

    def expand_all_action(self):
        for category_items in self.categories_objects.values():
            category_items[0].setExpanded(True)

    def collapse_all_action(self):
        for category_items in self.categories_objects.values():
            category_items[0].setExpanded(False)

    # FIXME: Update to match the new architecture
    def reset_all_action(self):
        for check_object, check_item_widgets in self.checks_objects.items():
            if check_item_widgets[1].is_checked():
                check_object.reset_result()
        #         check_item_widgets[1].setBackground(0, QtGui.QBrush(QtGui.QColor("black")))
        #         check_item_widgets[1].setForeground(0, QtGui.QBrush(QtGui.QColor(UIColors.light_gray)))

    def get_number_of_checked(self):
        result = 0
        for check_items in self.checks_objects.values():
            if check_items[1].is_checked():
                result = result + 1
        return result


class TreeCategoryItemWidget(QtWidgets.QWidget):

    state_changed = QtCore.Signal()

    def __init__(self, title, parent=None):
        """Define the TreeModel item to be dispatched as category item.

        :param title: Define the actual name of the item
        :type title: str
        """

        super().__init__(parent=parent)

        self.title = title

        self._init_widgets()
        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        self.checkbox_item.stateChanged.connect(self._on_state_changed)

    def _init_widgets(self):
        self.checkbox_item = QtWidgets.QCheckBox()
        self.label_item = QtWidgets.QLabel(self.title)

        self.main_layout = QtWidgets.QHBoxLayout(self)

    def _build_ui(self):
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setAlignment(QtCore.Qt.AlignLeft)
        self.main_layout.addWidget(self.checkbox_item)
        self.main_layout.addWidget(self.label_item)

    def get_check_state(self):
        return self.checkbox_item.checkState()

    def set_check_state(self, check_state):
        self.checkbox_item.setCheckState(check_state)

    def _on_state_changed(self):
        self.state_changed.emit()


class TreeCheckItemWidget(QtWidgets.QWidget):

    state_changed = QtCore.Signal()

    def __init__(self, title, has_line=False, parent=None):
        """Define the TreeModel item to be dispatched as check item.

        :param title: Define the actual name of the item
        :type title: str
        :param has_line: Define if the line is being drawn or not, default to False
        :type has_line: bool
        """

        super().__init__(parent=parent)

        self.title = title
        self.has_line = has_line

        self.line_item = None

        self._init_widgets()
        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        self.checkbox_item.stateChanged.connect(self._on_state_changed)

    def _init_widgets(self):
        self.checkbox_item = QtWidgets.QCheckBox()
        self.label_item = QtWidgets.QLabel(self.title)

        if self.has_line:
            self.line_item = mutual_widgets.LineModel(1, 1)

        self.main_layout = QtWidgets.QHBoxLayout(self)

    def _build_ui(self):
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.addWidget(self.checkbox_item)
        self.main_layout.addWidget(self.label_item)

        if self.line_item is not None:
            self.line_item.setSizePolicy(QtWidgets.QSizePolicy.Expanding,
                                         QtWidgets.QSizePolicy.Preferred)

            self.main_layout.addWidget(self.line_item)

    def is_checked(self):
        return self.checkbox_item.isChecked()

    def set_checked(self, check_state):
        self.checkbox_item.setChecked(check_state)

    def _on_state_changed(self):
        self.state_changed.emit()

