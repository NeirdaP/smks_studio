'''



'''


from ..qt import QtWidgets, QtCore

class NodeIdItem(object):
    
    def __init__(self, model, parent, node_id):
        super(NodeIdItem, self).__init__()
        self._model = model
        self._parent = parent
        self._node_id = node_id
        self._data = None
        self._filter = None
        
        self._children_loaded = False
        self._children = []
        
        self.reset()
    
    def parent(self):
        return self._parent
    
    def hasChildren(self):
        return self._node_id is None
    
    def childCount(self):
        if not self._children_loaded:
            self._load_children()
        return len(self._children)
    
    def child(self, row):
        if not self._children_loaded:
            self._load_children()
        return self._children[row]

    def label(self, column):
        if column == 0:
            return self._node_id
        return None
    
    def set_filter(self, filter):
        self._filter = filter
        self.reset()
        
    def match_filter(self, item_id):
        return not self._filter or self._filter == item_id or self._filter in item_id
    
    def _create_child(self, node_id):
        return self.__class__(self._model, self, node_id)
    
    def scene(self):
        return self._model._scene
    
    def _load_children(self):
        if self._children_loaded:
            return
                
        children_ids = self._model.get_children_ids(self._node_id)
        for child_id in children_ids:
            if self.match_filter(child_id):
                child = self._create_child(child_id)
                self._children.append(child)
                
        self._children_loaded = True
        
    def _drop_children(self):
        if not self._children_loaded:
            return
        
        my_index = self.parent() and self._model.createIndex(self.row(), 0, self) or QtCore.QModelIndex()
        self._model.beginRemoveRows(my_index, 0, len(self._children))
        self._children = []
        self._children_loaded = False
        self._model.endRemoveRows()
    
    def reset(self):
        self._drop_children()
        self._load_children()

class NodeIdsModel(QtCore.QAbstractItemModel):
    _COL_NAME = '???'
    
    def __init__(self, parent=None):
        super(NodeIdsModel, self).__init__(parent)
        self._scene = None
        self._root = None
        
    def setScene(self, scene):
        self._scene = scene
        self.reset()
    
    def reset(self):
        self.beginResetModel()
        
        self._root = NodeIdItem(self, None, {})
        
        super(NodeIdsModel, self).reset()
        self.endResetModel()

    def hasChildren(self, parent_index):
        if not parent_index.isValid():
            return True
        return parent_index.internalPointer().hasChildren()

    def get_children_ids(self, node_id):
        raise NotImplementedError

    def columnCount(self, index):
        return 1
    
    def rowCount(self, parent):
        if parent.column() > 0:
            # No rows for other columns than the first
            return 0
        
        if not parent.isValid():
            if self._root is None:
                return 0
            return self._root.childCount()

        return parent.internalPointer().childCount()

    def headerData(self, section, orientation, role):
        if orientation != QtCore.Qt.Horizontal:
            return None
        if role == QtCore.Qt.DisplayRole:
            return self._COL_NAME
        return None

    def index(self, row, column, parent):
        #if not self.hasIndex(row, column, parent):
        #    return QtCore.QModelIndex()
        
        if not parent.isValid():
            parentItem = self._root
        else:
            parentItem = parent.internalPointer()
        
        try:
            childItem = parentItem.child(row)
        except IndexError:
            return QtCore.QModelIndex()
        else:
            return self.createIndex(row, column, childItem)

    def parent(self, index):
        if not index.isValid():
            return QtCore.QModelIndex()
        
        child_item = index.internalPointer()
        parent_item = child_item.parent()
        
        if parent_item == self._root or parent_item is None:
            return QtCore.QModelIndex()

        return self.createIndex(parent_item.row(), 0, parent_item)

    def data(self, index, role):
        if not index.isValid():
            print('!' )
            return None
    
        if role == QtCore.Qt.DisplayRole:
            return index.internalPointer().label(index.column())
        return None
#    
#        if role == QtCore.Qt.EditRole:
#            return index.internalPointer().value(index.column())
#        elif role == QtCore.Qt.DisplayRole:
#            return index.internalPointer().label(index.column())
#        elif role == QtCore.Qt.ForegroundRole:
#            return index.internalPointer().color(index.column())
#        elif role == QtCore.Qt.BackgroundColorRole:
#            return index.internalPointer().bg_color(index.column())
#        elif role == QtCore.Qt.CheckStateRole:
#            return index.internalPointer().check_state(index.column())
#        elif role == QtCore.Qt.ToolTipRole:
#            return index.internalPointer().get_tooltip(index.column())
#        elif role == QtCore.Qt.DecorationRole:
#            return index.internalPointer().get_icon(index.column())
#        elif role == QtCore.Qt.FontRole:
#            italic, bold, underline = index.internalPointer().font_options(index.column())
#            return self.get_font(italic, bold, underline)
#        return None

#    def get_children_ids(self, node_id):
#        if not self._root:
#            return []
#        
#        if node_id == self._root._node_id:
#            return self._root.all_ids()

class GraphableIdModel(NodeIdsModel):

    _COL_NAME = 'All Nodes'

    def __init__(self, parent=None):
        super(GraphableIdModel, self).__init__(parent)

    def set_filter(self, filter):
        if self._root is None:
            return
        self._root.set_filter(filter)

    def get_children_ids(self, node_id):
        return self._scene.get_node_ids(node_id)


class FocusIdsModel(NodeIdsModel):

    _COL_NAME = 'Focus Nodes'
    
    def __init__(self, parent=None):
        super(FocusIdsModel, self).__init__(parent)
    
    def get_children_ids(self, node_id):
        if not node_id:
            # Children for the root item:
            return self._scene.get_focus_node_ids()
        return []
    
class GraphTree(QtWidgets.QWidget):
    
    def __init__(self, parent):
        super(GraphTree, self).__init__(parent)
        self._scene = None
    
        self.setLayout(QtWidgets.QVBoxLayout())
        
        filter_lo = QtWidgets.QHBoxLayout()
        
        self.filter_le = QtWidgets.QLineEdit(self)
        self.filter_le.returnPressed.connect(self._on_set_filter)
        filter_lo.addWidget(self.filter_le)
        
        b = QtWidgets.QToolButton(self)
        b.setText('x')
        b.clicked.connect(self._on_clear_filter)
        filter_lo.addWidget(b)
                
        self.layout().addLayout(filter_lo)
        
        self.graphable_ids_tree = QtWidgets.QTreeView(self)
        self.graphable_ids_tree.header().setStretchLastSection(False)
        self.graphable_ids_tree.header().setResizeMode(QtWidgets.QHeaderView.ResizeToContents)
        self.graphable_ids_tree.doubleClicked.connect(self._on_graphable_double_clicked)
        self.layout().addWidget(self.graphable_ids_tree)
        
        self.focus_ids_tree = QtWidgets.QTreeView(self)
        self.focus_ids_tree.header().setStretchLastSection(False)
        self.focus_ids_tree.header().setResizeMode(QtWidgets.QHeaderView.ResizeToContents)
        self.focus_ids_tree.doubleClicked.connect(self._on_graphed_double_clicked)
        self.layout().addWidget(self.focus_ids_tree)
        
        self._toggle_use_focus_butt = QtWidgets.QPushButton('Toggle All Node / Focus Nodes Only', self)
        self._toggle_use_focus_butt.clicked.connect(self._on_toggle_use_focus_ids)
        self.layout().addWidget(self._toggle_use_focus_butt)
        
    def setScene(self, scene):
        self._scene = scene
        
        model = GraphableIdModel(self)
        model.setScene(scene)
        self.graphable_ids_tree.setModel(model)
        
        model = FocusIdsModel(self)
        model.setScene(scene)
        self.focus_ids_tree.setModel(model)

        self._toggle_use_focus_butt.setText(
            scene.use_focus_ids() and 'Show All Node' or 'Show Focus Nodes'
        )

    def _on_toggle_use_focus_ids(self):
        b = not self._scene.use_focus_ids()
        self._scene.set_use_focus_ids(b)
        self.graphable_ids_tree.setEnabled(b)
        self.focus_ids_tree.setEnabled(b)
        self._toggle_use_focus_butt.setText(
            b and 'Show All Node' or 'Show Focus Nodes'
        )
        
    def _on_clear_filter(self):
        self.filter_le.setText('')
        self._on_set_filter()
        
    def _on_set_filter(self):
        filter = str(self.filter_le.text()).strip()
        self.graphable_ids_tree.model().set_filter(filter)

    def _on_graphable_double_clicked(self, index):
        node_id = index.internalPointer()._node_id
        self.add_focus_node_id(node_id)
                
    def _on_graphed_double_clicked(self, index):
        node_id = index.internalPointer()._node_id
        self.remove_focus_node_id(node_id)

    def add_focus_node_id(self, node_id):
        if self._scene is None:
            raise Exception('No scene loaded')
        self._scene.add_focus_node_id(node_id)
        
        self.focus_ids_tree.model().reset()

    def remove_focus_node_id(self, node_id):
        if self._scene is None:
            raise Exception('No scene loaded')
        self._scene.remove_focus_node_id(node_id)
        
        self.focus_ids_tree.model().reset()
