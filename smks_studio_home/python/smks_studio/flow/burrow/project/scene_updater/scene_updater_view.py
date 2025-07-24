from functools import partial

from kabaret.app import resources
from qtpy import QtWidgets, QtCore

from smks_studio.flow.burrow.project.scene_updater.scene_updater_model import ItemData
from smks_studio.flow.common.file import versioning


class SelectorDialog(QtWidgets.QDialog):
    def __init__(
            self,
            title,
            description,
            choices,
            parent=None
    ):
        super().__init__(parent)
        self.setWindowTitle(title)

        layout = QtWidgets.QVBoxLayout(self)
        self.label = QtWidgets.QLabel(description)
        self.combo = QtWidgets.QComboBox()
        self.combo.addItems(choices)

        layout.addWidget(self.label)
        layout.addWidget(self.combo)

        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        layout.addWidget(buttons)

        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

    def get_selected(self):
        return self.combo.currentText()


class SceneUpdaterView(QtWidgets.QTreeView):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.open_menu)
        self.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.header().setFixedHeight(35)

    def open_menu(self, position):
        """
        Called when a right-clicking an item
        All selected items will be affected by the action

        Display actions depending on the item data:
            - update to latest (disabled if any selected version has no available version)
            - change to hero (when triggered, displays a warning message for any item that
              does not have a hero version available)
            - set version (disabled if all selected items available versions are not matching perfectly)
            - change type (disabled if any selected item has no other available type)
            - select in outliner (disabled if all selected items are disabled)
            - enable (hidden if selection has no disabled item)
            - disable (hidden if selection has no enabled item)

        Args:
            position (QtCore.QPoint): position of the mouse when right-clicking
        """
        index = self.indexAt(position)
        if not index.isValid():
            return

        # Get the items of the first column of all selected rows

        model = self.controller.get_model()
        selected_indexes = self.selectedIndexes()
        data_indexes = [index for index in selected_indexes if index.column() == 0]
        items = [
            model.itemFromIndex(self.controller.get_filter_proxy_model().mapToSource(index)) for index in data_indexes
        ]
        items_data = [item.data(QtCore.Qt.UserRole + 1) for item in items]  # type:list[ItemData]
        inputs_items_data = []

        for item_data in items_data:
            if item_data.children:
                for child_item in item_data.children:
                    if child_item not in inputs_items_data:
                        inputs_items_data.append(child_item)
            else:
                if item_data not in inputs_items_data:
                    inputs_items_data.append(item_data)

        menu = QtWidgets.QMenu()
        update_to_latest_label = "Update to latest"
        update_to_latest_action = QtWidgets.QAction(update_to_latest_label, self)
        update_to_latest_action.setIcon(resources.get_icon(("icons.flow", "up_arrow")))
        menu.addAction(update_to_latest_action)

        change_to_hero_label = "Change to hero"
        change_to_hero_action = QtWidgets.QAction(change_to_hero_label, self)
        change_to_hero_action.setIcon(resources.get_icon(("icons.flow", "hero")))
        menu.addAction(change_to_hero_action)

        set_version_label = "Set version"
        set_version_action = QtWidgets.QAction(set_version_label, self)
        set_version_action.setIcon(resources.get_icon(("icons.flow", "versions")))
        menu.addAction(set_version_action)

        change_type_label = "Change type"
        change_type_action = QtWidgets.QAction(change_type_label, self)
        change_type_action.setIcon(resources.get_icon(("icons.flow", "disguise")))
        menu.addAction(change_type_action)

        if all([item.available_versions for item in inputs_items_data]):
            update_to_latest_action.triggered.connect(partial(self.controller.update_to_latest, inputs_items_data))
        else:
            print([item.available_versions for item in inputs_items_data])
            update_to_latest_action.setDisabled(True)
            update_to_latest_action.setText(f"{update_to_latest_label} (No version available for selection)")

        if all([versioning.HERO in item.available_versions for item in inputs_items_data]):
            change_to_hero_action.triggered.connect(partial(self.controller.change_to_hero, inputs_items_data))
        else:
            change_to_hero_action.setDisabled(True)
            change_to_hero_action.setText(f"{change_to_hero_label} (Hero not available for selection)")
        if all([item.available_versions == inputs_items_data[0].available_versions for item in inputs_items_data]):
            set_version_action.triggered.connect(partial(self.controller.set_version_dialog, inputs_items_data))
        else:
            set_version_action.setDisabled(True)
            set_version_action.setText(f"{set_version_label} (Available versions mismatch for selection)")

        if all(
            [
                len(inputs_items_data[0].available_types) > 1
                and item.available_types == inputs_items_data[0].available_types for item in inputs_items_data
            ]
        ):
            change_type_action.triggered.connect(partial(self.controller.change_type, inputs_items_data))

        else:
            change_type_action.setDisabled(True)
            change_type_action.setText(f"{change_type_label} (Available types mismatch for selection)")
        enabled_items = [item for item in inputs_items_data if item.enabled]
        disabled_items = [item for item in inputs_items_data if not item.enabled]

        if enabled_items:
            select_in_outliner_action = QtWidgets.QAction("Select in outliner", self)
            select_in_outliner_action.setIcon(resources.get_icon(("icons.flow", "cursor")))
            select_in_outliner_action.triggered.connect(partial(self.controller.select_in_outliner, enabled_items))
            menu.addAction(select_in_outliner_action)

            disable_action = QtWidgets.QAction("Disable")
            disable_action.setIcon(resources.get_icon(("icons.flow", "hidden")))
            disable_action.triggered.connect(partial(self.controller.toggle_enabled, enabled_items))
            menu.addAction(disable_action)

        if disabled_items:
            enable_action = QtWidgets.QAction("Enable")
            enable_action.setIcon(resources.get_icon(("icons.flow", "visible")))
            enable_action.triggered.connect(partial(self.controller.toggle_enabled, disabled_items))
            menu.addAction(enable_action)

        menu.exec_(self.viewport().mapToGlobal(position))

    def model(self):
        """
        Returns:
            (SceneUpdaterModel): Scene updater model
        """
        return super().model()


class TopLineWidget(QtWidgets.QWidget):

    def __init__(self, scene_updater, parent=None):
        """

        Args:
            scene_updater (SceneUpdater): scene updater
            parent (QtWidgets.QWidget): parent widget
        """
        super().__init__(parent)

        self.setLayout(QtWidgets.QHBoxLayout())
        self.label = QtWidgets.QLabel("Search")
        self.filter_line_edit = QtWidgets.QLineEdit()
        self.filter_line_edit.setPlaceholderText("Filter by name...")
        self.filter_line_edit.textChanged.connect(scene_updater.set_filtering)

        self.filter_outdated_check_box = QtWidgets.QCheckBox()
        self.filter_outdated_check_box.setText("Filter outdated")
        self.filter_outdated_check_box.toggled.connect(
                scene_updater.set_filter_outdated,
        )

        self.update_all_to_hero_button = QtWidgets.QPushButton()
        self.update_all_to_hero_button.setToolTip("Update all to hero")
        self.update_all_to_hero_button.setIcon(resources.get_icon(("icons.flow", "hero")))
        self.update_all_to_hero_button.clicked.connect(scene_updater.update_all_to_hero)

        self.update_all_to_prod_ready_button = QtWidgets.QPushButton()
        self.update_all_to_prod_ready_button.setToolTip("Update all to prod ready")
        self.update_all_to_prod_ready_button.setIcon(resources.get_icon(("icons.flow", "validate")))
        self.update_all_to_prod_ready_button.clicked.connect(scene_updater.update_all_to_prod_ready)

        self.update_all_to_latest_button = QtWidgets.QPushButton()
        self.update_all_to_latest_button.setToolTip("Update all to latest")
        self.update_all_to_latest_button.setIcon(resources.get_icon(("icons.flow", "up_arrow")))
        self.update_all_to_latest_button.clicked.connect(scene_updater.update_all_to_latest)

        self.refresh_button = QtWidgets.QPushButton()
        self.refresh_button.setToolTip("Refresh")
        self.refresh_button.clicked.connect(partial(scene_updater.update, True))
        self.refresh_button.setIcon(resources.get_icon(("icons.flow", "update")))

        self.layout().addWidget(self.label)
        self.layout().addWidget(self.filter_line_edit)
        self.layout().addWidget(self.filter_outdated_check_box)
        self.layout().addWidget(self.update_all_to_hero_button)
        self.layout().addWidget(self.update_all_to_prod_ready_button)
        self.layout().addWidget(self.update_all_to_latest_button)
        self.layout().addWidget(self.refresh_button)
