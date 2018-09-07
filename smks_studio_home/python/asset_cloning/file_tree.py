import os

from qtpy import QtWidgets, QtGui


class FileNode(object):

    def __init__(self, filename, parent=None):
        super(FileNode, self).__init__()
        self.children = dict()
        items = filename.replace('\\', '/').split('/', 1)
        self.name = items[0]
        self.path = items[0]
        self.parent = None
        self.cache = ''
        if parent:
            self.set_parent(parent)
        if len(items) > 1:
            self.add_child(FileNode(items[1], self))

    def set_parent(self, parent):
        self.parent = parent
        if parent.path:
            self.path = '/'.join((parent.path, self.name))

    def add_child(self, file_node):
        if not isinstance(file_node, FileNode):
            file_node = FileNode(file_node, self)
        if file_node.name in self.children:
            self.children[file_node.name].add_children(file_node.children.values())
        else:
            file_node.set_parent(self)
            self.children[file_node.name] = file_node

    def read(self):
        if not self.cache:
            if os.path.isfile(self.path):
                try:
                    with open(self.path, 'r') as fs:
                        self.cache = fs.read()
                except (IOError, OSError), e:
                    self.cache = 'Error while reading file:\n%r' % e.message
            elif os.path.isdir(self.path):
                self.cache = '\n\t- '.join([''] + os.listdir(self.path))
            else:
                self.cache = 'No element at path %r' % self.path
        return self.cache

    def refresh(self):
        self.cache = ''

    def add_children(self, children):
        for child in children:
            self.add_child(child)

    def __eq__(self, other):
        if isinstance(other, FileNode):
            return other.name.__eq__(self.name)
        return False

    def __gt__(self, other):
        if isinstance(other, FileNode):
            return other.name.__gt__(self.name)
        return False

    def __lt__(self, other):
        if isinstance(other, FileNode):
            return other.name.__lt__(self.name)
        return False


class FileTreeItem(QtWidgets.QTreeWidgetItem):

    def __init__(self, parent, file_node):
        super(FileTreeItem, self).__init__()
        parent.addChild(self)
        self.file_node = file_node
        self.setText(0, file_node.name)
        if os.path.isdir(file_node.path):
            self.setIcon(0, self.treeWidget().style().standardIcon(QtWidgets.QStyle.SP_DirIcon))
        elif os.path.isfile(file_node.path):
            self.setIcon(0, self.treeWidget().style().standardIcon(QtWidgets.QStyle.SP_FileIcon))
        else:
            self.setIcon(0, self.treeWidget().style().standardIcon(QtWidgets.QStyle.SP_MessageBoxWarning))
        for child in file_node.children.values():
            FileTreeItem(self, child)


class FileTree(QtWidgets.QTreeWidget):

    class _FileChangedSignal(object):

        def __init__(self):
            super(FileTree._FileChangedSignal, self).__init__()
            self.connected_functions = set()

        def connect(self, func):
            self.connected_functions.add(func)

        def __call__(self, *args, **kwargs):
            for connected in self.connected_functions:
                connected(args[0] and args[0].file_node or None, args[1] and args[1].file_node or None)

    def __init__(self, parent=None):
        super(FileTree, self).__init__(parent)
        self.setHeaderLabels(('Filename', ))
        self.root = FileNode('')
        self.current_file_changed = self._FileChangedSignal()
        self.currentItemChanged.connect(self.current_file_changed)

    def set_files(self, files):
        for filename in files:
            self.root.add_child(filename)
        self.refresh()

    def refresh(self):
        while self.invisibleRootItem().childCount():
            self.invisibleRootItem().take(0)
        for child in self.root.children.values():
            FileTreeItem(self.invisibleRootItem(), child)
