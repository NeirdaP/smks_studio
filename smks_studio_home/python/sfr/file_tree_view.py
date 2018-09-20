from qtpy import QtWidgets

from file_tree_model import FileNode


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
        self.refresh()
        return _leaf

    def select_file(self, path):
        if not path:
            self.setCurrentItem(None)
            return
        try:
            self.setCurrentItem(self.leafs[path.replace('\\', '/')])
        except KeyError:
            pass

    def refresh(self):
        while self.invisibleRootItem().childCount():
            self.invisibleRootItem().takeChild(0)
        self.leafs.clear()
        for child in self.root.children.values():
            new_item = FileTreeItem(self.invisibleRootItem(), child)
            for leaf in new_item.leafs():
                self.leafs[leaf.file_node.path] = leaf
        self.expandAll()

    def __iter__(self):
        return self.root.__iter__()
