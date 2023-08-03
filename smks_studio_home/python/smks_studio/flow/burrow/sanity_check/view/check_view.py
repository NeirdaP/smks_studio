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

        self.objects_by_checks = {}

        self._init_widgets()
        self._build_ui()

    def _init_widgets(self):
        pass

    def _populate_model(self):
        for category in self.sanity_check_model.categories:
            category_widget = QtWidgets.QTreeWidgetItem(self, [category.name])
            category_widget.setExpanded(True)
            category_widget.setFlags(category_widget.flags() | QtCore.Qt.ItemIsTristate)

            for check in category.all_sanity:
                check_widget = QtWidgets.QTreeWidgetItem(category_widget, [check.name])
                self.objects_by_checks[check.name] = [check, check_widget]

        self._set_states()

    def _set_states(self):
        checked = QtCore.Qt.CheckState.Checked
        unchecked = QtCore.Qt.CheckState.Unchecked

        for check_objects in self.objects_by_checks.values():
            parents_states_list = []

            for parent in check_objects[0].parents:
                if parent in self.objects_by_checks.keys():
                    parents_states_list.append(self.objects_by_checks[parent][0].initial_state)

            initial_state = check_objects[0].initial_state
            parents_state = all(parents_states_list)

            check_objects[1].setCheckState(0, checked if initial_state and parents_state else unchecked)
            check_objects[1].setDisabled(False if parents_state else True)

    def _build_ui(self):
        self.setHeaderHidden(True)
        self.setFocusPolicy(QtCore.Qt.NoFocus)

        self._populate_model()
