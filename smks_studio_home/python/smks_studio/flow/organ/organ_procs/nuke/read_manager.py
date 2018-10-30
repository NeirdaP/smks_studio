'''

import smks_studio.flow.organ.organ_procs.nuke.read_manager
reload(smks_studio.flow.organ.organ_procs.nuke.read_manager)


''' 
import os
import re
try:
    import nuke
except ImportError:
    pass # not executed in nuke
from qtpy import QtGui, QtCore, QtWidgets

from . import read_check

_THE_PANEL = None


class ReadItem(QtWidgets.QTreeWidgetItem):
    
    def __init__(self, parent, node):
        self.node = node
        super(ReadItem, self).__init__(parent)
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
        return [ str(v) for v in [
            self.node_name(), 
            self.image_name(), 
            self.version(), 
            self.first(), 
            self.last(), 
            self.dirname(),
        ] ]
    
    def refresh(self):
        for col, text in enumerate(self.labels()):
            self.setText(col, text)
            
    def node_name(self):
        return self.node.name()
    
    def path(self):
        return self.node['file'].value().replace('\\', '/')
    
    def set_path(self, path):
        self.node['file'].setValue(path)
        self.refresh()
        
    def dirname(self):
        return os.path.dirname(self.path())
        
    def image_name(self):
        return os.path.basename(self.path())
    
    def first(self):
        return self.node['first'].value()
    
    def last(self):
        return self.node['last'].value()
    
    def set_range(self, first, last):
        self.node['first'].setValue(first)
        self.node['last'].setValue(last)
        self.refresh()
        
    def version(self):
        path = self.path()
        if '=' in path:
            return path.split('=')[0].rsplit('/', 1)[-1]
        return '' 
    
    def list_versions_paths(self):
        path = self.path()
        if '=' not in path:
            return []
        a, b = path.split('=')
        parent, version = a.rsplit('/', 1)
        base, sub_path = b.split('/', 1)
        ret = []
        for name in os.listdir(parent):
            if name.endswith('='+base):
                v = name.split('=',1)[0]
                if v == version:
                    v = '['+v+']'
                ret.append((v, parent+'/'+name+(sub_path and '/'+sub_path or '')))
        return ret
    
    def set_version(self, version):
        path = self.path()
        if '=' not in path:
            return
        a, b = path.split('=')
        a = a.rsplit('/', 1)[0]
        new_path = a+'/'+version+'='+b
        print('--->')
        print(path)
        print(new_path)
        self.set_path(new_path)
        
    def select_node(self, clear_selection=True, fit_view=True, show_properties=True):
        if clear_selection:
            [ n['selected'].setValue(False) for n in nuke.selectedNodes() ]
        self.node['selected'].setValue(True)
        if fit_view:
            nuke.zoom(1, [self.node.xpos(), self.node.ypos()])
        if show_properties:
            nuke.show(self.node)
    
    def auto_rename(self):
        name = self.image_name().rsplit('.', 2)[0]
        for c in '-[]/=.%#':
            name = name.replace(c, '_')
        self.node.setName(name)
        self.refresh()
        return self.node.name()
    
    def shorten_name(self, remove_prefix):
        print('shorten', self.node.name(), remove_prefix)
        self.node.setName(self.node.name()[len(remove_prefix):])
        self.refresh()
    
    def duplicate(self):
        new_node = nuke.createNode(
            self.node.Class(), 
            self.node.writeKnobs(nuke.WRITE_NON_DEFAULT_ONLY | nuke.TO_SCRIPT), 
            inpanel=False
        )
        new_node.setName(self.node.name())
        new_node.setXpos(self.node.xpos() + self.node.screenWidth()*1.5)
        new_node.setYpos(self.node.ypos())
        self.node['selected'].setValue(False)
        new_node['selected'].setValue(True)
        return new_node
    
    def fix(self):
        path = self.path()
        if '/WORK/' in path:
            print('Fixing /WORK/ path for '+self.node.name())
            path = path.replace('/WORK/', '/SYSTEM/RVS/REPO/')
            self.set_path(path)
        elif '/_WORK_/' in path:
            print('Fixing /_WORK_/ path for '+self.node.name())
            path = path.replace('/_WORK_/', '/System/Admin/Repository/')
            self.set_path(path)
            
class ReadManagerPanel(QtWidgets.QWidget):
    
    def __init__(self):
        super(ReadManagerPanel, self).__init__()

        self.setWindowTitle('Supa Read Manager')
        
        self.tree = QtWidgets.QTreeWidget(self)
        self.tree.setSortingEnabled(True)
        self.tree.setSelectionMode(self.tree.ExtendedSelection)
        self.tree.setHeaderLabels(('Read Name', 'Image', 'Version', 'First', 'Last', 'Path'))
        self.tree.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._on_item_context_menu)
        self.tree.itemDoubleClicked.connect(self._on_dble_click)
        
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
    
    def _on_dble_click(self, item, column):
        if 1 or column == 0: # node name
            item.select_node()
    
    def _on_item_context_menu(self, pos):
        items = self.tree.selectedItems()
        m = QtWidgets.QMenu(self)
        if len(items)>1:
            m.addAction('Set Version...', lambda il=items: self._on_change_items_version(il))
            m.addAction('Paste Range %s->%s'%self._range_clipboard, lambda il=items: self._on_past_range(il))
            m.addAction('Set Default Range', lambda il=items: self._on_set_default_range(il))
            m.addAction('Duplicate', lambda il=items: self._on_duplicate_items(il))
            m.addAction('Auto Rename', lambda il=items: self._on_auto_rename(il))
            m.addSeparator()
            m.addAction('Check Frames', lambda il=items: self._on_check_items(il))
            m.addAction('Fix Read', lambda il=items: self._on_fix_items(il))
            m.addAction('Select', lambda il=items: self._on_seletct_items(il))
            m.addSeparator()
        elif items:
            m.addAction('Change Path', lambda i=items[0]: self._on_edit_item_path(i))
            m.addSeparator()
            for (version, path) in items[0].list_versions_paths():
                a = m.addAction(version)
                a.triggered.connect(lambda b, i=items[0], p=path: self._set_item_path(i, p))
            m.addSeparator()
            m.addAction('Copy Range', lambda i=items[0]: self._on_copy_range(i))
            m.addAction('Set Default Range', lambda il=items: self._on_set_default_range(il))
            m.addAction('Duplicate', lambda i=items[0]: self._on_duplicate_item(i))
            m.addAction('Auto Rename', lambda il=items: self._on_auto_rename(il))
            m.addSeparator()
            m.addAction('Check Frames', lambda il=items: self._on_check_items(il))
            m.addAction('Fix Read', lambda il=items: self._on_fix_items(il))
            m.addSeparator()
        m.addAction('Add Sequence', self.add_sequence)
        m.addAction('Refresh List', self.refresh)

        m.popup(self.tree.viewport().mapToGlobal(pos))

    def refresh(self):
        self.tree.clear()
        for node in [ n for n in nuke.allNodes() if n.Class() == 'Read' ]:
            item = self._add_item(node)
            item.setSelected(node['selected'].value())
            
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
            
    def _on_duplicate_item(self, item):
        new_node = item.duplicate()
        new_item = self._add_item(new_node)
        new_item.select_node(clear_selection=False, fit_view=False, show_properties=False)
        
        item.setSelected(item.node['selected'].value())
        new_item.setSelected(new_item.node['selected'].value())
        
    def _on_duplicate_items(self, items):
        self.tree.selectionModel().clearSelection()
        [ node['selected'].setValue(False) for node in nuke.selectedNodes() ]
        for item in items:
            self._on_duplicate_item(item)
        nuke.zoom(-1)
        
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
    
    def _on_auto_rename(self, items):
        names = []
        for item in items:
            names.append(item.auto_rename())
        commun = os.path.commonprefix(names)
        commun = commun.rsplit('_', 1)[0]+'_'
        for item in items:
            item.shorten_name(commun)
    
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
            
def _create_panel(parent):
    print('Creating Read Manager Panel')
    
    w = ReadManagerPanel()
    return w
    
def show_panel():
    import logging

    global _THE_PANEL
    
    if _THE_PANEL is None:
        _THE_PANEL = _create_panel(QtWidgets.QApplication.activeWindow())

    _THE_PANEL.show()
    _THE_PANEL.raise_()
    