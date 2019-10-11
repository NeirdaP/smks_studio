'''
 
 
 
'''

from . import _tree_view 
from ..models.tree import TreeModel, Item, QtWidgets, QtGui

from ..resources.icons import opinions # install opinion icons

class OpinionItem(Item):
    def __init__(self, model, item_id, parent=None):
        super(OpinionItem, self).__init__(model, item_id, parent=parent)
        
        self._has_h = True
        self._h1 = False
        self._h2 = False
        
        
    def _query_data(self):
        return self._model.app.cmds.ctrl.opinions.get_data(self.item_id, one_liner=self._model.one_liner_details())
        
    def _query_column_labels(self):
        return self._model.app.cmds.ctrl.opinions.get_column_labels()

    def _query_children_ids(self):
        return self._model.app.cmds.ctrl.opinions.get_children_ids(self.item_id)

    def dropped(self, item_ids, on_row):
        self._model.app.cmds.ctrl.opinions.dropped(self.item_id, item_ids, on_row)

    def apply_highlights(self, h1, h2):        
        self._has_h = False
        self._h1 = False
        self._h2 = False

        if self.item_id in h1:
            self._h1 = True
            if self._parent:
                self._parent._has_h = True
        elif self.item_id in h2:
            self._h2 = True
            if self._parent:
                self._parent._has_h = True

        self.load_children()
        for c in self._children:
            c.apply_highlights(h1, h2)
        
        if self._has_h and self._parent:
            self._parent._has_h = True

    def pix_ref(self, column):
        if column != 0:
            return super(OpinionItem, self).pix_ref(column)

        if column:
            return super(OpinionItem, self).pix_ref(column)
        
        if self._data is None:
            self._load()
        
        if self._h1:
            return ('icons.opinions', 'opinion-on')
        if self._h2:
            return ('icons.opinions', 'opinion-branch')
        if self._has_h:
            return ('icons.opinions', 'opinion-follow')
    
        return ('icons.opinions', 'opinion')
    
class OpinionModel(TreeModel):
    
    def __init__(self, app):
        super(OpinionModel, self).__init__(app, OpinionItem)

        self._one_liner_details = True
        
        # Default colors, should not be used...
        self._h1_color = QtGui.QColor('#CCCCFF') #@UndefinedVariable
        self._h2_color = QtGui.QColor('#EEEEFF') #@UndefinedVariable

    def one_liner_details(self):
        return self._one_liner_details
    
    def set_one_liner_details(self, b):
        self._one_liner_details = b

    def set_highlight_colors(self, h1, h2, h3):
        self._h1_color = h1
        self._h2_color = h2
        self._h3_color = h3
        
    def update_highlights(self, item_id=None):
        if not item_id:
            highlighted_1_item_ids = []
            highlighted_2_item_ids = []
        else:
            highlighted_1_item_ids = self.app.cmds.ctrl.opinions.get_item_opinions(
                item_id
            )
            highlighted_2_item_ids = self.app.cmds.ctrl.opinions.get_branch_opinions(
                item_id
            )

        self._root.apply_highlights(
            highlighted_1_item_ids, highlighted_2_item_ids
        )
        
class OpinionView(_tree_view.TreeView):
    
    def __init__(self, app, parent):        
        self._show_expanded = False
        super(OpinionView, self).__init__(app, parent)
        
    def _update_menus(self):
        self.set_view_title('[Opinions]')
        self.view_menu.clear()
        
        action = self.view_menu.addAction('One Line Details')
        action.setCheckable(True)
        if self.tree.model():
            action.setChecked(self.tree.model().one_liner_details())
        else:
            action.setChecked(True)
        action.toggled.connect(self._on_toggle_one_liner_details)
    
        action = self.view_menu.addAction('Show Expanded')
        action.setCheckable(True)
        action.setChecked(self._show_expanded)
        action.toggled.connect(self._on_toggle_show_expanded)
        
        label_and_cmds = self.app.cmds.ctrl.opinions.get_actions(None, [])
        menu = self._create_menu(label_and_cmds, None, [])
        a = self.view_menu.addMenu(menu)
        a.setText('Actions')
        
    def _on_toggle_one_liner_details(self, b):
        if self.tree.model():
            self.tree.model().set_one_liner_details(b)
        self._update_menus()
        self.update_all()

    def _on_toggle_show_expanded(self, b):
        self._show_expanded = b
        self._update_menus()
        self.update_all()
        
    def _create_model(self):
        model = OpinionModel(self.app)
        model.offer_font(self.font())
        model.set_resourses(self.app.plugins().resources())

        palette = self.palette()
        color = palette.color(palette.Base)
        b = color.blueF()
        h1_c = QtGui.QColor(color)
        h2_c = QtGui.QColor(color)
        h3_c = QtGui.QColor(color)
        
        if b > .5:
            h1_v = b-.5
            h2_v = b-.3
            h1_c.setRedF(h1_v)        
            h2_c.setRedF(h2_v)
            h1_c.setGreenF(h1_v)        
            h2_c.setGreenF(h2_v)
            h3_c.setBlueF(h2_v)
        else:
            h1_v = b+.3
            h2_v = b+.2
            h1_c.setBlueF(h1_v)        
            h2_c.setBlueF(h2_v)
            h3_c.setGreenF(h2_v)
                
        model.set_highlight_colors(h1_c, h2_c, h3_c)
        
        return model
            
    def _on_context_menu(self, point):
        current_index, current_item, selected_items = self._get_items(point)
        current_item_id = None
        selected_item_ids = []
        if current_item:
            current_item_id = current_item.item_id
            selected_item_ids = [ i.item_id for i in selected_items ]

        label_and_cmds = self.app.cmds.ctrl.opinions.get_actions(current_item_id, selected_item_ids)
        
        menu = self._create_menu(label_and_cmds, current_item_id, selected_item_ids, current_index)
        if menu is not None:
            self._show_contextual_menu(menu, point)

    def _on_double_click(self, index):
        # qt doc says index is always valid so:
        item = index.internalPointer()
        opinion_id = item and item.item_id or None
        if opinion_id is None:
            return
        cmd = self.app.cmds.ctrl.opinions.get_double_clicked_action(item and item.item_id or None, index.row())
        if cmd is None:
            return
        self._do_cmd(cmd, item.item_id)

    def _on_current_changed(self, current, previous):
        print('OPINION CURRENT CHANGED')
    
    def _on_selection_changed(self, selected, deselected):
        print('OPINION SELECTION CHANGED')

    def showEvent(self, event):
        self.update_all()
        return super(OpinionView, self).showEvent(event)
        
    def receive_event(self, event):
        if not self.isVisible():
            return
        #print 'OPINION VIEW RECEIVES EVENT', event.event_type, event.data_id, event.data

        if event.event_type == 'RESET' and event.data_id in ('stage', 'Opinions'):
            # Reset occurs when the whole content is invalidated
            # An update of item.current should follow soon.
            self.clear()
            return
        
        if event.event_type == 'UPDATE':
            if event.data_id in ('stage', 'Opinions'):
                self.update_all()
                return
            
            if event.data_id == 'item.current':
                item_id = event.data['path']
                self.update_highlights(item_id)
                return
                        
            else:
                # let each item decide if it wants to react:
                self.tree.model().receive_event(event)
    
    def clear(self):
        self.tree.model().clear()
        
    def update_all(self):
        self.tree.model().reset()
        if self._show_expanded:
            self.tree.expandAll()
        self.tree.model().update_highlights(self.app.cmds.item.current.get())
        
    def update_highlights(self, item_id):
        if not self.tree.model():
            return
        self.tree.model().update_highlights(item_id)
        self.tree.viewport().update()
        