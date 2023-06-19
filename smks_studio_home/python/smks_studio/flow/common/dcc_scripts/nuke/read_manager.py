'''

import smks_studio.flow.common.dcc_scripts.nuke.read_manager
reload(smks_studio.flow.common.dcc_scripts.nuke.read_manager)


''' 
import os
import re
try:
    import nuke
except ImportError:
    pass  # not executed in nuke
from qtpy import QtGui, QtCore, QtWidgets

from . import read_check
from nukescripts import panels

_THE_PANEL = None

class QComboBox(QtWidgets.QComboBox):
    onclick = QtCore.Signal()

    def showPopup(self):
        self.onclick.emit()
        super().showPopup()

class ReadItem(QtWidgets.QTreeWidgetItem):

    def __init__(self, parent, node):
        self.node = node
        super(ReadItem, self).__init__(parent)
        if self.labels()[2]:
            self.QcomboWidget = QComboBox()
            self.QcomboWidget.onclick.connect(self.refresh_versions)
            self.QcomboWidget.currentTextChanged.connect(self._set_item)
            parent.setItemWidget(self, 2, self.QcomboWidget)
        self.setFlags(self.flags() | QtCore.Qt.ItemIsEditable)
        self.refresh()

    def __lt__(self, other):
        column = self.treeWidget().sortColumn()

        def split_nums(t):
            m = re.match('^(.+\D)(\d+)$', t)
            if m is not None:
                return m.group(1), int(m.group(2))
            return (t,)

        me = split_nums(self.labels()[column])
        other = split_nums(other.labels()[column])
        return me < other

    def labels(self):
        return [ v for v in [
            self.node_name(),
            self.image_name(),
            self.version(),
            self.frame_range(),
            self.dirname(),
        ] ]

    def refresh(self):
        for col, text in enumerate(self.labels()):
            if col == 2 and self.labels()[2]:
                self.QcomboWidget.addItem(text)
            else:
                self.setText(col, str(text))

    def node_name(self):
        return self.node.name()

    def set_node_name(self, value):
        self.node.setName(value)
        self.refresh()

    def _set_item(self, value):
        self.set_path(self.get_path(value))
        self.QcomboWidget.setCurrentText(value)


    def path(self):
        return self.node['file'].value().replace('\\', '/')

    def set_path(self, path):
        self.node['file'].setValue(path)
        self.refresh()

    def dirname(self):
        return os.path.dirname(self.path())

    def image_name(self):
        return os.path.basename(self.path())

    def frame_range(self):
        return str(self.node['first'].value()) + ":" + str(self.node['last'].value())

    def set_range(self, first, last):
        self.node['first'].setValue(int(first))
        self.node['last'].setValue(int(last))
        self.refresh()

    def version(self):
        path = self.path()
        folder = os.path.dirname(path).split('/')[-1]
        if re.search(".V[0-9]*.$", folder):
            return folder.split('.')[-1]
        return ''

    def refresh_versions(self):
        self.QcomboWidget.currentTextChanged.disconnect(self._set_item)
        if self.labels()[2]:
            self.QcomboWidget.clear()
            for version in self.list_versions():
                self.QcomboWidget.addItem(version)
                if version.startswith("["):
                    self.QcomboWidget.setCurrentText(version)
        self.QcomboWidget.currentTextChanged.connect(self._set_item)

    def list_versions(self):
        path = self.path()

        root = os.path.dirname(os.path.dirname(path))
        folder = os.path.dirname(path).split('/')[-1]

        if not re.search(".V[0-9]*.$", folder):
            print('No other version')
            return []
        base, version = folder.split('.')
        ret = []
        for name in sorted(os.listdir(root)):
            if re.search(base + ".V[0-9]*.$", name):
                v = name.split('.')[-1]
                if v == version:
                    v = '[' + v + ']'
                ret.append(v)

        return ret

    def get_path(self, version):
        path = self.path()

        root = os.path.dirname(os.path.dirname(path))
        folder = os.path.dirname(path).split('/')[-1]
        leaf = os.path.basename(path)

        base, v = folder.split('.')
        for name in sorted(os.listdir(root)):
            if re.search(base + "." + version, name):
                return root + '/' + name + '/' + leaf

    def list_versions_paths(self):
        path = self.path()

        root = os.path.dirname(os.path.dirname(path))
        folder = os.path.dirname(path).split('/')[-1]
        leaf = os.path.basename(path)

        if not re.search(".V[0-9]*.$", folder):
            print('No other version')
            return []
        base, version = folder.split('.')
        ret = []
        for name in sorted(os.listdir(root)):
            if re.search(base+".V[0-9]*.$", name):
                v = name.split('.')[-1]
                if v == version:
                    v = '['+v+']'
                ret.append((v, root + '/' + name + '/' + leaf))

        return ret

    def set_version(self, version):
        path = self.path()

        root = os.path.dirname(os.path.dirname(path))
        folder = os.path.dirname(path).split('/')[-1]
        leaf = os.path.basename(path)

        if not re.search(".V[0-9]*.$", folder):
            return []
        base = folder.split('.')[0]

        new_path = root + '/' + base + version + '/' + leaf
        self.set_path(new_path)

    def select_node(self, clear_selection=True, fit_view=True, show_properties=True):
        if clear_selection:
            [ n['selected'].setValue(False) for n in nuke.selectedNodes() ]
        self.node['selected'].setValue(True)
        if fit_view:
            nuke.zoom(1, [self.node.xpos(), self.node.ypos()])
        if show_properties:
            nuke.show(self.node)

    def shorten_name(self, remove_prefix):
        self.node.setName(self.node.name()[len(remove_prefix):])
        self.refresh()

    def fix(self):
        path = self.path()
        if '/WORK/' in path:
            path = path.replace('/WORK/', '/SYSTEM/RVS/REPO/')
            self.set_path(path)
        elif '/_WORK_/' in path:
            path = path.replace('/_WORK_/', '/System/Admin/Repository/')
            self.set_path(path)


class Delegate(QtWidgets.QStyledItemDelegate):

    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.index = None

    def createEditor(self, parent, option, index):
        self.index = index
        Delegate.delegate_parent = index.parent()
        editor = QtWidgets.QLineEdit(parent)
        if index.column() == "Frame Range":
            pattern = '^-?[0-9]*:-?[0-9]*$'
            reg = QtCore.QRegExp(pattern)
            reg_validator = QtGui.QRegExpValidator(reg)
            editor.setValidator(reg_validator)
        if index.column() == "Read Name":
            pattern = '^[0-9A-Za-z_]*$'
            reg = QtCore.QRegExp(pattern)
            reg_validator = QtGui.QRegExpValidator(reg)
            editor.setValidator(reg_validator)
        return editor

    def setEditorData(self, editor, index):
        super().setEditorData(editor, index)
        editor.setText(editor.text())

    def eventFilter(self, obj, event):
        if event.type() == QtCore.QEvent.KeyPress:
            if event.key() == 16777220:
                self.parent.itemChanged.emit(self.parent.itemFromIndex(self.index), self.index.column())
        return super().eventFilter(obj, event)


class TreeWidget(QtWidgets.QTreeWidget):
    def __init__(self):
        super(TreeWidget, self).__init__()
        self._double_clicked = False
        self.start_index = None
        self.released_index = None
    def mouseDoubleClickEvent(self, event):
        event_pos = event.pos()
        self.start_index = self.indexAt(event_pos)
        self._double_clicked = True

    def mouseReleaseEvent(self, event):
        if self._double_clicked:
            self._double_clicked = False
            event_pos = event.pos()
            self.released_index = self.indexAt(event_pos)
            self.doubleClicked.emit(self.released_index)
        super(TreeWidget, self).mouseReleaseEvent(event)

    def get_index(self):
        return [self.start_index, self.released_index]


class ReadManagerPanel(QtWidgets.QWidget):

    def __init__(self):
        self.nodelist = []
        self._double_clicked = False
        super(ReadManagerPanel, self).__init__()

        self.setWindowTitle('Supa Read Manager')
        self.setWindowFlags(QtCore.Qt.Window)

        self.tree = TreeWidget()

        self.tree.setItemDelegate(Delegate(self.tree))
        self.tree.setSortingEnabled(True)
        self.tree.setSelectionMode(self.tree.ExtendedSelection)

        self.tree.viewport().installEventFilter(self)
        self.tree.setHeaderLabels(('Read Name', 'Image', 'Version', 'Frame Range', 'Path'))
        self.tree.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._on_item_context_menu)
        self.tree.itemDoubleClicked.connect(self._on_dble_click)
        self.tree.itemClicked.connect(self._on_click)
        self.tree.itemChanged.connect(self._on_change)

        menu_bar = QtWidgets.QMenuBar(self)
        a = menu_bar.addAction('Refresh')
        a.triggered.connect(self.refresh)
        a = menu_bar.addAction('Add Sequence')
        a.triggered.connect(self.add_sequence)

        lo = QtWidgets.QVBoxLayout()
        lo.setMenuBar(menu_bar)
        lo.addWidget(self.tree)
        self.setLayout(lo)

        self._range_clipboard = 1, 1

        self.refresh()

    def closeEvent(self, e):
        global _THE_PANEL
        _THE_PANEL = None
        return super(ReadManagerPanel, self).closeEvent(e)

    def set_editable(self, editable=True):
        if editable:
            self.tree.setEditTriggers(QtWidgets.QAbstractItemView.AllEditTriggers)
        else:
            self.tree.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)

    def _on_dble_click(self, item, column):
        header = self.tree.headerItem()
        if (header.text(column) == 'Frame Range') | (header.text(column) == 'Read Name'):
            self._double_clicked = True
            self.set_editable(True)
            self.tree.editItem(item, column)
            self.set_editable(False)
        else:
            self.set_editable(False)

    def _edit_item(self, item, column, content):
        header = self.tree.headerItem()
        if header.text(column) == "Frame Range":
            value = content.split(':')
            if int(value[0]) > int(value[1]):
                max = value[0]
                min = value[1]
            else:
                max = value[1]
                min = value[0]
            item.set_range(min, max)
        if header.text(column) == "Read Name":
            item.set_node_name(content)

    def _on_change(self, item, column):
        header = self.tree.headerItem()
        items = self.tree.selectedItems()
        for item_inc in items:
            self._edit_item(item_inc, column, item.text(column))

    def _on_click(self, item, column):
        item.select_node(clear_selection=True, fit_view=True, show_properties=False)

    def _on_item_context_menu(self, pos):
        items = self.tree.selectedItems()
        m = QtWidgets.QMenu(self)
        if len(items)>1:
            m.addAction('Reload selected', self.reload)
            m.addAction('Set Version...', lambda il=items: self._on_change_items_version(il))
            m.addAction('Paste Range %s->%s'%self._range_clipboard, lambda il=items: self._on_past_range(il))
            m.addAction('Set Default Range', lambda il=items: self._on_set_default_range(il))
            m.addSeparator()
            m.addAction('Check Frames', lambda il=items: self._on_check_items(il))
            m.addAction('Fix Read', lambda il=items: self._on_fix_items(il))
            m.addAction('Select', lambda il=items: self._on_seletct_items(il))
            m.addSeparator()
        elif items:
            m.addAction('Reload all', lambda : self.reload_all())
            m.addAction('Change Path', lambda i=items[0]: self._on_edit_item_path(i))
            m.addSeparator()
            for (version, path) in items[0].list_versions_paths():
                a = m.addAction(version)
                a.triggered.connect(lambda i=items[0], p=path: self._set_item_path(i, p))
            m.addSeparator()
            m.addAction('Copy Range', lambda i=items[0]: self._on_copy_range(i))
            m.addAction('Set Default Range', lambda il=items: self._on_set_default_range(il))
            m.addSeparator()
            m.addAction('Check Frames', lambda il=items: self._on_check_items(il))
            m.addAction('Fix Read', lambda il=items: self._on_fix_items(il))
            m.addSeparator()
        m.addAction('Add Sequence', self.add_sequence)
        m.addAction('Refresh List', self.refresh)

        m.popup(self.tree.viewport().mapToGlobal(pos))

    def refresh(self):
        self.tree.clear()
        self.nodelist = []
        for node in [ n for n in nuke.allNodes() if n.Class() == 'Read' ]:
            self.nodelist.append(node)
            self.tree.blockSignals(True)
            item = self._add_item(node)
            item.setSelected(node['selected'].value())
            self.tree.blockSignals(False)

    def clear(self):
        self.tree.clear()

    def reload(self):
        items = self.tree.selectedItems()
        for item in items:
            item.node.knob("reload").execute()

    def reload_all(self):
        for node in self.nodelist:
            node.knob("reload").execute()


    def _add_item(self, node):
        return ReadItem(self.tree, node)

    def _get_clip_path_first_last(self, clip):
        try:
            path, range = clip.rsplit(' ', 1)
        except:
            path = clip
            first = 1
            last = 1
        else:
            first, last = [ int(v) for v in range.split('-') ]
        return path, first, last

    def add_sequence(self):
        space = 120
        x = None
        y = None
        default_path = None
        item = self.tree.currentItem()
        if item is not None:
            default_path = item.path()
            node = item.node
            space = node.screenWidth()*1.5
            x = node.xpos() + space
            y = node.ypos()

        clips = nuke.getClipname('Add Sequence', '*', default_path, multiple=True)
        if clips is None:
            return

        self.tree.selectionModel().clearSelection()
        created = []
        for clip in clips:
            path, first, last = self._get_clip_path_first_last(clip)
            read = nuke.nodes.Read()
            created.append(read)
            if x is not None:
                read.setXpos(x)
                x += space
            if y is not None:
                read.setYpos(y)
            read['file'].setValue(path)
            read['first'].setValue(first)
            read['last'].setValue(last)
            item = self._add_item(read)
            item.setSelected(True)

        [ node['selected'].setValue(False) for node in nuke.selectedNodes() ]
        [ node['selected'].setValue(True) for node in created ]
        nuke.zoom(-1) # fit selection

    def _on_change_items_version(self, items):
        versions = set()
        for item in items:
            version_names = [ i[0].strip('[]') for i in item.list_versions_paths() ]
            if not versions:
                versions.update(version_names)
            else:
                versions.intersection_update(version_names)

        m = QtWidgets.QMenu(self)
        for v in versions:
            m.addAction(v, lambda _v=v, il=items: self._set_items_version(il, _v))

        m.popup(QtGui.QCursor.pos())

    def _set_items_version(self, items, version):
        for item in items:
            item.set_version(version)

    def _on_edit_item_path(self, item):
        default_path = item.path()
        clip = nuke.getClipname('Change Sequence', '*', default_path, multiple=False)
        if clip is None:
            return
        path, first, last = self._get_clip_path_first_last(clip)
        item.set_path(path)
        item.set_range(first, last)

    def _set_item_path(self, item, path):
        item.set_path(path)

    def _on_seletct_items(self, items):
        [ n['selected'].setValue(False) for n in nuke.selectedNodes() ]
        for item in items:
            item.select_node(clear_selection=False, fit_view=False, show_properties=False)
        nuke.zoom(-1)

    def _on_check_items(self, items):
        read_check.check_reads([ item.node for item in items ])

    def _on_fix_items(self, items):
        for item in items:
            item.fix()

    def _on_copy_range(self, item):
        self._range_clipboard = item.first(), item.last()

    def _on_past_range(self, items):
        for item in items:
            item.set_range(*self._range_clipboard)

    def _on_set_default_range(self, items):
        first = nuke.root()['first_frame'].value()
        last = nuke.root()['last_frame'].value()
        for item in items:
            item.set_range(first, last)

def show_panel():
    pane = nuke.getPaneFor("example.test.panel")
    panels.registerWidgetAsPanel('smks_studio.flow.common.dcc_scripts.nuke.read_manager.ReadManagerPanel',
                                 'ReadManagerPanel', "example.test.panel", True).addToPane(pane)
