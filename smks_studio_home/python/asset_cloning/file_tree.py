import os
import re
import collections, bisect
from threading import Thread
from time import sleep, time

from qtpy import QtWidgets


class ReplaceState(object):
    UNRESOLVED = 0
    REPLACE = 1
    KEEP_OLD = 2


class SearchItem(object):

    def __init__(self, position=-1, length=-1, replacing_text=''):
        super(SearchItem, self).__init__()
        self.position = position
        self.length = length
        self.replacing_text = replacing_text


class ReplaceItem(SearchItem):

    def __init__(self, position=-1, original_text='', replacing_text=''):
        super(ReplaceItem, self).__init__(position, len(original_text + '/%s' % replacing_text), replacing_text)
        self.original_text = original_text
        self.state = ReplaceState.UNRESOLVED

    def text(self):
        if self.state == ReplaceState.UNRESOLVED:
            return self.preview_text()
        elif self.state == ReplaceState.REPLACE:
            return self.replacing_text
        else:
            return self.original_text

    def preview_text(self):
        return self.original_text + '/%s' % self.replacing_text

    def keep_old(self):
        self.state = ReplaceState.KEEP_OLD

    def replace(self):
        self.state = ReplaceState.REPLACE


class FileNode(object):

    def __init__(self, filename, parent=None):
        super(FileNode, self).__init__()
        self.children = dict()
        items = filename.replace('\\', '/').split('/', 1)
        self.name = items[0]
        self.path = items[0]
        self.parent = None

        self.cache = ''
        self.search_items = collections.OrderedDict()
        self.replace_items = collections.OrderedDict()

        self.stop_thread = False
        self.thread = None

        self.search_handler = set()
        self.notify_rate = 5  # number of items found before notifying handlers

        if parent:
            self.set_parent(parent)
        if len(items) > 1:
            self.add_child(FileNode(items[1], self))

    def get_next_search_item(self, text_position=-1):
        index = bisect.bisect_right(self.search_items.keys(), text_position)
        try:
            return self.search_items.values()[index], self.replace_items.values()[index]
        except IndexError:
            return None

    def add_search_handler(self, handler):
        self.search_handler.add(handler)

    def remove_search_handler(self, handler):
        self.search_handler.remove(handler)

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

    def text(self):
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

    def preview(self):
        text = self.text()
        result = ''
        i = 0
        replace_items = self.replace_items.values()
        for item_id, item in enumerate(self.search_items.values()):
            result = result + text[i:item.position]
            replacing = replace_items[item_id].preview_text()
            result = result + replacing
            i = item.position+item.length
        result = result + text[i:]
        return result

    def result(self):
        text = self.text()
        result = ''
        i = 0
        replace_items = self.replace_items.values()
        for item_id, item in enumerate(self.search_items.values()):
            result = result + text[i:item.position]
            replacing = replace_items[item_id].text()
            result = result + replacing
            i = item.position+item.length
        result = result + text[i:]
        return result

    def _search_process(self, replacement):
        text = self.text()
        self.search_items = collections.OrderedDict()
        start = time()

        new_items = set()

        for wildcard, replacing in replacement:
            for match in wildcard.finditer(text):
                search_item = SearchItem(match.start(), len(match.group(0)), replacing)
                self.search_items[match.start()] = search_item
                new_items.add(search_item)
                if len(new_items) >= self.notify_rate:
                    self.search_notify(new_items)
                    new_items.clear()
                    if self.stop_thread:
                        break
                    else:
                        sleep(0.01)
        
        self.replace_items.clear()
        i = 0
        result = ''
        for item in self.search_items.values():
            result = result + text[i:item.position]
            replace_item = ReplaceItem(len(result), text[item.position:item.position + item.length], item.replacing_text)
            self.replace_items[len(result)] = replace_item
            result = result + replace_item.preview_text()
            i = item.position + item.length
            if self.stop_thread:
                break
            else:
                sleep(0.01)
        print "done in %rs" % (time() - start)
        self.thread = None

    def _search(self, replacement):
        text = self.text()
        self.search_items = collections.OrderedDict()
        start = time()

        for wildcard, replacing in replacement:
            for match in wildcard.finditer(text):
                search_item = SearchItem(match.start(), len(match.group(0)), replacing)
                self.search_items[match.start()] = search_item

        self.replace_items.clear()
        i = 0
        result = ''
        for item in self.search_items.values():
            result = result + text[i:item.position]
            replace_item = ReplaceItem(len(result), text[item.position:item.position + item.length], item.replacing_text)
            self.replace_items[len(result)] = replace_item
            result = result + replace_item.preview_text()
            i = item.position + item.length
        print "done in %rs" % (time() - start)
        self.search_notify(self.search_items)

    def search_notify(self, new):
        for handler in self.search_handler:
            handler(new, self.search_items)

    def search(self, replacement):
        """
        :param replacement: tuple (str, str): wildcard -> replacing text
        """
        replacement_with_re = [(re.compile(wildcard), replacing) for wildcard, replacing in replacement]
        self._search(replacement_with_re)

    def start_search_process(self, replacement):
        """
        :param replacement: tuple (str, str): wildcard -> replacing text
        """
        self.stop_search_process()
        replacement_with_re = [(re.compile(wildcard), replacing) for wildcard, replacing in replacement]
        self.thread = Thread(target=self._search_process, args=(replacement_with_re, ))
        self.thread.start()

    def stop_search_process(self):
        if self.thread:
            self.stop_thread = True
            self.thread.join()
            self.stop_thread = False
            self.thread = None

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
        self.expandAll()
