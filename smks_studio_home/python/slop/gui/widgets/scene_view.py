import re
import functools

from . import _tree_view
from ..models.tree import TreeModel, Item

from ..qt import QtWidgets, QtCore

from ..resources.icons import items # install item icons
from ..resources.icons import gui # install item icons

class SceneItem(Item):

    def _set_value(self, value):
        item_id, property_name = self.item_id.split('.',1)
        self._model.app.cmds.item.set_properties(item_id, [], **{property_name:value})

    def _query_data(self):
        return self._model.app.cmds.ctrl.scenes.get_data(self.item_id, use_entity_params=self._model.show_entity_params())

    def _query_column_labels(self):
        return self._model.app.cmds.ctrl.scenes.get_column_labels()

    def _query_children_ids(self):
        return self._model.app.cmds.ctrl.scenes.get_children_ids(self.item_id, use_entity_params=self._model.show_entity_params())

    def pix_ref(self, column):

        if column != 0:
            return super(SceneItem, self).pix_ref(column)

        if self._data is None:
            self._load()

        ent_factory_name = self._data.get('EntityFactoryName') or 'icons.items'
        kind = self._data.get('Kind')
        if kind is None:
            # Use default when not kind is set
            return ('icons.items', 'item')
        else:
            match = re.match('(.+)_V(\d+)$', kind)
            if match is not None:
                kind = match.group(1)
        return (ent_factory_name, kind)

    def get_icon(self, column):
        if column != 0:
            return None

        pix_ref = self.pix_ref(column)
        icon = self._model.get_icon(*pix_ref)

        if icon is None:
            kind = pix_ref[1]
            if kind == 'Property':
                pix_ref = ('icons.items', 'property')
            elif kind == 'Param':
                pix_ref = ('icons.items', 'param')
            elif kind is None:
                pix_ref = ('icons.items', 'item')
            else:
                pix_ref = ('icons.items', 'entity')
            icon = self._model.get_icon(*pix_ref)

        return icon

    def dropped(self, item_ids, on_row):
        self._model.app.cmds.ctrl.scenes.dropped(
            self.item_id, item_ids, on_row
        )

class SceneModel(TreeModel):

    def __init__(self, app):
        super(SceneModel, self).__init__(app, SceneItem)
        self._show_entity_params = True

    def set_show_entity_params(self, b):
        self._show_entity_params = b

    def show_entity_params(self):
        return self._show_entity_params


class SceneView(_tree_view.TreeView):

    def __init__(self, app, parent):
        super(SceneView, self).__init__(app, parent)
        self.set_view_title('[Scenes]')

        w = QtWidgets.QWidget(self)
        w.setLayout(QtWidgets.QHBoxLayout())
        w.layout().setContentsMargins(5, 2, 5, 2)
        w.layout().setSpacing(2)
        
        self._show_entity_params_cb = QtWidgets.QCheckBox(self)
        if self.tree.model() is not None:
            self._show_entity_params_cb.setChecked(self.tree.model().show_entity_params())
        self._show_entity_params_cb.setToolTip('Show Entity Params when possible')
        self._show_entity_params_cb.stateChanged.connect(self._on_show_entity_params_toggle)
        w.layout().addWidget(self._show_entity_params_cb)

        b = QtWidgets.QToolButton(w)
        b.setText('<')
        b.setToolTip('Previous')
        b.clicked.connect(self._on_prev_path)
        w.layout().addWidget(b)
        
        b = QtWidgets.QToolButton(w)
        b.setText('>')
        b.setToolTip('Next')
        b.clicked.connect(self._on_next_path)
        w.layout().addWidget(b)
        
        self._path_le = QtWidgets.QLineEdit(w)
        self._path_le.returnPressed.connect(self._on_path_edited)
        self._path_le.setMinimumWidth(150)
        w.layout().addWidget(self._path_le)
        self._add_header_widget(w)

    def _create_model(self):
        model = SceneModel(self.app)
        model.offer_font(self.font())
        model.set_resourses(self.app.plugins().resources())
        return model

    def _update_menus(self):
        self.view_menu.clear()

        selected_item_ids = self._selected_items_id()
        current_id = selected_item_ids[0] if selected_item_ids else None
        label_and_cmds = self.app.cmds.ctrl.scenes.get_actions(current_id, selected_item_ids)
        self._build_menu(self.view_menu, label_and_cmds, current_id, selected_item_ids)
        for action in self.view_menu.actions():
            if not action.icon().isNull():
                self._add_toolbar_action(action)

    def _on_show_entity_params_toggle(self, state):
        if self.tree.model() is None:
            return
        self.tree.model().set_show_entity_params(state == QtCore.Qt.Checked)

        path = self.app.cmds.item.current.get()
        self.update_all()
        self._ensure_item_current(path)
        self.ensure_current_visible(also_expand=True)

        self.app.cmds.item.current.set(path)

    def _on_prev_path(self):
        self.app.cmds.item.current.prev()

    def _on_next_path(self):
        self.app.cmds.item.current.next()

    def _on_path_edited(self):
        item_id = str(self._path_le.text()).strip()
        changed = self.app.cmds.item.current.set(item_id)
        if not changed:
            # if the path is the same, no update on item.current path
            # will be received. We need to ensure the current item
            # is in sync:
            self._ensure_item_current(item_id)
            self.ensure_current_visible(also_expand=changed)

    def _on_item_click(self, event, index):
        if index.internalPointer().check_state(index.column()) is not None:
            style = self.tree.style()

            item_option = QtWidgets.QStyleOptionViewItem()
            item_option.rect = self.tree.visualRect(index)
            rect = style.subElementRect(QtWidgets.QStyle.SE_CheckBoxIndicator, item_option, self.tree)
            if rect.contains(event.pos()):
                self.tree.model().setData(index, not bool(self.tree.model().data(index, QtCore.Qt.DisplayRole)), QtCore.Qt.EditRole)

    def _on_current_changed(self, current, previous):
        pass

    def _on_selection_changed(self, selected, deselected):
        with self.selection_lock:
            if not selected:
                self.app.cmds.item.current.set(None)
                return
            selected = [item for item in selected.indexes() if item.column() == 0]
            deselected = [item for item in deselected.indexes() if item.column() == 0]
            for index in deselected:
                if not index.isValid():
                    continue
                item = index.internalPointer()
                self.app.cmds.item.current.unset(item.item_id)
            for index in selected:
                if not index.isValid():
                    continue
                item = index.internalPointer()
                self.app.cmds.item.current.set(item.item_id, append=True)

    def copy(self, item_id):
        QtWidgets.QApplication.clipboard().setText(self.app.cmds.property.get_value(item_id, []))

    def paste(self, item_id):
        self.app.cmds.property.set_value(item_id, [], QtWidgets.QApplication.clipboard().text())

    def _create_menu(self, label_and_cmds, current_item_id, selected_item_ids, index=None):
        from .. import resources

        menu = QtWidgets.QMenu(self)
        if '.' in current_item_id:
            icon = resources.get_icon(('icons.gui', 'copy'))
            menu.addAction(icon, "Copy", functools.partial(self.copy, current_item_id))
            icon = resources.get_icon(('icons.gui', 'paste'))
            menu.addAction(icon, "Paste", functools.partial(self.paste, current_item_id))
            menu.addSeparator()
        return self._build_menu(menu, label_and_cmds, current_item_id, selected_item_ids, index)

    def _on_context_menu(self, point):
        current_index, current_item, selected_items = self._get_items(point)
        current_item_id = None
        selected_item_ids = []
        if current_item:
            current_item_id = current_item.item_id
            selected_item_ids = [ i.item_id for i in selected_items ]

        label_and_cmds = self.app.cmds.ctrl.scenes.get_actions(current_item_id, selected_item_ids)

        menu = self._create_menu(label_and_cmds, current_item_id, selected_item_ids, current_index)
        if menu is not None:
            self._show_contextual_menu(menu, point)

    def _on_double_click(self, index):
        # qt doc says index is always valid so:
        item = index.internalPointer()
        cmd = self.app.cmds.ctrl.scenes.get_double_clicked_action(item and item.item_id or None, index.row())
        if cmd is None:
            return
        self._do_cmd(cmd, item.item_id)

    def showEvent(self, event):
        self.update_all()
        return super(SceneView, self).showEvent(event)

    def receive_event(self, event):
        if not self.isVisible():
            return
        #print '### SCENE VIEW RECEIVES EVENT', event.event_type, event.data_id, event.data, 'FROM', event.source

        if event.event_type == 'RESET' and event.data_id in ('stage', 'Scene'):
            # Reset occurs when the whole content is invalidated
            # An update of item.current should follow soon.
            path = self.app.cmds.item.current.get()
            self.clear()
            if path:
                changed = self._ensure_item_current(path)
                self.ensure_current_visible(also_expand=changed)
            return

        if event.event_type == 'UPDATE':
            if event.data_id in ('stage', 'Scene'):
                path = self.app.cmds.item.current.get()
                self.update_all()
                if path:
                    changed = self._ensure_item_current(path)
                    self.ensure_current_visible(also_expand=changed)
                return

            if event.data_id == 'item.current':
                item_id = event.data['path']
                self._path_le.setText(item_id)

                changed = self._ensure_item_current(item_id)
                self.ensure_current_visible(also_expand=changed)

                # do not propagate event to items:
                return

            else:
                # let each item decide if it wants to react:
                self.tree.model().receive_event(event)

    def clear(self):
        self.tree.model().clear()

    def update_all(self):
        #print 'RESET SCENE VIEW'
        self.tree.model().reset()
        first_child = self.tree.model().index(0, 0, self.tree.rootIndex())
        if first_child.isValid():
            self.tree.setCurrentIndex(first_child)
    
        
        