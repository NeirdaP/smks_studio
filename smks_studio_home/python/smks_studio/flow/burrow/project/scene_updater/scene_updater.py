import kabaret.flow
from qtpy import QtWidgets, QtCore
from collections import defaultdict

from smks_studio.flow.burrow.project.scene_updater.constants import NAME_LABEL, INVALID_LABEL, COLUMNS
from smks_studio.flow.burrow.project.scene_updater.scene_updater_model import ItemData, SceneUpdaterModel, \
    RecursiveFilterProxyModel
from smks_studio.flow.burrow.project.scene_updater.scene_updater_view import SelectorDialog, SceneUpdaterView, \
    TopLineWidget
from smks_studio.flow.common.file import versioning
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput


class MayaSceneUpdater(QtWidgets.QWidget):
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

    def get_data_from_task(sSelf, task):
        """
        Makes a list of ItemData based on the inputs of the task
        Each ItemData of the list represents a product, the "children" attribute of these ItemData (a list of ItemData)
        stores each input related to this product
        Args:
            task: Kabaret task

        Returns:
            (list[smks_studio.flow.burrow.project.scene_updater.scene_updater_model.ItemData]):
            items data representing products and inputs of the task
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
                available_versions = input_data.available_versions
                if not available_versions:
                    continue
                latest_version = available_versions[0]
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
                nodes = maya_utils.cmds.referenceQuery(f"{input_data.name}RN", nodes=True, dagPath=True)
                nodes = [node for node in nodes if maya_utils.cmds.objectType(node) == "transform"]
                root_nodes = maya_utils.roots_of(nodes)
                maya_utils.cmds.select(root_nodes, add=True)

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
        expanded = self.get_expanded_items()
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
        self.restore_expanded_items(expanded)

    def get_expanded_items(self):
        model = self.model
        proxy = self.filter_proxy_model
        expanded = []

        def walk(index):
            for row in range(model.rowCount(index)):
                child = model.index(row, 0, index)
                proxy_index = proxy.mapFromSource(child)

                if proxy_index.isValid() and self.view.isExpanded(proxy_index):
                    item = model.itemFromIndex(child)
                    item_data = item.data(QtCore.Qt.UserRole + 1)
                    if item_data:
                        expanded.append(item_data.as_dict())

                walk(child)

        walk(QtCore.QModelIndex())
        return expanded

    def restore_expanded_items(self, expanded: list):
        model = self.model
        proxy = self.filter_proxy_model

        def walk(index):
            for row in range(model.rowCount(index)):
                child = model.index(row, 0, index)
                item = model.itemFromIndex(child)
                item_data = item.data(QtCore.Qt.UserRole + 1)
                if item_data.as_dict() in expanded:
                    proxy_index = proxy.mapFromSource(child)
                    if proxy_index.isValid():
                        self.view.expand(proxy_index)
                walk(child)

        walk(QtCore.QModelIndex())
