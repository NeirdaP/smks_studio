'''

    A Qt model working for items using a string (using '/' as separator) or a list as item_id.

'''
from types import NoneType

from ..qt import QtCore, QtWidgets, QtGui


class Item(object):
    _DEFAULT_CHILDREN_TYPE = None
    
    def __init__(self, model, item_id, parent=None):
        super(Item, self).__init__()
        self._model = model
        self._parent = parent
        self.item_id = item_id

        self._children_loaded = False
        self._children = []
        
        self._data = None
                
        self.reset()
        
    def parent(self):
        return self._parent
    
    def label(self, column):
        if self._data is None:
            self._load()
            
        value = self._data.get(self._column_labels[column], None)
        if hasattr(value, 'to_string'):
            return value.to_string()
        if not isinstance(value, (basestring, NoneType)):
            value = repr(value)
        return value
    
    def check_state(self, column):
        if self._data is None:
            self._load()
            
        try:
            return(
                self._col_checked[column]
                and QtCore.Qt.Checked
                or QtCore.Qt.Unchecked
            )
        except KeyError:
            return None

    def value(self, column):
        if self._data is None:
            self._load()

        value = self._data.get(self._column_labels[column], None)
        return value
        
    def set_value(self, column, value):
        self._set_value(value)
    
    def color(self, column):
        if self._data is None:
            self._load()
            
        return self._fg_color or self._col_fg_colors.get(column, None)
    
    def bg_color(self, column):
        if self._data is None:
            self._load()
        return self._bg_color or self._col_bg_colors.get(column, None)
    
    def pix_ref(self, column):
        if self._data is None:
            self._load()

        return self._col_icon.get(column)
    
    def get_icon(self, column):
        pix_ref = self.pix_ref(column)
        return pix_ref and self._model.get_icon(*pix_ref) or None

    def get_tooltip(self, column):
        return self._tooltips.get(column, None)

    def font_options(self, column):
        if self._data is None:
            self._load()
            
        font_options = self._col_font.get(column, {})
        return font_options.get('italic', False), font_options.get('bold', False), font_options.get('underline', False), 
    
    def flags(self, column):
        if self._data is None:
            self._load()
            
        flags = QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsSelectable
        if self._col_editor_types.get(column, False):
            flags |= QtCore.Qt.ItemIsEditable
        if self._col_drags.get(column, False):
            flags |= QtCore.Qt.ItemIsDragEnabled
        if self._col_drops.get(column, False):
            flags |= QtCore.Qt.ItemIsDropEnabled
        if self._col_checked.get(column, None) is not None:
            flags |= QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsEditable
        return flags
    
    def get_editor_type(self, column):
        if self._data is None:
            self._load()
            
        return self._col_editor_types.get(column)
    
    def _set_value(self, value):
        '''
        Subclasses must implement this and use some Cmd to do the update
        the data associated to this item.
        '''
        raise NotImplementedError
        
    def _query_data(self):
        '''
        Must return the data needed by the item.
        Subclasses must implement this and use some Cmd to do the query
        and return the result.
        '''
        raise NotImplementedError
        
    def _query_column_labels(self):
        '''
        Must return the item column labels used by the item.
        Subclasses must implement this and use some Cmd to do the query
        and return the result.
        '''
        raise NotImplementedError
    
    def _query_children_ids(self):
        '''
        Must return an item_id for each child of this item.
        Subclasses must implement this and use some Cmd to do the query
        and return the result.
        '''
        raise NotImplementedError

    def reset(self):
        changed = False
        if self._data is not None:
            changed = True
              
        self._data = None
        self._column_labels = []

        self._fg_color = None
        self._bg_color = None
        
        self._col_editor_types = {} 
        self._col_drags = {} 
        self._col_drops = {} 
        self._col_checked = {}
        self._col_font = {}
        self._tooltips = {}

        if changed:
            index = self.parent() and self._model.createIndex(self.row(), 1, self) or QtCore.QModelIndex()
            self._model.dataChanged.emit(index, index)
        self.drop_children()
        
    def _load(self):        
        self._column_labels = self._query_column_labels()
        self._data = self._query_data()

        color = self._data.get('foreground-color', None)
        self._fg_color = color and QtGui.QColor(color) or None
        self._col_fg_colors = {}
        
        color = self._data.get('background-color', None)
        self._bg_color = color and QtGui.QColor(color) or None
        self._col_bg_colors = {}
        
        self._col_icon = {}
        self._col_editor_types = {} 
        self._col_drags = {} 
        self._col_checked = {}
        self._col_font = {}
        self._tooltips = {}
        
        for col_name, features in self._data.get('column_features', {}).items():
            try:
                column = self._column_labels.index(col_name)
            except IndexError:
                print('WARNING: column_features for unknown column:', col_name, features, self.item_id)
                continue

            try:
                icon = features['icon']
            except:
                pass
            else:
                self._col_icon[column] = icon
                
            try:
                fg_color = features['foreground-color']
            except:
                pass
            else:
                if fg_color:
                    self._col_fg_colors[column] = QtGui.QColor(fg_color)
                
            try:
                bg_color = features['background-color']
            except:
                pass
            else:
                if bg_color:
                    self._col_bg_colors[column] = QtGui.QColor(bg_color)
                
            try:
                editor = features['editor_type']
            except KeyError:
                pass
            else:
                self._col_editor_types[column] = editor
                
            try:
                drag = features['drag']
            except KeyError:
                pass
            else:
                self._col_drags[column] = drag

            try:
                drag = features['drop']
            except KeyError:
                pass
            else:
                self._col_drops[column] = drag

            try:
                checked = features['checked']
            except KeyError:
                pass
            else:
                self._col_checked[column] = checked

            try:
                bold = features['bold']
            except KeyError:
                pass
            else:
                font_options = self._col_font.get(column, {})
                font_options['bold'] = bold
                self._col_font[column] = font_options 

            try:
                bold = features['italic']
            except KeyError:
                pass
            else:
                font_options = self._col_font.get(column, {})
                font_options['italic'] = bold
                self._col_font[column] = font_options 

            try:
                underline = features['underline']
            except KeyError:
                pass
            else:
                font_options = self._col_font.get(column, {})
                font_options['underline'] = underline
                self._col_font[column] = font_options 

            try:
                tooltip = features['tooltip']
            except KeyError:
                pass
            else:
                self._tooltips[column] = tooltip

    def child(self, row):
        self.load_children()
        return self._children[row]
    
    def childCount(self):
        self.load_children()
        return len(self._children)
    
    def hasChildren(self):
        if self._data is None:
            self._load()
            
        return self._data.get('has_children', True)

    def row(self):
        if self._parent:
            return self._parent._children.index(self)
        return 0

    def load_children(self):
        if self._children_loaded:
            return
        self._load_children()
        self._children_loaded = True

    def drop_children(self):
        if not self._children_loaded:
            return
        
        my_index = self.parent() and self._model.createIndex(self.row(), 0, self) or QtCore.QModelIndex()
        self._model.beginRemoveRows(my_index, 0, len(self._children))
        self._children = []
        self._children_loaded = False
        self._model.endRemoveRows()
        
    def _load_children(self):
        self._children = [
            (self._DEFAULT_CHILDREN_TYPE or self.__class__)(self._model, item_id, self)
            for item_id in self._query_children_ids()
        ]
        
    def find_or_add_item(self, item_id):
        #print '>-----+++++>', self.item_id, item_id
        if item_id == self.item_id:
            #print '     +++++> FOUND'
            return self, (self.parent() and self._model.createIndex(self.row(), 0, self)) or QtCore.QModelIndex()
        
        if self.item_id:
            if isinstance(item_id, basestring) and not (
                item_id.startswith(self.item_id+'/')
                or
                item_id.startswith(self.item_id+'.')
            ):
                return None, None
            elif isinstance(item_id, tuple):
                for me, him in zip(self.item_id, item_id):
                    if me != him:
                        #print '     +++++> NOT UNDER ME'
                        return None, None
        
        self.load_children()
        
        for c in self._children:
            #print '     +++++> Test Child', c.item_id
            item, index = c.find_or_add_item(item_id)
            if item:
                #print '     +++++> FOUND IN CHILD'
                return item, index
        
        #print '     +++++> NOT FOUND BUT UNDER ME: creating it', self.item_id, item_id
        if isinstance(item_id, basestring):
            if '/' in item_id:
                if item_id[len(self.item_id)] == '.':
                    next_id = item_id
                else:
                    next_id = ''
                    if self.item_id:
                        next_id = self.item_id + '/'
                    next_id = next_id + item_id[len(self.item_id):].lstrip('/').split('/', 1)[0]
            else:
                next_id = item_id
        else:
            if self.item_id and len(item_id) > len(self.item_id):
                next_id = item_id[:len(self.item_id)+1]
            else:
                # NOT UNDER ME?!?
                return None, None
                next_id = item_id[:]
            #print '     +++++> CHILD TO CREATE', next_id
        
        c = self._create_new_child(next_id)
        return c.find_or_add_item(item_id)

    def _create_new_child(self, item_id):
        #print '+++', item_id
        my_index = self.parent() and self._model.createIndex(self.row(), 0, self) or QtCore.QModelIndex()
        
        child = (self._DEFAULT_CHILDREN_TYPE or self.__class__)(self._model, item_id, self)
        child_ids = [ i.item_id for i in self._children ]
        child_ids.append(item_id)
        child_ids.sort()
        child_index = child_ids.index(item_id)

        # I thought I would need to use child_index and child_index+1 here but it raise
        # and this work o_O
        # That good enough for me... meh...
        self._model.beginInsertRows(my_index, len(self._children), len(self._children)+1)
        self._children.insert(child_index, child)
        self._model.endInsertRows()

        return child
    
    def dropped(self, item_ids, on_row):
        raise NotImplementedError
    
    def receive_event(self, event):
        if event.data_id == self.item_id:
            print('#-- RESET TREE ITEM', self.item_id)
            self.reset()
            return False # stop propagating event

        for c in self._children:
            if not c.receive_event(event):
                return False # stop propagating event
        return True # keep propagating event
    
class TreeModel(QtCore.QAbstractItemModel):
    _ICON_CACHE = {} # pix cache (shared with all subclasses instances!)
    
    def __init__(self, app, root_item_type):
        super(TreeModel, self).__init__()
        
        self.app = app
        
        self._resources = None
        self._root_item_type = root_item_type
        self._root = None
    
        self._font_base = None
        self._font_cache = {}
        
    def set_resourses(self, resources):
        self._resources = resources
                        
    def columnCount(self, parent=None):
        if self._root is not None:
            return len(self._column_labels)
        else:
            return 0
                
    def root(self):
        return self._root
    
    def clear(self):
        try:
            # Valid in Qt4
            QtWidgets.QHeader.setResizeMode # <- to test qt4 and raise early
            self._root = self._root_item_type(self, None, None)
            self._column_labels = []
            self.headerDataChanged.emit(QtCore.Qt.Horizontal, 0, len(self._root._column_labels))
            super(TreeModel, self).reset()
        except:
            # Needed in Qt5
            self.beginResetModel()
            self._root = self._root_item_type(self, None, None)
            self._column_labels = []
            self.endResetModel()
            #self.headerDataChanged.emit(QtCore.Qt.Horizontal, 0, len(self._root._column_labels))

    def reset(self):
        try:
            # Valid in Qt4
            QtWidgets.QHeader.setResizeMode # <- to test qt4 and raise early
            if self._root is None:
                self._root = self._root_item_type(self, None, None)
            else:
                self._root.reset()
                self._root._load() # needed to have the column labels
                
            self._column_labels = self._root._column_labels
            self.headerDataChanged.emit(QtCore.Qt.Horizontal, 0, len(self._root._column_labels))
            super(TreeModel, self).reset()
        except:
            self.beginResetModel()
            if self._root is None:
                self._root = self._root_item_type(self, None, None)
            else:
                self._root.reset()
                self._root._load() # needed to have the column labels
                
            self._column_labels = self._root._column_labels
            #self.headerDataChanged.emit(QtCore.Qt.Horizontal, 0, len(self._root._column_labels))
            #super(TreeModel, self).reset()
            self.endResetModel()

    def mimeTypes(self):
        return ['slop/item_ids']
    
    def mimeData(self, indexes):
        mime_data = QtCore.QMimeData()
        item_ids = []
        for index in indexes:
            if not index.isValid():
                continue
            item_ids.append(index.internalPointer().item_id)
        mime_data.setData('slop/item_ids', repr(item_ids))
        return mime_data
    
    def dropMimeData(self, mime_data, action, row, col, parent_index):
        item_ids = eval(str(mime_data.data('slop/item_ids')))
        item = parent_index.internalPointer() or self.root()
        item.dropped(item_ids, row)
        return False # let the ctrl do the job and trigger updates.
    
    def data(self, index, role):
        if not index.isValid():
            return None

        if role == QtCore.Qt.EditRole:
            return index.internalPointer().value(index.column())
        elif role == QtCore.Qt.DisplayRole:
            return index.internalPointer().label(index.column())
        elif role == QtCore.Qt.ForegroundRole:
            return index.internalPointer().color(index.column())
        elif role == QtCore.Qt.BackgroundColorRole:
            return index.internalPointer().bg_color(index.column())
        elif role == QtCore.Qt.CheckStateRole:
            return index.internalPointer().check_state(index.column())
        elif role == QtCore.Qt.ToolTipRole:
            return index.internalPointer().get_tooltip(index.column())
        elif role == QtCore.Qt.DecorationRole:
            return index.internalPointer().get_icon(index.column())
        elif role == QtCore.Qt.FontRole:
            italic, bold, underline = index.internalPointer().font_options(index.column())
            return self.get_font(italic, bold, underline)
        return None
    
    def setData(self, index, value, role):
        if role != QtCore.Qt.EditRole:
            return False
        index.internalPointer().set_value(index.column(), value)
        # The update should be triggered by an Event (if needed)
        # so we dont emit dataChanged...
        return False
    
    def offer_font(self, font):
        if self._font_base is None:
            self._font_base = font
        
    def get_font(self, italic=False, bold=False, underline=False):
        k = (italic, bold, underline)
        try:
            return self._font_cache[k]
        except KeyError:
            font = QtGui.QFont(self._font_base)
            font.setItalic(italic)
            font.setBold(bold)
            font.setUnderline(underline)
            self._font_cache[k] = font
            return font
        
    def get_icon(self, *pix_ref):
        if self._resources is None:
            return None
        
        icon = None
        try:
            icon = self.__class__._ICON_CACHE[pix_ref]
            try:
                if icon:
                    pass
            except RuntimeError:
                # this happens with PySide 1.0.0
                del self.__class__._ICON_CACHE[pix_ref]
                raise
        except:
            try:
                icon = self._resources.get_icon(pix_ref)
            except self._resources.NotFoundError:
                icon = None
            self.__class__._ICON_CACHE[pix_ref] = icon
            
        return icon
            
    def flags(self, index):
        if not index.isValid():
            if index.column() == -1:
                return self._root.flags(0)
            return QtCore.Qt.NoItemFlags
        return index.internalPointer().flags(index.column())
    
    def column_name(self, column):
        if self._root is not None:
            try:
                return self._root._column_labels[column]
            except IndexError:
                return None
            except TypeError:
                return '!?! bad column names'
        else:
            return None
        
    def headerData(self, section, orientation, role):
        if orientation != QtCore.Qt.Horizontal:
            return None
        if role == QtCore.Qt.DisplayRole:
            return self.column_name(section)
        return None
    
    def index(self, row, column, parent):
        #if not self.hasIndex(row, column, parent):
        #    return QtCore.QModelIndex()
        
        if not parent.isValid():
            parentItem = self._root
        else:
            parentItem = parent.internalPointer()
        
        childItem = parentItem.child(row)
        if childItem:
            return self.createIndex(row, column, childItem)
        else:
            return QtCore.QModelIndex()
    
    def parent(self, index):
        if not index.isValid():
            return QtCore.QModelIndex()
        
        child_item = index.internalPointer()
        parent_item = child_item.parent()

        if parent_item is None:
            return QtCore.QModelIndex()

        return self.createIndex(parent_item.row(), 0, parent_item)
        
    def hasChildren(self, parent_index):
        if not parent_index.isValid():
            return True
        return parent_index.internalPointer().hasChildren()
        
    def rowCount(self, parent):
        if parent.column() > 0:
            # No rows for other columns than the first
            return 0
        
        if not parent.isValid():
            if self._root is None:
                return 0
            return self._root.childCount()

        return parent.internalPointer().childCount()

    def index_from_item_id(self, item_id):
        '''
        Returns the index of the item with the given
        item_id or None if such item was not found in
        the model.
        ''' 
        if self._root is None:
            return None
        item, index = self._root.find_or_add_item(item_id)
        return index
    
    def receive_event(self, event):
        if self._root is None:
            return
        self._root.receive_event(event)
        
    