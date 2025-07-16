import kabaret.flow
from qtpy import QtWidgets, QtCore, QtGui
from collections import defaultdict
from functools import partial

from kabaret.app import resources
from smks_studio.flow.common.file import versioning
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.utils import color

NAME_LABEL = "Name"
COUNT_LABEL = "Count"
VERSION_LABEL = "Version"
TYPE_LABEL = "Type"
AVAILABLE_VERSIONS_LABEL = "Available Versions"
PRODUCT_LABEL = "Product"
INVALID_LABEL = "???"
COLUMNS = [NAME_LABEL, COUNT_LABEL, VERSION_LABEL, TYPE_LABEL]


class ItemData:
    def __init__(
            self,
            name,
            version,
            product_name,
            product_type,
            available_versions_by_types,
            available_types,
            enabled,
            children,
            parent=None,

    ):
        """
        Args:
            name (str): name of item
            version (str): version of item
            product_type (str): product type
            available_versions_by_types (dict): dict with product name as key, list of available versions as result
            available_types (list[str]): available product types to switch
            enabled (bool): is the item enabled
            children (list[ItemData]): children items data
            parent (ItemData): parent item data
        """

        self.name = name
        self.version = version
        self.product_type = product_type
        self.product_name = product_name
        self.available_versions_by_types = available_versions_by_types
        self.available_types = available_types
        self.enabled = enabled
        self.children = children
        self.parent = parent

    def __repr__(self):
        return f"<ItemData name={self.name} version={self.version} product_type={self.product_type}>"

    def set_children(self, children):
        """
        Args:
            children (list[ItemData]): children items data
        """
        self.children = children

    def set_parent(self, parent):
        """
        Args:
            parent (ItemData): parent item data
        """
        self.parent = parent

    @property
    def count(self):
        """
        Returns:
            (str): Number of children
        """
        if self.children:
            return str(len(self.children))
        else:
            return ""

    @property
    def available_versions(self):
        """
        Returns:
            (list[str]): list of available versions for current product
        """
        return self.available_versions_by_types.get(self.product_type)

    def is_up_to_date(self):
        items = self.children
        items.append(self)

        return all([item.version in (
            self.available_versions[0],
            versioning.HERO, versioning.PROD_READY
        ) for item in items])


class SceneUpdater(QtWidgets.QWidget):
    def __init__(self, task, parent=None):
        super().__init__(parent, QtCore.Qt.Window)
        self.task = task
        self.data = []

        # Tree view
        self.view = SceneUpdaterView(self)
        self.view.setStyleSheet(
            """
            QHeaderView::up-arrow, QHeaderView::down-arrow {
                width: 8px;
                height: 4px;
            }
            QHeaderView::section {
                font-weight: bold;
                color: white;
            }
            """
        )
        # Model with filtering
        self.model = SceneUpdaterModel()
        self.filter_proxy_model = RecursiveFilterProxyModel()
        self.filter_proxy_model.setSourceModel(self.model)
        self.filter_proxy_model.setFilterCaseSensitivity(QtCore.Qt.CaseInsensitive)
        self.filter_proxy_model.setFilterKeyColumn(0)

        self.view.setModel(self.filter_proxy_model)
        self.update(keep_view_settings=False)

        self.setWindowTitle("Scene Updater")
        self.setLayout(QtWidgets.QVBoxLayout())

        self.view.setAlternatingRowColors(True)

        self.top_line_widget = TopLineWidget(self)

        self.layout().addWidget(self.top_line_widget)
        self.layout().addWidget(self.view)

        # Sorting
        self.view.setSortingEnabled(True)

        # Rows height
        self.view.setUniformRowHeights(True)
        self.view.setStyleSheet("QTreeView::item { height: 20px; }")

        self.load_view_settings()

    def get_model(self):
        return self.model

    def get_filter_proxy_model(self):
        return self.filter_proxy_model

    def set_filtering(self, text):
        self.filter_proxy_model.setFilterRegularExpression(text)

    def get_data_from_task(self, task):
        """
        Args:
            task: Kabaret task

        Returns:
            (list[ItemData]): items data representing products and inputs of the task
        """
        data = list()
        products_to_inputs = defaultdict(list)

        for kabaret_input in task.inputs.mapped_items():
            product = kabaret_input.product.get()

            if kabaret_input not in products_to_inputs[product]:
                products_to_inputs[product].append(kabaret_input)

        for product, inputs in products_to_inputs.items():

            inputs_data = list()

            for kabaret_input in inputs:
                if not product:
                    input_data = ItemData(
                        name=kabaret_input.name(),
                        version=kabaret_input.version.get(),
                        product_name=INVALID_LABEL,
                        product_type=INVALID_LABEL,
                        available_versions_by_types={},
                        available_types=[],
                        enabled=kabaret_input.enabled.get(),
                        children=[]
                    )
                else:
                    if isinstance(kabaret_input, AssetActorInput):
                        available_products = [
                            kabaret_input.actor.get_actor(actor_name) for actor_name in kabaret_input.actor.choices()
                            if kabaret_input.actor.get_actor(actor_name)
                        ]
                    else:
                        available_products = [product]

                    available_types = [product.type_name() for product in available_products]
                    available_versions = {}
                    for available_product in available_products:
                        available_versions[available_product.type_name()] = available_product.file.get_versions(
                            ask_versioning=False
                        )

                    input_data = ItemData(
                        name=kabaret_input.name(),
                        version=kabaret_input.version.get(),
                        product_name=product.name(),
                        product_type=product.type_name(),
                        available_versions_by_types=available_versions,
                        available_types=available_types,
                        enabled=kabaret_input.enabled.get(),
                        children=[]
                    )
                inputs_data.append(input_data)
            product_data = ItemData(
                name=product.name() if product else INVALID_LABEL,
                version=inputs_data[0].version,
                product_name=product.name() if product else INVALID_LABEL,
                product_type=product.type_name() if product else INVALID_LABEL,
                available_versions_by_types=inputs_data[0].available_versions_by_types,
                available_types=inputs_data[0].available_types,
                enabled=any([input_data.enabled for input_data in inputs_data]),
                children=inputs_data
            )
            for input_data in inputs_data:
                input_data.set_parent(product_data)

            data.append(product_data)

        return data

    def get_items_data(self):
        """
        Returns:
            (list[ItemData]): list of all item data contained in the model
        """
        items_data = []
        model = self.model
        for row_index in range(model.rowCount()):
            item = model.item(row_index, 0)
            item_data = item.data(QtCore.Qt.UserRole + 1)
            items_data.append(item_data)
        return items_data

    def is_all_up_to_date(self):
        return all([item_data.is_up_to_date() for item_data in self.get_items_data()])

    def set_filter_outdated(self, filter_outdated):
        self.filter_proxy_model.set_filter_outdated(filter_outdated)
        self.filter_proxy_model.invalidateFilter()

    def update_all_to_hero(self):
        items_data = self.model.get_all_items_data()
        self.change_to_hero(items_data)

    def update_all_to_prod_ready(self):
        items_data = self.model.get_all_items_data()
        self.change_to_prod_ready(items_data)

    def update_all_to_latest(self):
        items_data = self.model.get_all_items_data()
        self.update_to_latest(items_data)

    def change_to_prod_ready(self, items_data):
        self.set_version(versioning.PROD_READY, items_data)
        self.update()

    def change_to_hero(self, items_data):
        """
        Args:
            items_data (list[ItemData]): list of items to change to hero
        """
        for item_data in items_data:
            inputs_data = item_data.children or [item_data]
            for input_data in inputs_data:
                input_name = getattr(input_data, NAME_LABEL.lower())
                hero_version = versioning.HERO
                self.change_input_version(input_name, hero_version)
        self.update()

    def update_to_latest(self, items_data):
        """
        Args:
            items_data (list[ItemData]): list of items to update to latest
        """

        for item_data in items_data:
            inputs_data = item_data.children or [item_data]
            for input_data in inputs_data:
                input_name = getattr(input_data, NAME_LABEL.lower())
                latest_version = input_data.available_versions[0]
                self.change_input_version(input_name, latest_version)
        self.update()

    def set_version_dialog(self, items_data):
        """
        Opens a dialog for the user to select the version he wants
        If multiple items are given, they should have the same available_versions
        (filter items before giving them to this function)
        Choices will be taken from the first item
        Args:
            items_data (list[ItemData]): list of items to set the version
        """
        available_versions = items_data[0].available_versions
        version_selector_dialog = SelectorDialog(
            title="Select version",
            description="Set version to",
            choices=available_versions
        )
        result = version_selector_dialog.exec_()
        if not result == QtWidgets.QDialog.Accepted:
            return

        version = version_selector_dialog.get_selected()
        self.set_version(version, items_data)
        self.update()

    def set_version(self, version, items_data):
        """
        Sets the inputs version in Kabaret for the given items data
        Args:
            version (str): version to set
            items_data (list[ItemData]): items data to retrieve inputs in Kabaret
        """
        for item_data in items_data:
            inputs_data = item_data.children or [item_data]
            for input_data in inputs_data:
                input_name = getattr(input_data, NAME_LABEL.lower())
                self.change_input_version(input_name, version)

    def change_type(self, items_data):
        """
        Opens a dialog for the user to select the type he wants
        If multiple items are given, they should have the same available_types
        (filter items before giving them to this function)
        Choices will be taken from the first item
        Args:
            items_data (list[ItemData]): list of items to change type
        """
        available_types = items_data[0].available_types

        type_selector_dialog = SelectorDialog(
            title="Select type",
            description="Set type to",
            choices=available_types
        )
        result = type_selector_dialog.exec_()
        if not result == QtWidgets.QDialog.Accepted:
            return

        product_type_name = type_selector_dialog.get_selected()
        for item_data in items_data:
            inputs_data = item_data.children or [item_data]
            for input_data in inputs_data:
                input_name = getattr(input_data, NAME_LABEL.lower())
                self.change_product_type(input_name, product_type_name)

        self.update()

    def select_in_outliner(self, items_data):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        maya_utils.cmds.select(clear=True)

        for item_data in items_data:
            inputs_data = item_data.children or [item_data]
            for input_data in inputs_data:
                nodes = maya_utils.cmds.referenceQuery(f"{input_data.name}RN", nodes=True)
                maya_utils.cmds.select(nodes, add=True)

    def toggle_enabled(self, items_data):
        """
        Args:
            items_data (list[ItemData]): items data to toggle enabled
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        for item_data in items_data:
            inputs_data = item_data.children or [item_data]
            for input_data in inputs_data:
                enabled = item_data.enabled
                toggled = not enabled

                kabaret_input = self.get_kabaret_input_from_input_data(input_data)
                kabaret_input.enabled.set(not enabled)
                reference = f"{input_data.name}RN"

                if not maya_utils.cmds.objExists(reference):
                    file_path = kabaret_input.get_direct_read_path()
                    maya_utils.add_reference(
                        file_path,
                        namespace=input_data.name
                    )
                if toggled:
                    maya_utils.load_reference(reference, force=True)
                else:
                    maya_utils.unload_reference(reference)
        self.update()

    def get_kabaret_input_from_input_data(self, input_data):
        """
        Gets corresponding kabaret input from input data
        Args:
            input_data (ItemData): input data to get the kabaret input
        """
        return self.task.inputs.get_mapped(input_data.name)

    def update(self, keep_view_settings=True):
        if keep_view_settings:
            self.save_view_settings()

        self.model.clear()
        self.model.setHorizontalHeaderLabels(COLUMNS)
        self.data = self.get_data_from_task(self.task)

        for product_data in self.data:
            self.model.add_rows(product_data)

        if keep_view_settings:
            self.load_view_settings()

    def change_input_version(self, input_name, version):
        try:
            kabaret_input = self.task.inputs.get_mapped(input_name)
        except kabaret.flow.MappedNameError:
            print(f"Input {input_name} not found, skipping change input version")
            return
        kabaret_input.version.set(version)
        scene_path = kabaret_input.get_direct_read_path()
        if not scene_path:
            QtWidgets.QMessageBox.warning(
                self,
                "Change version",
                f"No file found for '{input_name}' for version {version}",
                QtWidgets.QMessageBox.Ok
            )
            return

        self.change_reference(input_name, scene_path)

    def change_product_type(self, input_name, product_type_name):
        try:
            kabaret_input = self.task.inputs.get_mapped(input_name)
        except kabaret.flow.MappedNameError:
            print(f"Input {input_name} not found, skipping change product type")
            return

        kabaret_input.actor.set(product_type_name)
        scene_path = kabaret_input.get_direct_read_path()
        self.change_reference(input_name, scene_path)

    def change_reference(self, namespace, scene_path):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        reference_node = f"{namespace}RN"
        if not maya_utils.cmds.objExists(reference_node) or not maya_utils.cmds.objectType(reference_node):
            maya_utils.add_reference(scene_path, namespace=namespace)
        else:
            maya_utils.change_reference(reference_node, scene_path)

    def closeEvent(self, event):
        self.save_view_settings()

        super().closeEvent(event)

    def save_view_settings(self):
        # Save window layout
        settings = QtCore.QSettings("Supamonks", "SceneUpdater")
        settings.setValue("window_size", self.size())
        settings.setValue("window_pos", self.pos())

        header = self.view.header()
        for col in range(header.count()):
            settings.setValue(f"column_width_{col}", header.sectionSize(col))

        # Save sorting
        header = self.view.header()
        settings.setValue("sort_column", header.sortIndicatorSection())
        settings.setValue("sort_order", int(header.sortIndicatorOrder()))

        # Save expanded items
        expanded = []

        model = self.model

        def walk(index):
            for row in range(model.rowCount(index)):
                child = model.index(row, 0, index)
                if self.view.isExpanded(child):
                    expanded.append(model.data(child))
                walk(child)

        walk(QtCore.QModelIndex())
        settings.setValue("expanded_items", expanded)

    def load_view_settings(self):
        settings = QtCore.QSettings("Supamonks", "SceneUpdater")
        # Load window size and layout
        self.resize(settings.value("window_size", QtCore.QSize(1000, 500)))
        self.move(settings.value("window_pos", QtCore.QPoint(100, 100)))

        header = self.view.header()
        for column_index in range(header.count()):
            width = settings.value(f"column_width_{column_index}")
            if width:
                header.resizeSection(column_index, int(width))
            else:
                self.view.resizeColumnToContents(column_index)

        # Load sorting
        settings = QtCore.QSettings("Supamonks", "SceneUpdater")
        sort_column = settings.value("sort_column", 0, type=int)
        sort_order = QtCore.Qt.SortOrder(settings.value("sort_order", QtCore.Qt.AscendingOrder, type=int))
        self.view.sortByColumn(sort_column, sort_order)

        # Load expanded items
        expanded = settings.value("expanded_items", [])

        model = self.model

        def walk(index):
            for row in range(model.rowCount(index)):
                child = model.index(row, 0, index)
                if model.data(child) in expanded:
                    self.view.expand(child)
                walk(child)

        walk(QtCore.QModelIndex())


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


class SceneUpdaterModel(QtGui.QStandardItemModel):

    def get_all_items_data(self, recursive=False):
        """
        Get all top-level ItemData objects from the model.

        Args:
            recursive (bool): If true, also returns the children of top-level items

        Returns:
            list[ItemData]: Top-level items with their children already in `.children`
        """
        root = self.invisibleRootItem()
        results = []

        for row in range(root.rowCount()):
            item = root.child(row, 0)
            item_data = item.data(QtCore.Qt.UserRole + 1)

            if item_data:
                results.append(item_data)
                if item_data.children and recursive:
                    results.extend(item_data.children)

        return results

    def add_rows(self, item_data):
        """
        add row with given item data
        Args:
            item_data (ItemData): item's data
        """
        items = self.make_row_items(item_data)

        for child_data in item_data.children:
            child_items = self.make_row_items(child_data)
            child_items[0].setData(child_data, QtCore.Qt.UserRole + 1)
            items[0].appendRow(child_items)

        items[0].setData(item_data, QtCore.Qt.UserRole + 1)
        self.appendRow(items)

    def make_row_items(self, data):
        """
        Args:
            data (ItemData): row data

        Returns:
            (list[QtGui.QStandardItem]): row items
        """
        name_item = QtGui.QStandardItem(data.name)
        count_item = QtGui.QStandardItem(data.count)
        version_item = QtGui.QStandardItem(data.version)
        type_item = QtGui.QStandardItem(data.product_type)
        if not data.available_versions or version_item.text() not in (
                data.available_versions[0],
                versioning.HERO,
                versioning.PROD_READY):
            version_item.setForeground(QtGui.QBrush(QtGui.QColor(color.ERROR_COLOR)))
        else:
            version_item.setForeground(QtGui.QBrush(QtGui.QColor(color.VALID_COLOR)))

        items = [name_item, count_item, version_item, type_item]
        for item in items:
            if not data.enabled:
                item.setForeground(QtGui.QBrush(QtGui.QColor(color.DISABLED_COLOR)))
            if item.text() == INVALID_LABEL:
                item.setForeground(QtGui.QBrush(QtGui.QColor(color.ERROR_COLOR)))

        return [name_item, count_item, version_item, type_item]

    def get_model_item_by_data_and_key(self, data, key, parent_item=None):
        """
        Recursively gets an item by its name and key
        Args:
            data (ItemData): data of the row to get the item
            key (str): column's name the item is located into
            parent_item (QtGui.QStandardItem): parent item to search into

        Returns:
            (QtGui.QStandardItem): item found

        """
        if not parent_item:
            parent_item = self.invisibleRootItem()
        for row_index in range(parent_item.rowCount()):
            data_item = parent_item.child(row_index, 0)
            row_model_data = data_item.data(QtCore.Qt.UserRole + 1)

            if row_model_data is data:
                item = parent_item.child(row_index, COLUMNS.index(key))
                return item

            # Search recursively in child items
            child = parent_item.child(row_index, 0)
            if child and child.hasChildren():
                found = self.get_model_item_by_data_and_key(data, key, child)
                if found:
                    return found
        return None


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
        update_to_lasted_label = "Update to latest"
        update_to_latest_action = QtWidgets.QAction(update_to_lasted_label, self)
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
            update_to_latest_action.setDisabled(True)
            update_to_latest_action.setText(f"{update_to_latest_action} (Versions not for selection)")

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
            select_in_outline_action = QtWidgets.QAction("Select in outliner", self)
            select_in_outline_action.setIcon(resources.get_icon(("icons.flow", "cursor")))
            select_in_outline_action.triggered.connect(partial(self.controller.select_in_outliner, enabled_items))
            menu.addAction(select_in_outline_action)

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


class RecursiveFilterProxyModel(QtCore.QSortFilterProxyModel):

    def __init__(self):
        super().__init__()
        self.filter_outdated = False

    def filterAcceptsRow(self, source_row, source_parent):
        model = self.sourceModel()
        index = model.index(source_row, 0, source_parent)  # first column only
        item = model.itemFromIndex(index)
        if not item:
            return False

        item_data = item.data(QtCore.Qt.UserRole + 1)
        if item_data is None:
            return False

        if self.filter_outdated:
            print("Filter outdated")

            if item_data.is_up_to_date():
                return False

        # Check current row
        self.filterRegularExpression()
        if self.filterRegularExpression().match(index.data(QtCore.Qt.DisplayRole)).hasMatch():
            return True

        # Recursively check children
        for i in range(model.rowCount(index)):
            if self.filterAcceptsRow(i, index):
                return True

        return False

    def set_filter_outdated(self, filter_outdated):
        self.filter_outdated = filter_outdated
