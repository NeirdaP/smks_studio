import maya.cmds as cmds

from qtpy import QtWidgets, QtCore, QtGui
from qtpy.QtWidgets import QProgressDialog
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin

from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State
from smks_studio.flow.burrow.sanity_check.view.style import icons
from smks_studio.flow.burrow.sanity_check.view import (check_view,
                                                       infos_view,
                                                       mutual_widgets)

"""
The main sanity check's window that gather all the different parts together.
"""


class LongOperation(QtCore.QThread):
    """
    Use to long operation
    """
    info = QtCore.Signal(int)  # update on progress

    def __init__(self, parent=None):
        super().__init__(parent)


class MainWindow(MayaQWidgetDockableMixin, QtWidgets.QMainWindow):
    TOOL_NAME = "Sanity Check"

    def __init__(self, sanity_check_model, parent=None):
        self.delete_workspace_control(self.TOOL_NAME + "WorkspaceControl")

        super().__init__(parent=parent)

        self.sanity_check_model = sanity_check_model

        self.long_operation = None
        self.progress_dialog = None

        self.setObjectName(self.TOOL_NAME)
        self.setWindowTitle(self.TOOL_NAME)
        self.setMinimumSize(500, 500)

        self._init_widgets()
        self._build_ui()
        self._init_signals()

    @classmethod
    def delete_workspace_control(cls, control):
        if cmds.workspaceControl(control, q=True, exists=True):
            cmds.workspaceControl(control, e=True, close=True)
            cmds.deleteUI(control, control=True)

    def _init_widgets(self):
        self.main_widget = QtWidgets.QWidget()
        self.main_layout = QtWidgets.QVBoxLayout(self.main_widget)

        self.body_parts = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.infos_view = infos_view.InfosView(self.sanity_check_model)
        self.check_view = check_view.CheckView(self, self.sanity_check_model, self.infos_view)

    def _build_ui(self):
        self.setCentralWidget(self.main_widget)

        self.body_parts.addWidget(self.check_view)
        self.body_parts.addWidget(self.infos_view)
        self.body_parts.setSizes([self.body_parts.size().width() * 1.0,
                                  self.body_parts.size().width() * 1.0])

        self.main_layout.addWidget(self.body_parts)

    def _init_signals(self):
        self.check_view.run_all_button.clicked.connect(self.check)

    @QtCore.Slot(bool)
    def check(self):
        """
        Launch of sanity checks
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils

        with utils.excluded_from_context():
            number_of_sanity_check = self.check_view.tree.get_number_of_checked()

            if number_of_sanity_check > 0:
                if self.long_operation is None or not self.long_operation.isRunning():

                    # Initialize progress dialog
                    self.progress_dialog = QProgressDialog("Checks in progress...", "", 0,
                                                           number_of_sanity_check, self)
                    self.progress_dialog.setWindowModality(QtCore.Qt.WindowModal)
                    self.progress_dialog.show()
                    self.progress_dialog.setValue(0)

                    # Initialize thread
                    self.long_operation = LongOperation()
                    self.long_operation.info.connect(self.progression)

                    self.run_all_action()

    @QtCore.Slot(int)
    def progression(self, i):
        """
        Refresh progression
        """
        self.progress_dialog.setValue(i)
        # force refresh
        QtCore.QCoreApplication.processEvents()

    @QtCore.Slot(str)
    def refresh_name(self, name):
        """
        Refresh check name
        """
        self.progress_dialog.setLabelText(str(name) + " processing ...")
        # force refresh
        QtCore.QCoreApplication.processEvents()

    def run_all_action(self):
        index = 0
        # Run no parent check
        for check in self.sanity_check_model.list_have_no_parent():
            for check_object, check_item in self.check_view.tree.checks_objects.items():
                if check == check_object and \
                        check_item.checkState(0) == self.check_view.tree.checked:
                    index = index + 1
                    self.check_action(check_object, check_item, index)

        # Run all child check in the order
        list_parents_total = list(self.sanity_check_model.family_tree.keys())
        list_parents_already_check = []
        nb_parent_total = len(list_parents_total)
        for i in range(nb_parent_total):
            for r in range(nb_parent_total):
                item = list_parents_total[r]
                # check if the current item has a parent
                list_parent_not_check = list(set(list_parents_total) -
                                             set(list_parents_already_check))
                if item not in self.sanity_check_model.list_children(list_parent_not_check) and \
                        item not in list_parents_already_check:
                    for child in self.sanity_check_model.family_tree[item]:
                        for check_object, check_item in self.check_view.tree.checks_objects.items():
                            if child == check_object and \
                                    check_item.checkState(0) == self.check_view.tree.checked:
                                index = index + 1
                                self.check_action(check_object, check_item, index)
                    list_parents_already_check.append(item)

    def check_action(self, check_object, check_item, index):
        self.refresh_name(check_object.name)

        check_object.run_function(self.sanity_check_model.set_list)

        item_icon = check_view.TreeItemWidget(is_hovered=False)

        if check_object.result.state == State.VALID:
            item_icon.set_icon(icons.IconGUI.CHECK_VALID)
            self.check_view.tree.setItemWidget(check_item, 1, item_icon)

        elif check_object.result.state == State.WARNING:
            item_icon.set_icon(icons.IconGUI.CHECK_WARNING)
            self.check_view.tree.setItemWidget(check_item, 1, item_icon)

        elif check_object.result.state == State.BLOCKING:
            item_icon.set_icon(icons.IconGUI.CHECK_BLOCKING)
            self.check_view.tree.setItemWidget(check_item, 1, item_icon)

        else:
            check_item.setForeground(0, QtGui.QBrush(QtGui.QColor(check_view.UIColors.light_gray)))

        self.check_view.tree.update_view()
        self.progression(index)

    def display_solo_run(self, event):
        if self.check_view.tree.hovered_item:
            self.check_view.tree.hovered_item.setText(1, "")

        self.check_view.tree.hovered_item = self.check_view.tree.get_hovered_item(event.pos())
        self.check_view.tree.hovered_item.setText(1, "caca")
