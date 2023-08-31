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
        self.run_all_button.clicked.connect(self.tree.run_all_action)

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

        self.checked = QtCore.Qt.CheckState.Checked
        self.unchecked = QtCore.Qt.CheckState.Unchecked

        self.toto = QtWidgets.QPushButton("Toto")

        self.init = False

        self._build_ui()
        self._init_checks_states()
        self._init_signals()

    def _init_signals(self):
        self.itemChanged.connect(self._set_checks_states)
        self.currentItemChanged.connect(self._update_view)

    def _build_ui(self):
        # self.setHeaderHidden(True)
        self.setFocusPolicy(QtCore.Qt.NoFocus)
        self.setColumnCount(2)

        self._populate_model()

    def _populate_model(self):
        for category in self.sanity_check_model.categories:
            category_widget = QtWidgets.QTreeWidgetItem([category.name])
            self.addTopLevelItem(category_widget)

            category_widget.setExpanded(True)
            category_widget.setFlags(category_widget.flags() | QtCore.Qt.ItemIsTristate)

            self.categories_objects[category] = category_widget

            for check in category.all_sanity:
                check_widget = QtWidgets.QTreeWidgetItem(category_widget, [check.name])

                # self.setItemWidget(check_widget, 1, mutual_widgets.LineModel(1))
                self.setItemWidget(check_widget, 1, self.toto)

                self.checks_objects[check] = check_widget

        self._set_checks_states()

    def _update_display(self):
        for check_object, check_widget in self.checks_objects.items():
            if self.currentItem() == check_widget:
                self.infos_view.update_description(check_object.name, check_object.description,
                                                   check_object.result)
        for category_object, category_widget in self.categories_objects.items():
            if self.currentItem() == category_widget:
                self.infos_view.update_description(category_object.name, category_object.description,
                                                   "")

    def _set_checks_states(self):
        self.blockSignals(True)
        list_parents = list(self.sanity_check_model.family_tree.keys())
        while len(list_parents) > 0:
            key = list_parents[0]
            if key in self.sanity_check_model.family_tree.keys():
                for child in self.sanity_check_model.family_tree[key]:
                    list_parents.append(child)
                    if self.checks_objects[key].checkState(0) == self.unchecked:
                        self.checks_objects[child].setCheckState(0, self.unchecked)
                        self.checks_objects[child].setDisabled(True)
                    else:
                        self.checks_objects[child].setDisabled(False)
            list_parents.remove(key)
        self.blockSignals(False)

    def _init_checks_states(self):

        for check_object, check_widget in self.checks_objects.items():
            print(check_object.name)

            initial_state = check_object.initial_state
            current_state = check_widget.checkState(0) == self.checked

            if check_object.parent:
                parent_object = self.sanity_check_model.get_parent_object(check_object.name)
                print(f"\tParent > {parent_object.name}")
                parent_initial_state = parent_object.initial_state
                parent_current_state = self.checks_objects[parent_object].checkState(0)
            else:
                print("\tParent > None")
                parent_initial_state = parent_current_state = True

            if not self.init:
                check_state = initial_state and parent_initial_state
                disable_state = parent_initial_state
            else:
                check_state = current_state and parent_current_state
                disable_state = parent_current_state

            check_widget.setCheckState(0, self.checked if check_state else self.unchecked)
            check_widget.setDisabled(not disable_state)

        self.init = True
        self.blockSignals(False)

    def _update_view(self):
        for check_object, check_widget in self.checks_objects.items():
            if self.currentItem() == check_widget:
                self.infos_view.update_description(check_object.name,
                                                   check_object.description,
                                                   check_object.result)

        for category_object, category_widget in self.categories_objects.items():
            if self.currentItem() == category_widget:
                self.infos_view.update_description(category_object.name,
                                                   category_object.description,
                                                   "")

    @utils.block_method_signals
    def check_all_action(self):
        for check_widget in self.checks_objects.values():
            check_widget.setCheckState(0, self.checked)

    @utils.block_method_signals
    def uncheck_all_action(self):
        for check_widget in self.checks_objects.values():
            check_widget.setCheckState(0, self.unchecked)

    def expand_all_action(self):
        for category_widget in self.categories_objects.values():
            category_widget.setExpanded(True)

    def collapse_all_action(self):
        for category_widget in self.categories_objects.values():
            category_widget.setExpanded(False)

    def reset_all_action(self):
        for check_object, check_widget in self.checks_objects.items():
            if check_widget.checkState(0) == self.checked:
                check_object.reset_result()
                check_widget.setBackground(0, QtGui.QBrush(QtGui.QColor("black")))
                check_widget.setForeground(0, QtGui.QBrush(QtGui.QColor(UIColors.light_gray)))

    def run_all_action(self):
        for check_object, check_widget in self.checks_objects.items():
            if check_widget.checkState(0) == self.checked:
                check_object.run_function(self.sanity_check_model.set_list)
                if check_object.result.state == State.VALID:
                    check_widget.setBackground(0, QtGui.QBrush(QtGui.QColor(UIColors.green)))
                    check_widget.setForeground(0, QtGui.QBrush(QtGui.QColor("black")))
                elif check_object.result.state == State.WARNING:
                    check_widget.setBackground(0, QtGui.QBrush(QtGui.QColor(UIColors.orange)))
                    check_widget.setForeground(0, QtGui.QBrush(QtGui.QColor("black")))
                elif check_object.result.state == State.BLOCKING:
                    check_widget.setBackground(0, QtGui.QBrush(QtGui.QColor(UIColors.dark_red)))
                    check_widget.setForeground(0, QtGui.QBrush(QtGui.QColor("black")))
                else:
                    check_widget.setForeground(0, QtGui.QBrush(QtGui.QColor(UIColors.light_gray)))
