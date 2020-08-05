"""
file_tree_view.py
===================================
View displaying a tree of FileNode via a QTreeWidget
.. codeauthor:: Steeve VINCENT (firegreen) <firegreen_dev@gmail.com>
"""


from qtpy import QtWidgets, QtCore, QtGui

from .file_tree_model import FileNode


class FileTreeItem(QtWidgets.QTreeWidgetItem):

    def __init__(self, parent, file_node):
        super(FileTreeItem, self).__init__()
        parent.addChild(self)
        self.file_node = file_node
        self.setText(0, file_node.name)

        if file_node.is_dir():
            self.setIcon(0, self.treeWidget().style().standardIcon(QtWidgets.QStyle.SP_DirIcon))
        elif file_node.is_file():
            self.setIcon(0, self.treeWidget().style().standardIcon(QtWidgets.QStyle.SP_FileIcon))
        else:
            self.setIcon(0, self.treeWidget().style().standardIcon(QtWidgets.QStyle.SP_MessageBoxWarning))
        for child in file_node.children.values():
            FileTreeItem(self, child)

    def leafs(self):
        if self.childCount():
            leafs = []
            for i in range(self.childCount()):
                leafs = leafs + self.child(i).leafs()
        else:
            leafs = [self]
        return leafs

    def data(self, column, role):
        if column == 0 and role == QtCore.Qt.DisplayRole:
            path = self.file_node.name.split('/')
            if len(path) > 4:
                path = path[:3] + ['...'] + path[-2:]
            return '/'.join(path) + ('(Skipped)' if self.file_node._skipped else '')
        elif column == 0 and role == QtCore.Qt.TextColorRole:
            if self.file_node.skipped():
                # NOTE: Should be this statement below but no "Disabled" color is defined in DarkStyle
                # return QtWidgets.QApplication.palette().color(QtGui.QPalette.Disabled, QtGui.QPalette.WindowText)
                return QtGui.QColor(100,100,100)
        elif column == 0 and role == QtCore.Qt.FontRole:
            if self.file_node.skipped():
                font = super(FileTreeItem, self).data(column, role)
                if not font:
                    font = QtWidgets.QApplication.font()
                font.setItalic(True)
                return font
        return super(FileTreeItem, self).data(column, role)


class FileTreeWidget(QtWidgets.QTreeWidget):

    class _FileChangedSignal(object):

        def __init__(self):
            super(FileTreeWidget._FileChangedSignal, self).__init__()
            self.connected_functions = set()
            self.block = False

        def connect(self, func):
            self.connected_functions.add(func)

        def __call__(self, *args, **kwargs):
            if not self.block:
                for connected in self.connected_functions:
                    connected(args[0] and args[0].file_node or None, args[1] and args[1].file_node or None)

    def __init__(self, parent=None):
        super(FileTreeWidget, self).__init__(parent)
        self.setHeaderLabels(('Filename', ))
        self.root = FileNode('')
        self.leafs = {}
        self.current_file_changed = self._FileChangedSignal()
        self.currentItemChanged.connect(self.current_file_changed)
        self.setAutoScroll(False)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.setSelectionMode(self.ExtendedSelection)
        self.customContextMenuRequested.connect(self.open_context_menu)

    def add_files(self, files):
        _leafs = []
        for filename in files:
            file_node = FileNode(filename)
            _leafs.append(file_node.leafs()[0])
            self.root.add_child(file_node)
        self.refresh()
        return _leafs

    def add_file(self, filename):
        file_node = FileNode(filename)
        _leaf = file_node.leafs()[0]
        self.root.add_child(file_node)
        return _leaf

    def select_file(self, path):
        if not path:
            self.setCurrentItem(None)
            return
        try:
            leaf = self.leafs[path.replace('\\', '/')]
            self.setCurrentItem(leaf)
        except KeyError:
            pass

    def refresh(self):
        while self.invisibleRootItem().childCount():
            self.invisibleRootItem().takeChild(0)
        self.leafs.clear()
        first_leaf = None
        self.root.flat()
        for child in self.root.children.values():
            new_item = FileTreeItem(self.invisibleRootItem(), child)
            for leaf in new_item.leafs():
                if not first_leaf:
                    first_leaf = leaf
                self.leafs[leaf.file_node.path] = leaf
        self.expandAll()
        self.adjustSize()
        self.resizeColumnToContents(0)
        self.setCurrentItem(first_leaf)
        self.scrollTo(self.currentIndex())
        if self.horizontalScrollBar():
            self.horizontalScrollBar().setValue(self.visualRect(self.currentIndex()).x() - self.indentation())

    def resizeEvent(self, event):
        self.scrollTo(self.currentIndex())
        if self.horizontalScrollBar():
            self.horizontalScrollBar().setValue(self.visualRect(self.currentIndex()).x() - self.indentation())
        super(FileTreeWidget, self).resizeEvent(event)

    @classmethod
    def skip_nodes(cls, nodes, skip=True):
        for n in nodes:
            n.skip_it(skip)

    def open_context_menu(self, point):
        import functools
        index = self.indexAt(point)
        if not index.isValid():
            return
        item = self.itemFromIndex(index)
        if not item.isSelected():
            self.setCurrentItem(item, QtCore.QItemSelectionModel.SelectCurrent)
        file_nodes = []
        for item in self.selectedItems():

            if item.file_node.is_file() or item.file_node.is_dir():
                file_nodes.append(item.file_node)

        if file_nodes:
            context_menu = QtWidgets.QMenu(self)
            if self.currentItem().file_node._skipped:
                context_menu.addAction('Process', functools.partial(self.skip_nodes, nodes=file_nodes, skip=False))
            else:
                context_menu.addAction('Skip', functools.partial(self.skip_nodes, nodes=file_nodes, skip=True))
            context_menu.exec_(self.viewport().mapToGlobal(point))


    def __iter__(self):
        return self.root.__iter__()
