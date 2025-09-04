"""

import smks_studio.flow.common.dcc_scripts.nuke.read_manager
reload(smks_studio.flow.common.dcc_scripts.nuke.read_manager)


"""
import os
import re
try:
    import nuke
except ImportError:
    pass  # not executed in nuke
from qtpy import QtGui, QtCore, QtWidgets

from . import read_check
from nukescripts import panels

from kabaret.app.resources import get_icon
from smks_studio.flow.common.file import versioning

_THE_PANEL = None


class QComboBoxTreeWidget(QtWidgets.QComboBox):
    onclick = QtCore.Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.setFocusPolicy(QtCore.Qt.NoFocus)
        self.parent = parent  # QTreeWidget

    def set_background(self, default):
        """
        Define custom stylesheet for QComboBox when a row is selected.
        """
        if default:
            self.setStyleSheet("")
        else:
            self.setStyleSheet(
                "QComboBox { background-color: #D6851C; color: #4F4F4F; } QComboBox::item { color: #BBBBBB; }\
                QComboBox::item:selected { color: #222222; }")

    def showPopup(self):
        self.onclick.emit()
        super().showPopup()

    def mousePressEvent(self, event):
        items = self.parent.selected_items

        super(QComboBoxTreeWidget, self).mousePressEvent(event)

        # Check if the item, which is parent of the clicked QComboBox, was selected before to be activated.
        # In case the item was not selected, selection set 'selected_items' has to be updated with the item of the
        # activated QComboBox only (new selection).
        # In case the item was part of the selection set, all items of in 'selected_items' has to be selected to
        # counteract the action of super()
        if self.parent.selectedItems()[0] in items:
            for item in items:
                item.setSelected(True)
        else:
            self.parent.selected_items = self.parent.selectedItems()


class ReadItem(QtWidgets.QTreeWidgetItem):

    def __init__(self, parent, node):
        super(ReadItem, self).__init__(parent)
        self.node = node
        self.parent = parent

        # re compilation
        # self.version_matcher = re.compile(r"\.(\w+)?(V[0-9]+)$")
        self.version_matcher = re.compile(r"\.(\w+)?(V[0-9]+)$")
        self.split_matcher = re.compile(r"^(.+\D)(\d+)$")

        self.version_cmb = None
        self.localize_cmb = None
        self.missing_cmb = None
        self.add_combo()

        self.setFlags(self.flags() | QtCore.Qt.ItemIsEditable)
        self.refresh()

    def __eq__(self, other):
        if not isinstance(other, self.__class__):
            return NotImplemented
        return self is other

    def __hash__(self):
        return id(self)

    def __lt__(self, other):
        column = self.treeWidget().sortColumn()

        def split_nums(t):
            t = str(t).casefold()
            m = self.split_matcher.match(t)
            if m is not None:
                return m.group(1).casefold(), int(m.group(2))
            return t,

        column_name = self.treeWidget().headerItem().text(column)

        # numerical order for column with numerical value only
        if (column_name == self.parent.column_last_label)\
                or (column_name == self.parent.column_first_label)\
                or (column_name == self.parent.column_static_label):

            me = int(self.labels()[column])
            other = int(other.labels()[column])
            return me < other

        me = split_nums(self.labels()[column])
        other = split_nums(other.labels()[column])
        return me < other

    def add_combo(self):
        # combobox versions
        if self.get_version():
            self.version_cmb = QComboBoxTreeWidget(self.treeWidget())
            self.version_cmb.onclick.connect(self.refresh_versions)
            self.version_cmb.activated.connect(lambda index: self.update_combo_version(index, self.version_cmb))
            self.version_cmb.setMinimumWidth(50)
            self.parent.setItemWidget(self, 1, self.version_cmb)

        # combobox localize
        self.localize_cmb = QComboBoxTreeWidget(self.treeWidget())
        for localize_policy in ['on', 'auto', 'on demand', 'off']:
            self.localize_cmb.addItem(localize_policy)
        self.localize_cmb.setCurrentText(self.get_localize_policy())
        self.localize_cmb.activated.connect(lambda index: self.update_combo_localize(index, self.localize_cmb))
        self.localize_cmb.setMinimumWidth(50)
        self.parent.setItemWidget(self, 4, self.localize_cmb)

        # combobox missing frames
        self.missing_cmb = QComboBoxTreeWidget(self.treeWidget())
        for localize_policy in ['error', 'black', 'checkerboard', 'nearest frame']:
            self.missing_cmb.addItem(localize_policy)
        self.missing_cmb.setCurrentText(self.get_localize_policy())
        self.missing_cmb.activated.connect(lambda index: self.update_combo_missing(index, self.missing_cmb))
        self.missing_cmb.setMinimumWidth(50)
        self.parent.setItemWidget(self, 6, self.missing_cmb)

    def update_combo_localize(self, index, sender):
        # sender -> QComboBox sending signal
        sender_value = sender.itemText(index)

        self.set_localization_policy(sender_value)

        items = self.update_combo(index, sender)

        # ask for QComboBox update for remaining items
        self.treeWidget().on_combo_change.emit("localize", items, sender_value)

    def update_combo_version(self, index, sender):
        # sender -> QComboBox sending signal
        sender_value = sender.itemText(index)

        self.set_item(sender_value)

        items = self.update_combo(index, sender)

        # ask for QComboBox update for remaining items
        self.treeWidget().on_combo_change.emit("version", items, sender_value)

    def update_combo_missing(self, index, sender):
        # sender -> QComboBox sending signal
        sender_value = sender.itemText(index)

        self.set_on_missing_frame(sender_value)

        items = self.update_combo(index, sender)

        # ask for QComboBox update for remaining items
        self.treeWidget().on_combo_change.emit("missing", items, sender_value)

    def update_combo(self, index, sender):
        # remove already processed item
        items = self.treeWidget().selected_items

        if self in items:
            items.remove(self)

        return items

    def edit_node(self, clear_selection=True, fit_view=True, show_properties=True):
        if show_properties:
            nuke.show(self.node)

    def fix(self):
        path = self.get_path()
        if '/WORK/' in path:
            path = path.replace('/WORK/', '/SYSTEM/RVS/REPO/')
            self.set_path(path)
        elif '/_WORK_/' in path:
            path = path.replace('/_WORK_/', '/System/Admin/Repository/')
            self.set_path(path)

    def labels(self):
        return [v for v in [
            self.get_node_name(),
            self.get_version(),
            self.get_first(),
            self.get_last(),
            self.get_localize_policy(),
            self.get_static_frame(),
            self.get_on_missing_frame(),
            self.image_name(),
            self.dir_name(),
        ]]

    def get_localize_policy(self):
        value = ['on', 'auto', 'on demand', 'off']
        return value[int(self.node.knob('localizationPolicy').getValue())]

    def set_localization_policy(self, policy):
        value = {'on': 0, 'auto': 1, 'on demand': 2, 'off': 3}
        self.node.knob('localizationPolicy').setValue(value[policy])
        self.refresh()

    def get_on_missing_frame(self):
        value = ['error', 'black', 'checkerboard', 'nearest frame']
        return value[int(self.node.knob('on_error').getValue())]

    def set_on_missing_frame(self, function):
        value = {'error': 0, 'black': 1, 'checkerboard': 2, 'nearest frame': 3}
        self.node.knob('on_error').setValue(value[function])
        self.refresh()

    def get_static_frame(self):
        return int(self.node.knob('postage_stamp_frame').getValue())

    def set_static_frame(self, frame):
        self.node.knob('postage_stamp_frame').setValue(float(frame))
        self.refresh()

    def get_first(self):
        return self.node['first'].value()

    def set_first(self, first):
        self.node['first'].setValue(int(first))
        self.refresh()

    def get_last(self):
        return self.node['last'].value()

    def set_last(self, last):
        self.node['last'].setValue(int(last))
        self.refresh()

    def set_item(self, value):
        if not self.version_cmb:
            return
        path = self.get_new_path(value) or self.get_new_path("Render_of_" + value)
        if path:
            self.set_path(path)
            self.version_cmb.setCurrentText(value)

    def dir_name(self):
        return os.path.dirname(self.get_path())

    def image_name(self):
        return os.path.basename(self.get_path())

    def get_node_name(self):
        return self.node.name()

    def set_node_name(self, value):
        self.node.setName(value)
        self.refresh()

    def shorten_name(self, remove_prefix):
        self.node.setName(self.node.name()[len(remove_prefix):])
        self.refresh()

    def select_node(self, clear_selection=True, fit_view=True, show_properties=True):
        if clear_selection:
            [n['selected'].setValue(False) for n in nuke.selectedNodes()]
        self.node['selected'].setValue(True)
        if fit_view:
            nuke.zoom(1, [self.node.xpos(), self.node.ypos()])
        if show_properties:
            nuke.show(self.node)

    def get_path(self):
        return self.node['file'].value().replace('\\', '/')

    def get_new_path(self, version):
        path = self.get_path()

        root = os.path.dirname(os.path.dirname(path))
        folder = os.path.basename(os.path.dirname(path))
        leaf = os.path.basename(path)

        base_folder, v = folder.rsplit('.', 1)
        leaf_split = leaf.split('.', 1)

        for name in sorted(os.listdir(root)):

            if base_folder + "." + version == name:

                # check if filename contains the version (ex 'CLSH_SEQ001_SH0010_LGT.V030_RGB_Utilities.####.exr')
                leaf_has_version = (leaf_split[1][0:4] == v[-4:])
                if leaf_has_version:
                    leaf_split[1] = version[-4:] + leaf_split[1][4:]
                    leaf = '.'.join(leaf_split)  # update leaf with new version number

                return root + '/' + name + '/' + leaf

    def set_path(self, path):
        self.node['file'].setValue(path)
        self.refresh()

    def set_range(self, first, last):
        self.node['first'].setValue(int(first))
        self.node['last'].setValue(int(last))
        self.refresh()

    def refresh(self):
        for col, text in enumerate(self.labels()):
            if col == 1 and self.get_version():  # version
                self.version_cmb.addItem(text)
            elif col == 4:  # localize
                self.localize_cmb.setCurrentText(text)
            elif col == 6:  # on missing frame
                self.missing_cmb.setCurrentText(text)
            else:
                self.setText(col, str(text))

    def get_version(self):

        path = self.get_path()
        folder = os.path.dirname(path).split('/')[-1]
        if folder.endswith(f".{versioning.PROD_READY}") or self.version_matcher.search(folder):
            return folder.split('.')[-1].split('_')[-1]
        return ''

    def list_versions(self):
        path = self.get_path()

        root = os.path.dirname(os.path.dirname(path))
        folder = os.path.dirname(path).split('/')[-1]

        if (not self.version_matcher.search(folder) and not folder.endswith(f".{versioning.PROD_READY}")
                and not folder.endswith(f".{versioning.HERO}")):
            print('No other version')
            return []
        base, version = folder.split('.')
        ret = []
        for name in sorted(os.listdir(root)):
            if name == base + f".{versioning.PROD_READY}":
                v = versioning.PROD_READY
                if v == version:
                    v = '[' + v + ']'
                ret.append(v)
            elif name == base + f".{versioning.HERO}":
                v = versioning.HERO
                if v == version:
                    v = '[' + v + ']'
                ret.append(v)

            match = re.search("^"+base+"\.(\w+)?(V[0-9]+)$", name)
            if match:
                v = match.group(2)
                if (match.group(1) or "") + v == version:
                    v = '[' + v + ']'
                ret.append(v)

        ret.sort(key=lambda x: x.strip('[]'))
        print(ret)
        return ret

    def refresh_versions(self):
        self.version_cmb.activated.disconnect()
        self.version_cmb.clear()
        for version in self.list_versions():
            if version.startswith("["):
                version = version[1:-1]
                self.version_cmb.addItem(version)
                self.version_cmb.setCurrentText(version)
            else:
                self.version_cmb.addItem(version)

        self.version_cmb.activated.connect(lambda index: self.update_combo_version(index, self.version_cmb))

    def set_version(self, version):
        path = self.get_path()

        root = os.path.dirname(os.path.dirname(path))
        folder = os.path.basename(os.path.dirname(path))
        leaf = os.path.basename(path)

        if not self.version_matcher.search(folder) and not folder.endswith(f".{versioning.PROD_READY}"):
            return []
        base = folder.split('.')[0]

        new_path = root + '/' + base + version + '/' + leaf
        self.set_path(new_path)


class Delegate(QtWidgets.QStyledItemDelegate):
    """
    Delegate class for QTreeWidget.
    """

    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.index = None

    def createEditor(self, parent, option, index):
        self.index = index
        Delegate.delegate_parent = index.parent()
        editor = QtWidgets.QLineEdit(parent)
        column = self.parent.headerItem().text(index.column())
        if (column == self.parent.column_first_label) | (column == self.parent.column_last_label) |\
                                                        (column == self.parent.column_static_label):
            editor.setValidator(QtGui.QIntValidator())
        if column == self.parent.column_name_label:
            pattern = r'\w+'
            reg = QtCore.QRegExp(pattern)
            reg_validator = QtGui.QRegExpValidator(reg)
            editor.setValidator(reg_validator)
        return editor

    def setEditorData(self, editor, index):
        super().setEditorData(editor, index)
        editor.setText(editor.text())

    def eventFilter(self, obj, event):
        if event.type() == QtCore.QEvent.KeyPress:
            # https://stackoverflow.com/questions/25637171/qt-key-pressevent-enter
            if event.key() == QtCore.Qt.Key_Return or event.key() == QtCore.Qt.Key_Enter:
                self.parent.itemChanged.emit(self.parent.itemFromIndex(self.index), self.index.column())
        return super().eventFilter(obj, event)

    def initStyleOption(self, option, index):
        """
        grey out label column "Path" and "Image"
        """
        super().initStyleOption(option, index)
        column = self.parent.headerItem().text(index.column())
        if (column == self.parent.column_image_label) | (column == self.parent.column_path_label):
            option.palette.setBrush(QtGui.QPalette.Text, QtGui.QBrush(QtGui.QColor(100, 100, 100, 255)))


class TreeWidget(QtWidgets.QTreeWidget):
    on_combo_change = QtCore.Signal(str, list, str)

    def __init__(self):
        super(TreeWidget, self).__init__()
        self._double_clicked = False
        self.start_index = None
        self.released_index = None

        self.setAlternatingRowColors(True)

        self.selected_items = None

    def mouseDoubleClickEvent(self, event):
        event_pos = event.pos()
        self.start_index = self.indexAt(event_pos)
        self._double_clicked = True

    def mouseReleaseEvent(self, event):
        self.selected_items = self.selectedItems()

        event_pos = event.pos()
        self.released_index = self.indexAt(event_pos)

        if ((self.start_index.row() < 0 or self.start_index.column() < 0)
                and (self.released_index.row() < 0 or self.released_index.column() < 0)):
            self.selected_items = []
            self._double_clicked = False
            super(TreeWidget, self).mouseReleaseEvent(event)
            return

        if self._double_clicked:
            self._double_clicked = False
            if self.released_index.row() < 0:
                model = self.model()

                # get column
                col_point = QtCore.QPoint(event_pos.x(), 0)
                col = self.indexAt(col_point).column()

                index = model.index(self.topLevelItemCount() - 1, col)
                self.released_index = index

            self.doubleClicked.emit(self.released_index)
        super(TreeWidget, self).mouseReleaseEvent(event)

    def mousePressEvent(self, event):
        event_pos = event.pos()
        self.start_index = self.indexAt(event_pos)
        super(TreeWidget, self).mousePressEvent(event)
        self.selected_items = []

    def get_index(self):
        return [self.start_index, self.released_index]

    def mouseMoveEvent(self, event):
        event_pos = event.pos()
        current_index = self.indexAt(event_pos)

        if max(self.start_index.row(), current_index.row()) <= self.topLevelItemCount() \
           and self.topLevelItem(min(self.start_index.row(), current_index.row())):

            super().mouseMoveEvent(event)

            for row in range(min(self.start_index.row(), current_index.row()),
                             max(self.start_index.row(), current_index.row()) + 1):

                self.topLevelItem(row).setSelected(True)


class ReadManagerPanel(QtWidgets.QWidget):

    def __init__(self):
        self.nodelist = []
        self._double_clicked = False
        super(ReadManagerPanel, self).__init__()

        self.setWindowTitle('Supa Read Manager')
        self.setWindowFlags(QtCore.Qt.Window)

        self.tree = TreeWidget()
        self.tree_init()

        self.menu_bar = QtWidgets.QMenuBar(self)
        self.toolbar = QtWidgets.QToolBar()
        self.menu_toolbar_init()

        lo = QtWidgets.QVBoxLayout()
        lo.setMenuBar(self.menu_bar)
        lo.addWidget(self.toolbar)
        lo.addWidget(self.tree)
        self.setLayout(lo)

        self._range_clipboard = 1, 1

        self.refresh()

    def menu_toolbar_init(self):
        base_path = os.path.dirname(__file__)

        icon_refresh = QtGui.QIcon(get_icon(('icons.gui', 'refresh'), self))
        add_sequence = QtGui.QIcon(get_icon(('icons.gui', 'add_sequence'), self))

        menu_reload = self.menu_bar.addMenu("Reload")
        a = menu_reload.addAction('Reload selection')
        a.triggered.connect(self.reload)
        a = menu_reload.addAction('Reload all')
        a.triggered.connect(self.reload_all)

        menu_localize = self.menu_bar.addMenu("Localize")
        a = menu_localize.addAction('Update localization for selection')
        a.triggered.connect(self.localize_selected)
        a = menu_localize.addAction('Update localization for all')
        a.triggered.connect(self.localize_all)

        action_refresh = QtWidgets.QAction(icon_refresh, "Refresh", self.toolbar)
        action_refresh.triggered.connect(self.refresh)
        self.toolbar.addAction(action_refresh)

        action_addseq = QtWidgets.QAction(add_sequence, "Add Sequence", self.toolbar)
        action_addseq.triggered.connect(self.add_sequence)
        self.toolbar.addAction(action_addseq)

        self.toolbar.setFixedHeight(28)

    def tree_init(self):
        self.tree.setItemDelegate(Delegate(self.tree))
        self.tree.setSortingEnabled(True)
        self.tree.setSelectionMode(self.tree.ExtendedSelection)

        self.tree.viewport().installEventFilter(self)
        self.tree.column_name_label = 'Read Name'
        self.tree.column_first_label = 'First Frame'
        self.tree.column_last_label = 'Last Frame'
        self.tree.column_static_label = 'Static Frame'
        self.tree.column_image_label = 'Image'
        self.tree.column_path_label = 'Path'
        self.tree.setHeaderLabels((self.tree.column_name_label, 'Version', self.tree.column_first_label,
                                   self.tree.column_last_label, 'Localize policy', self.tree.column_static_label,
                                   'On Missing', self.tree.column_image_label, self.tree.column_path_label))
        self.tree.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._on_item_context_menu)
        self.tree.itemDoubleClicked.connect(self._on_dble_click)
        self.tree.itemClicked.connect(self._on_click)
        self.tree.itemChanged.connect(self._on_change)
        self.tree.on_combo_change.connect(self.update_combo)
        self.tree.itemSelectionChanged.connect(self.set_style)
        self.tree.header().setMinimumSectionSize(50)

    def closeEvent(self, e):
        global _THE_PANEL
        _THE_PANEL = None
        return super(ReadManagerPanel, self).closeEvent(e)

    def refresh(self):
        self.tree.clear()
        self.nodelist = []
        for node in nuke.allNodes("Read"):
            self.nodelist.append(node)
            self.tree.blockSignals(True)
            item = self._add_item(node)
            item.setSelected(node['selected'].value())
            if bool(node['selected'].value()):
                self.tree.selected_items = self.tree.selectedItems()
                self.set_style()
            self.tree.blockSignals(False)

    def clear(self):
        self.tree.clear()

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

        for node in nuke.selectedNodes():
            node['selected'].setValue(False)

        for node in created:
            node['selected'].setValue(True)

        nuke.zoom(-1) # fit selection

    def _add_item(self, node):
        return ReadItem(self.tree, node)

    def _edit_selected_node(self):
        items = self.tree.selectedItems()
        for item in items:
            item.edit_node()

    def _edit_item(self, item, column, content):
        header = self.tree.headerItem()
        if header.text(column) == self.tree.column_name_label:
            item.set_node_name(content)
        if header.text(column) == self.tree.column_first_label:
            item.set_first(content)
        if header.text(column) == self.tree.column_last_label:
            item.set_last(content)
        if header.text(column) == self.tree.column_static_label:
            item.set_static_frame(content)

    def _set_items_version(self, items, version):
        for item in items:
            item.set_version(version)

    def _set_item_path(self, item, path):
        item.set_path(path)

    def reload(self):
        items = self.tree.selectedItems()
        for item in items:
            item.node.knob("reload").execute()

    def reload_all(self):
        for node in self.nodelist:
            node.knob("reload").execute()

    def localize_selected(self):
        items = self.tree.selectedItems()
        for item in items:
            item.node.knob('updateLocalization').execute()

    def localize_all(self):
        for node in self.nodelist:
            node.knob('updateLocalization').execute()

    def open_path(self, item):
        path = item.get_path().replace("/", "\\")
        print(path)
        import subprocess
        subprocess.Popen( r'explorer /select, {}'.format(path))

    def set_prod_ready(self, items):
        for item in items:
            versions = item.list_versions()
            if versioning.PROD_READY in versions:
                item.set_item(versioning.PROD_READY)

    def set_hero(self, items):
        for item in items:
            versions = item.list_versions()
            if versioning.HERO in versions:
                item.set_item(versioning.HERO)

    def set_prod_ready_all(self):
        for count in range(1, self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(count)
            versions = item.list_versions()
            if versioning.PROD_READY in versions:
                item.set_item(versioning.PROD_READY)

    def set_hero_all(self):
        for count in range(1, self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(count)
            versions = item.list_versions()
            if versioning.HERO in versions:
                item.set_item(versioning.HERO)

    def set_editable(self, editable=True):
        if editable:
            self.tree.setEditTriggers(QtWidgets.QAbstractItemView.AllEditTriggers)
        else:
            self.tree.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)

    def set_style(self):
        selected_item = self.tree.selectedItems()
        for index in range(0, self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            if item in selected_item:
                default = False
            else:
                default = True
            if item.version_cmb:
                item.version_cmb.set_background(default)
            item.localize_cmb.set_background(default)
            item.missing_cmb.set_background(default)

    def update_combo(self, combo_type, items, sender_value):
        for item in items:
            if combo_type == "localize":
                item.set_localization_policy(sender_value)
                item.setSelected(True)
            if combo_type == "version":
                item.set_item(sender_value)
            if combo_type == "missing":
                item.set_on_missing_frame(sender_value)
        self.tree.selected_items = self.tree.selectedItems()

    def _on_change(self, item, column):
        header = self.tree.headerItem()
        items = self.tree.selectedItems()
        for item_inc in items:
            self._edit_item(item_inc, column, item.text(column))

    def _on_dble_click(self, item, column):
        header = self.tree.headerItem()
        if (header.text(column) == self.tree.column_first_label)\
                or (header.text(column) == self.tree.column_last_label)\
                or (header.text(column) == self.tree.column_name_label)\
                or (header.text(column) == self.tree.column_static_label):
            self._double_clicked = True
            self.set_editable(True)
            self.tree.editItem(item, column)
            self.set_editable(False)
        else:
            self.set_editable(False)

    def _on_click(self, item, column):
        item.select_node(
            clear_selection=True,
            fit_view=False,
            show_properties=False
        )

    def _on_item_context_menu(self, pos):
        items = self.tree.selectedItems()
        menu = QtWidgets.QMenu(self)
        menu.addAction(f"Change selection versions to '{versioning.PROD_READY}'", lambda il=items: self.set_prod_ready(il))
        menu.addAction(f"Change all versions to '{versioning.PROD_READY}'", self.set_prod_ready_all)
        menu.addAction(f"Change all versions to '{versioning.HERO}'", self.set_hero_all)
        menu.addSeparator()
        menu.addAction("Reload all", self.reload_all)
        menu.addAction("Reload selected", self.reload)
        menu.addSeparator()
        menu.addAction("Update localization for selection", self.localize_selected)
        menu.addAction("Update localization for all", self.localize_all)
        menu.addSeparator()
        if len(items) > 1:
            menu.addAction("Paste Range %s->%s"%self._range_clipboard, lambda il=items: self._on_past_range(il))
            menu.addAction("Set Default Range", lambda il=items: self._on_set_default_range(il))
            menu.addSeparator()
            menu.addAction("Check Frames", lambda il=items: self._on_check_items(il))
            menu.addAction("Fix Read", lambda il=items: self._on_fix_items(il))
            menu.addAction("Select", lambda il=items: self._on_seletct_items(il))
            menu.addSeparator()
        elif items:
            menu.addAction("Change Path", lambda i=items[0]: self._on_edit_item_path(i))
            menu.addAction("Open Path", lambda i=items[0]: self.open_path(i))
            menu.addSeparator()
            menu.addAction("Copy Range", lambda i=items[0]: self._on_copy_range(i))
            menu.addAction("Set Default Range", lambda il=items: self._on_set_default_range(il))
            menu.addSeparator()
            menu.addAction("Check Frames", lambda il=items: self._on_check_items(il))
            menu.addAction("Fix Read", lambda il=items: self._on_fix_items(il))
            menu.addSeparator()
        menu.addAction("Add Sequence", self.add_sequence)
        menu.addAction("Edit Nodes", self._edit_selected_node)
        menu.addAction("Refresh List", self.refresh)

        menu.popup(self.tree.viewport().mapToGlobal(pos))

    def _on_edit_item_path(self, item):
        default_path = item.get_path()
        clip = nuke.getClipname('Change Sequence', '*', default_path, multiple=False)
        if clip is None:
            return
        path, first, last = self._get_clip_path_first_last(clip)
        item.set_path(path)
        item.set_range(first, last)

    def _on_seletct_items(self, items):
        [ n['selected'].setValue(False) for n in nuke.selectedNodes() ]
        for item in items:
            item.select_node(clear_selection=False, fit_view=False, show_properties=False)
        nuke.zoom(-1)

    def _on_check_items(self, items):
        read_check.check_reads([item.node for item in items])

    def _on_fix_items(self, items):
        for item in items:
            item.fix()

    def _on_copy_range(self, item):
        self._range_clipboard = item.get_first(), item.get_last()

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
    panels.registerWidgetAsPanel(
        "__import__('smks_studio.flow.common.dcc_scripts.nuke.read_manager', {}, {}, ['read_manager']).ReadManagerPanel",
        'Supa Read Manager',
        "example.test.panel", True
    ).addToPane(pane)
