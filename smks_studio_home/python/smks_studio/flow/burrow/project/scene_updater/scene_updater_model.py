from qtpy import QtGui, QtCore

from smks_studio.flow.burrow.project.scene_updater.constants import INVALID_LABEL, COLUMNS
from smks_studio.flow.common.file import versioning
from smks_studio.utils import color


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

    def as_dict(self):
        return dict(
            name=self.name,
            version=self.version,
            product_type=self.product_type,
            product_name=self.product_name,
            enabled=self.enabled,
        )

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
        if not self.available_versions:
            return False

        return all([item.version in (
            self.available_versions[0],
            versioning.HERO, versioning.PROD_READY
        ) for item in items])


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
            ):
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

    def flags(self, index):
        # Return default flags but exclude ItemIsEditable
        return QtCore.Qt.ItemIsSelectable | QtCore.Qt.ItemIsEnabled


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
