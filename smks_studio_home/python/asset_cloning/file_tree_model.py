import os
from finder import Finder


class FileNode(object):

    class Iterator(object):

        def __init__(self, start_file_node):
            self.current = start_file_node

        def next(self):
            if not self.current:
                raise StopIteration()

            _current = self.current.first
            while not _current and self.current:
                _current = self.current.sibling
                self.current = self.current.parent
            if not _current:
                return None

            self.current = _current
            return self.current

    def __init__(self, filename, parent=None):
        super(FileNode, self).__init__()
        self.children = dict()
        self.first = None
        self.last = None
        self.sibling = None
        self.parent = None

        self.finder = None

        items = filename.replace('\\', '/').split('/', 1)
        self.name = items[0]
        self.path = items[0]

        self.cache = ''

        if parent:
            self.set_parent(parent)
        if len(items) > 1:
            self.add_child(FileNode(items[1], self))

    def set_finder(self, replacement):
        """
        :param replacement: tuple (str, str): wildcard -> replacing text
        """
        self.finder = Finder(self, replacement)

    def set_parent(self, parent):
        self.parent = parent
        if parent.path:
            self.path = '/'.join((parent.path, self.name))

    def add_child(self, file_node):
        if not isinstance(file_node, FileNode):
            file_node = FileNode(file_node)
        if file_node.name in self.children:
            self.children[file_node.name].add_children(file_node.children.values())
        else:
            file_node.set_parent(self)
            self.children[file_node.name] = file_node
            if self.first:
                file_node.sibling = self.first
            self.first = file_node
            if not self.last:
                self.last = file_node

    def leafs(self):
        if self.children:
            leafs = []
            for child in self.children.values():
                leafs = leafs + child.leafs()
            return leafs
        else:
            return [self]

    def add_children(self, children):
        for child in children:
            self.add_child(child)

    def refresh(self):
        self.cache = ''

    def text(self):
        if not self.cache:
            if self.is_file():
                try:
                    with open(self.path, 'r') as fs:
                        self.cache = fs.read()
                except (IOError, OSError), e:
                    self.cache = 'Error while reading file:\n%r' % e.message
            elif self.is_dir():
                self.cache = '\n\t- '.join([''] + os.listdir(self.path))
            else:
                self.cache = 'No element at path %r' % self.path
        return self.cache

    def is_file(self):
        return os.path.isfile(self.path)

    def is_dir(self):
        return os.path.isdir(self.path)

    def exists(self):
        return os.path.exists(self.path)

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

    def __iter__(self):
        return self.Iterator(self)
