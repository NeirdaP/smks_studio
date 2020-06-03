"""
file_tree_model.py
===================================
Describe the model of file tree. Each leaf of this tree give access to a file content which can support a Finder for
processing find and replace.
.. author:: Steeve VINCENT (firegreen) <firegreen_dev@gmail.com>
"""

import os
import logging
from collections import OrderedDict

from six import text_type as unicode


from .finder import Finder


class FileNode(object):
    """
    Object which construct a tree of files as they are represented in the File System
    """

    class Iterator(object):
        """
        This iterator walk through the FileNode tree by going to the deepest level and then visiting sibling File or Folder
        (FileNode with the same parent)
        """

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
                raise StopIteration()

            self.current = _current
            return self.current

        def __next__(self):
            return self.next()

    def __init__(self, filename, parent=None):
        """
        Make a FileNode tree from the path given by filename
        :param parent: FileNode parent which will contain this FileNode
        """
        super(FileNode, self).__init__()
        self.children = OrderedDict()
        self.first = None
        self.last = None
        self.sibling = None
        self.parent = None

        self.finder = None

        items = filename.replace('\\', '/').split('/', 1)
        self.name = items[0]
        self.path = items[0]

        self.cache = ''

        self._skipped = False

        if parent:
            self.set_parent(parent)
        if len(items) > 1:
            self.add_child(FileNode(items[1], self))

    def set_finder(self, replacement):
        """
        Make a finder from the list of replacement
        :param replacement: list of tuple (str, str): wildcard -> replacing text
        """
        self.finder = Finder(self, replacement)
        return self.finder

    def skipped(self):
        """
        attribute which define whether the file should process replacements or not
        """
        if self._skipped:
            return True
        if self.parent:
            return self.parent.skipped()
        return False

    def is_processable(self):
        if not self.is_file():
            return False
        basename = os.path.basename(self.path).lower()
        if basename.startswith('.'):
            return False
        if '_autosave' in basename:
            return False
        if '.exr.tx' in basename:
            return False
        if basename.endswith('swatch'):
            return False
        return os.path.splitext(basename)[-1] not in ('.jpeg', '.png', '.exr', '.tx', '.spp')

    def remove_finder(self):
        self.finder = None

    def set_parent(self, parent):
        self.parent = parent
        self._update_path()

    def set_name(self, name):
        self.name = name
        self._update_path()

    def _update_path(self):
        if self.parent.path:
            self.path = '/'.join((self.parent.path, self.name))
        else:
            self.path = self.name

    def add_child(self, file_node):
        """
        If file_node is a path, split this path into children for each element of this path
        :param file_node: relative path or FileNode
        """
        if not isinstance(file_node, FileNode):
            file_node = FileNode(file_node)
        if file_node.name in self.children:
            self.children[file_node.name].add_children(file_node.children.values())
        else:
            file_node.set_parent(self)
            self.children[file_node.name] = file_node
            if not self.first:
                self.first = file_node
            if self.last:
                self.last.sibling = file_node
            self.last = file_node

    def flat(self):
        """
        Flat the tree by merging path if they have only one child.
                /  \                     /    \
             path  path              path/to  path
             /      \        -->      /        \
           to      file             file      file
          /
        file
        """
        if not self.is_root() and len(self.children) == 1:
            child = next(iter(self.children.values()))
            if child.children:
                self.set_name('/'.join((self.name, child.name)))
                self.children = child.children
                for new_child in self.children.values():
                    new_child.set_parent(self)
                self.flat()
        for child in self.children.values():
            child.flat()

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

    def skip_it(self, skip_it):
        """
        see skipped()
        """
        self._skipped = skip_it

    def refresh(self):
        self.cache = ''

    def text(self):
        import codecs
        error_chars = []

        """
        :return: if the FileNode represent a file in the file system then return its content, else if it's a Folder
        return a list of contained files or folders. Return "No element" otherwise
        """
        if not self.cache:
            if self.is_file():
                try:
                    with codecs.open(self.path, encoding='latin-1') as fs:
                        try:
                            self.cache = fs.read()
                            self.cache = unicode(self.cache)
                        except UnicodeError as e:
                            logging.getLogger('sfr.io').error("Error while reading file %s" % self.path)
                            logging.getLogger('sfr.io').exception(str(e))
                            self.cache = ''
                except (IOError, OSError) as e:
                    self.cache = 'Error while reading file:\n%r' % str(e)
            elif self.is_dir():
                self.cache = '\n\t- '.join([''] + os.listdir(self.path))
            else:
                self.cache = 'No element at path %r' % self.path
        return self.cache

    def is_root(self):
        return self.parent is None

    def is_file(self):
        basename = os.path.basename(self.path)
        if basename.startswith('.'):
            return False
        if basename.endswith('.db'):
            return False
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
