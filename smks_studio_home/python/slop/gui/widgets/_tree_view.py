
from ...app.view import ViewMixin

from ..qt import QtCore, QtGui, QtWidgets

from . import item_delegate    
from . import input_dialog


class TreeViewEventFilter(QtCore.QObject):
    def __init__(self, view):
        super(TreeViewEventFilter, self).__init__(view)
        self.view = view
        self._keys = {}
        
    def eventFilter(self, tree_view, event):
        from qtpy import QtGui

        if event.type() == event.KeyPress:
            key = event.text()
            if not key:
                key = QtGui.QKeySequence(event.key()).toString(QtGui.QKeySequence.NativeText)
            if key == 'f':
                self.view.ensure_current_visible(also_expand=True)
                return True
            if key in self._keys:
                self._keys[key]()
                return True
        return super(TreeViewEventFilter, self).eventFilter(tree_view, event)
    
    def clear_commands(self):
        self._keys.clear()
        
    def set_command(self, key, callback):
        self._keys[key] = callback


def expand_recursively(tree, node_index, expand=True):
    for row in range(tree.model().rowCount(node_index)):
        child = node_index.child(row, 0)
        tree.setExpanded(child, expand)
        expand_recursively(tree, child, expand)


class DNDTree(QtWidgets.QTreeView):

    itemClicked = QtCore.Signal(QtGui.QMouseEvent, QtCore.QModelIndex)
    
    def __init__(self, view):
        super(DNDTree, self).__init__(view)
        self.view = view
        self.setDragEnabled(False)
        self.setDragDropMode(self.NoDragDrop)
        self.shift_modifier = False
        self.expanded[QtCore.QModelIndex].connect(self.handle_expanded)

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.MidButton:
            self.setDragEnabled(True)
            self.setDragDropMode(self.DragDrop)
        self.shift_modifier = QtCore.Qt.ShiftModifier & event.modifiers()
        return super(DNDTree, self).mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            if self.dragEnabled():
                self.setDragEnabled(False)
                self.setDragDropMode(self.NoDragDrop)
            else:
                index = self.indexAt(event.pos())
                if index.isValid() and index.internalPointer():
                    self.itemClicked.emit(event, index)
        self.shift_modifier = False
        return super(DNDTree, self).mouseReleaseEvent(event)

    def dropEvent(self, event):
        # mouseReleaseEvent is not fired when the release creates a drop event
        # we have to disabled drag and drop here:
        self.setDragEnabled(False)
        self.setDragDropMode(self.NoDragDrop)
        return super(DNDTree, self).dropEvent(event)

    def handle_expanded(self, index):
        if self.shift_modifier:
            self.shift_modifier = False
            expand_recursively(self, index, self.isExpanded(index))


class TreeView(QtWidgets.QWidget, ViewMixin):

    class EventLock(object):

        def __init__(self):
            self._locked = False

        def locked(self):
            return self._locked

        def __enter__(self):
            self._locked = True

        def __exit__(self, *args):
            self._locked = False

    def __init__(self, app, parent):
        QtWidgets.QWidget.__init__(self, parent)
        ViewMixin.__init__(self, app)

        # Menu
        self.menubar = QtWidgets.QMenuBar(self)
        self.view_menu = self.menubar.addMenu(self.view_title())
        self.menubar.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Maximum)

        # Tools
        self._header_tools = {}
        self._header_tools_layout = QtWidgets.QHBoxLayout()

                
        # Tree
        self.tree = DNDTree(self)
        self.tree.setSelectionMode(self.tree.ExtendedSelection)
        self.tree.header().setStretchLastSection(False) # makes annoying horizontal scroll
        self.tree.setAutoScroll(False)

        self.tree.doubleClicked.connect(self._on_double_click)
        self.tree.itemClicked.connect(self._on_item_click)
        self.tree.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._on_context_menu)

        model = self._create_model()
        self.tree.setModel(model)

        selection_model = QtCore.QItemSelectionModel(model)
        selection_model.currentChanged.connect(self._on_current_changed)
        selection_model.selectionChanged.connect(self._on_selection_changed)
        self.tree.setSelectionModel(selection_model)

        self._event_filter = TreeViewEventFilter(self)
        self.tree.installEventFilter(self._event_filter)

        # Layout
        lo = QtWidgets.QVBoxLayout()
        lo.setContentsMargins(0,0,0,0)
        lo.setSpacing(0)
        self.setLayout(lo)

        self._header_widget_layout = QtWidgets.QHBoxLayout()
        hlo = QtWidgets.QHBoxLayout()
        hlo.addWidget(self.menubar)
        hlo.addLayout(self._header_widget_layout, 100)
        space_item = QtWidgets.QSpacerItem(30, 30, QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
        hlo.addSpacerItem(space_item)
        hlo.addLayout(self._header_tools_layout)

        self._toolbar_widget = QtWidgets.QToolBar()
        self._toolbar_widget.setVisible(False)

        lo.addLayout(hlo)
        lo.addWidget(self._toolbar_widget)
        lo.addWidget(self.tree)

        self._update_menus()

        self.delegate = item_delegate.ItemDelegate(self.app, self)
        self.tree.setItemDelegate(self.delegate)

        self.selection_lock = self.EventLock()
        self.tree.expanded.connect(self.fit_column_size_to_item)

    def die(self):
        super(TreeView, self).die()
        self.path_view.die()
    
    def toggle_menubar(self, b=None):
        if b is None:
            b = not self.menubar.visible()
        self.menubar.setVisible(b)
         
    def add_header_tool(self, tool_id, label, tooltip, f):
        def pyside_and_pyqt_handler(checked=None, f=f):
            f()
        b = QtWidgets.QToolButton(self)
        self._header_tools[tool_id] = b
        b.setText(label)
        b.clicked.connect(pyside_and_pyqt_handler)
        b.setToolTip(tooltip)
        self._header_tools_layout.addWidget(b)
        return b
    
    def remove_header_tool(self, tool_id):
        self._header_tools[tool_id].deleteLater()
    
    def _add_header_widget(self, w):
        self._header_widget_layout.addWidget(w)

    def _add_toolbar_action(self, action):
        self._toolbar_widget.addAction(action)
        self._toolbar_widget.setVisible(True)

    def set_view_title(self, title):
        super(TreeView, self).set_view_title(title)
        self.view_menu.setTitle(self.view_title())
        
    def _update_menus(self):
        raise NotImplementedError

    def expand_branch(self, index):
        self.tree.setExpanded(index, True)
        for row in range(self.tree.model().rowCount(index)):
            c_index = self.tree.model().index(row, 0, index)
            self.expand_branch(c_index)

    def collapse_branch(self, index):
        for row in range(len(index.internalPointer()._children)):  # be sure to not load children
            c_index = self.tree.model().index(row, 0, index)
            self.collapse_branch(c_index)
        self.tree.setExpanded(index, False)

    def fit_column_size_to_item(self, index):
        size = self.tree.sizeHintForIndex(index)
        rect = self.tree.visualRect(index)
        rect.setSize(size)
        right = rect.right()
        for row in range(self.tree.model().rowCount(index)):
            c_index = self.tree.model().index(row, 0, index)
            size = self.tree.sizeHintForIndex(c_index)
            rect = self.tree.visualRect(c_index)
            rect.setSize(size)
            right = max(right, rect.right())
        if self.tree.columnWidth(0) <= right:
            self.tree.resizeColumnToContents(0)

    def ensure_current_visible(self, also_expand=False):
        index = self.tree.currentIndex()
        self.tree.scrollTo(
            index,
            self.tree.EnsureVisible
        )
        if also_expand:
            self.tree.setExpanded(index, True)
        self.fit_column_size_to_item(index)

    def _ensure_item_current(self, item_id):
        if self.selection_lock.locked():
            return False
        selection_model = self.tree.selectionModel()
        model = self.tree.model()
        
        ci = selection_model.currentIndex()
        if not ci.isValid():
            old_current_item_id = None
        else:
            old_current_item_id = ci.internalPointer().item_id
        if old_current_item_id == item_id:
            return False  # We did not change the current item
        
        # Requesting the index for the item_id will create the
        # item in the model if it does not exists yet:
        if item_id:
            new_current_index = model.index_from_item_id(item_id)
            if new_current_index is None:
                raise Exception('This happens to much... DEAL WITH IT!!!')
            selection_model.setCurrentIndex(
                new_current_index,
                selection_model.ClearAndSelect | selection_model.Rows
            )
        # self.tree.resizeColumnToContents(0)
        return True  # We updated the current item
    
    def _on_current_changed(self, current, previous):
        raise NotImplementedError
    
    def _on_selection_changed(self, selected, deselected):
        raise NotImplementedError
     
    def _on_double_click(self, index):
        raise NotImplementedError

    def _on_item_click(self, event, index):
        pass
    
    def _get_items(self, point):
        '''
        Return a 3d tuple: (pointed_index, current_item, selected_items)
        If the point does not hit an item, returns (index, None, [])
        
        ''' 
        index = self.tree.indexAt(point)
        item = index.internalPointer()
        if item is None:
            return index, None, []

        current_item = self.tree.selectionModel().currentIndex().internalPointer()
        selected_items = [ i.internalPointer() for i in self.tree.selectionModel().selectedIndexes() if i.column()==0 ]
        try:
            selected_items[1]
        except IndexError:
            selected_items = []
            
        return index, current_item, selected_items

    def _selected_items_id(self):
        selected_items = [i.internalPointer() for i in self.tree.selectionModel().selectedIndexes() if i.column() == 0]
        selected_item_ids = [i.item_id for i in selected_items]
        return selected_item_ids

    def _create_menu(self, label_and_cmds, current_item_id, selected_item_ids, index=None):
        return self._build_menu(QtWidgets.QMenu(self), label_and_cmds, current_item_id, selected_item_ids, index)
    
    def _build_menu(self, menu, label_and_cmds, current_item_id, selected_item_ids, index=None):
        from .. import resources

        if index is not None and index.isValid() and index.column() == 0:
            if self.tree.model().hasChildren(index):
                if self.tree.isExpanded(index):
                    menu.addAction('Collapse Branch', lambda index=index:self.collapse_branch(index))
                else:
                    menu.addAction('Expand Branch', lambda index=index:self.expand_branch(index))
                menu.addSeparator()
        
        elif not label_and_cmds:
            return None
        
        for label, cmd in label_and_cmds:
            if label is None:
                menu.addSeparator()
            elif isinstance(label, dict):
                for name in sorted(label.keys()):
                    values = label[name]
                    sub_menu = menu.addMenu(name or '') # in case it's None...
                    for value in values:
                        sub_label = value or repr(value)
                        sub_label = sub_label.replace('_', ' ').title()
                        sub_menu.addAction(
                            sub_label, # in case it's None...
                            lambda cmd=cmd, current_item_id=current_item_id, selected_item_ids=selected_item_ids, name=name, value=value: self._do_cmd(cmd, current_item_id, selected_item_ids, name, value)
                        )
            elif isinstance(cmd, (tuple,list)):
                # Sub Menu
                sub_menu = self._create_menu(cmd, current_item_id, selected_item_ids, index=None)
                sub_menu.setTitle(label)
                menu.addMenu(sub_menu)
            else:
                icon = label.lower().replace(' ', '_').replace('.', '')
                try:
                    icon = resources.get('icons.gui', icon)
                except resources.NotFoundError:
                    menu.addAction(label, lambda cmd=cmd, current_item_id=current_item_id, selected_item_ids=selected_item_ids: self._do_cmd(cmd, current_item_id, selected_item_ids))
                else:
                    menu.addAction(QtGui.QIcon(icon), label,
                                   lambda cmd=cmd, current_item_id=current_item_id, selected_item_ids=selected_item_ids: self._do_cmd(cmd, current_item_id, selected_item_ids))
        return menu
    
    def _show_contextual_menu(self, menu, point):
        menu.exec_(self.tree.viewport().mapToGlobal(point))
        menu.deleteLater()

    def _on_context_menu(self, point):
        raise NotImplementedError

    def _do_cmd(self, cmd_caller, *args, **kwargs):
        cmd_caller(*args, **kwargs)
        
    def _do_action(self, item_id, callback, *more_args):
        input_request = callback(self.channel(), item_id, None, *more_args)
        channel = self.channel()
        while input_request is not None:
            dialog = input_dialog.InputDialog(self.app, self, input_request)
            dialog.exec_()
            inputs = dialog.get_inputs()
            dialog.deleteLater()
            input_request = callback(channel, item_id, inputs, *more_args)
    
    def _do_shortcut(self, callback):
        input_request = callback(self.channel())
        while input_request is not None:
            dialog = input_dialog.InputDialog(self.app, self, input_request)
            dialog.exec_()
            inputs = dialog.get_inputs()
            dialog.deleteLater()
            input_request = callback(self.channel(), inputs)

    def add_key_handler(self, key, callback):
        self._event_filter.set_command(key, callback)
