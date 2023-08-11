from qtpy import QtWidgets, QtCore
from smks_studio.flow.burrow.sanity_check.view import mutual_widgets


"""
Display the check tree to run and all the check's interactions (selection, run, reset, etc).
"""


class CheckView(QtWidgets.QWidget):

    def __init__(self, sanity_check_model, parent=None):
        super().__init__(parent=parent)

        self.sanity_check_model = sanity_check_model

        self._init_widgets()
        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        self.check_all_button.clicked.connect(self.tree.check_all_action)
        self.uncheck_all_button.clicked.connect(self.tree.uncheck_all_action)
        self.expand_all_button.clicked.connect(self.tree.expand_all_action)
        self.collapse_all_button.clicked.connect(self.tree.collapse_all_action)

    def _init_widgets(self):
        self.tree = TreeModel(self.sanity_check_model)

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

    def __init__(self, sanity_check_model, parent=None):
        super().__init__(parent=parent)

        self.sanity_check_model = sanity_check_model

        self.categories_objects = {}
        self.checks_objects = {}

        self.checked = QtCore.Qt.CheckState.Checked
        self.unchecked = QtCore.Qt.CheckState.Unchecked

        self.init = False

        self._build_ui()
        self._init_signals()

    def _init_signals(self):
        self.itemChanged.connect(self._set_checks_states)

    def _build_ui(self):
        self.setHeaderHidden(True)
        self.setFocusPolicy(QtCore.Qt.NoFocus)

        self._populate_model()

    def _populate_model(self):
        for category in self.sanity_check_model.categories:
            category_widget = QtWidgets.QTreeWidgetItem(self, [category.name])
            category_widget.setExpanded(True)
            category_widget.setFlags(category_widget.flags() | QtCore.Qt.ItemIsTristate)

            self.categories_objects[category] = category_widget

            for check in category.all_sanity:
                check_widget = QtWidgets.QTreeWidgetItem(category_widget, [check.name])

                self.checks_objects[check] = check_widget

        self._set_checks_states()

    def _set_checks_states(self):
        self.blockSignals(True)

        # checked = QtCore.Qt.CheckState.Checked
        # unchecked = QtCore.Qt.CheckState.Unchecked

        for check_object, check_widget in self.checks_objects.items():
            parent_state = True
            state_condition = True

            if not self.init:
                current_state = check_object.initial_state

                if check_object.parent:
                    for parent in self.sanity_check_model.family_tree.keys():
                        if parent.name in check_object.parent:
                            parent_state = self.checks_objects[parent].checkState(0) == self.checked
                            state_condition = current_state and parent_state
                else:
                    state_condition = current_state
            else:
                current_state = check_widget.checkState(0) == self.checked

                if check_object.parent:
                    for parent in self.sanity_check_model.family_tree.keys():
                        if parent.name in check_object.parent:
                            parent_state = self.checks_objects[parent].checkState(0) == self.checked
                            state_condition = current_state and parent_state
                else:
                    state_condition = current_state

            check_state = self.checked if state_condition else self.unchecked

            check_widget.setCheckState(0, check_state)
            check_widget.setDisabled(not parent_state)

        self.init = True

        self.blockSignals(False)

    def check_all_action(self):
        for check_widget in self.checks_objects.values():
            check_widget.setCheckState(0, self.checked)

    def uncheck_all_action(self):
        for check_widget in self.checks_objects.values():
            check_widget.setCheckState(0, self.unchecked)

    def expand_all_action(self):
        for category_widget in self.categories_objects.values():
            category_widget.setExpanded(True)

    def collapse_all_action(self):
        for category_widget in self.categories_objects.values():
            category_widget.setExpanded(False)
