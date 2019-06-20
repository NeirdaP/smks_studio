'''
 
 
 
'''

from . import _tree_view 
from ..models.tree import TreeModel, Item

from ..resources.icons import opinions # install opinion icons


class OpinionItem(Item):

    def _query_data(self):
        return self._model.app.cmds.ctrl.item_opinions.get_opinion_data(self.item_id, one_liner=self._model.one_liner_details())
        
    def _query_column_labels(self):
        return self._model.app.cmds.ctrl.item_opinions.get_column_labels()

    def _query_children_ids(self):
        return self._model.app.cmds.ctrl.item_opinions.get_children_ids(self.item_id)

    def pix_ref(self, column):
        if column:
            return super(OpinionItem, self).pix_ref(column)
        
        if self._data is None:
            self._load()
        
        if self._data['Used']:
            return ('icons.opinions', 'opinion-on')

        return ('icons.opinions', 'opinion-branch')
        
class StageItem(Item):
    _DEFAULT_CHILDREN_TYPE = OpinionItem

    def _query_data(self):
        data = self._model.app.cmds.ctrl.item_opinions.get_opinion_data(self.item_id, one_liner=self._model.one_liner_details())
        data['has_children'] = True
        return data
    
    def _query_column_labels(self):
        return self._model.app.cmds.ctrl.item_opinions.get_column_labels()

    def _query_children_ids(self):
        return self._model.get_stage_children_ids(self.item_id)

    def dropped(self, item_ids, on_row):
        self._model.app.cmds.ctrl.opinions.dropped(self.item_id, item_ids, on_row)

    def pix_ref(self, column):
        if column != 0:
            return super(StageItem, self).pix_ref(column)

        if self._data is None:
            self._load()
            
        return ('icons.opinions', 'stage')
    
class ItemOpinionRootItem(Item):
    _DEFAULT_CHILDREN_TYPE = StageItem
    
    def _query_data(self):
        return {}
        
    def _query_column_labels(self):
        return self._model.app.cmds.ctrl.item_opinions.get_column_labels()

    def _query_children_ids(self):
        return self._model.get_stage_ids()
        
class ItemOpinionModel(TreeModel):
    
    def __init__(self, app):
        super(ItemOpinionModel, self).__init__(app, ItemOpinionRootItem)
        self._data = None
        self._show_branch = True
        self._one_liner_details = True

    def one_liner_details(self):
        return self._one_liner_details
    
    def set_one_liner_details(self, b):
        self._one_liner_details = b

    def shows_branch(self):
        return self._show_branch
    
    def set_show_branch(self, b):
        self._show_branch = b
        
    def _load_data(self):
        self._data = self.app.cmds.ctrl.item_opinions.get_opinions_data(self.shows_branch())
    
    def reset(self):
        self._data = None
        super(ItemOpinionModel, self).reset()
        
    def get_stage_ids(self):
        if self._data is None:
            self._load_data()
        return [ s['uid'] for s in self._data ]
    
    def get_stage_children_ids(self, item_id):
        if self._data is None:
            self._load_data()
        for s in self._data:
            if s['uid'] == item_id:
                return s['children_ids']
        return []
    
class ItemOpinionView(_tree_view.TreeView):
    
    def __init__(self, app, parent):        
        super(ItemOpinionView, self).__init__(app, parent)
    
    def shows_branch(self):
        if not self.tree.model():
            return False
        return self.tree.model().shows_branch()
    
    def _update_menus(self):
        self.set_view_title('[Item Opinions]')
        self.view_menu.clear()

        action = self.view_menu.addAction('One Line Details')
        action.setCheckable(True)
        if self.tree.model():
            action.setChecked(self.tree.model().one_liner_details())
        else:
            action.setChecked(True)
        action.toggled.connect(self._on_toggle_one_liner_details)

        action = self.view_menu.addAction('Show Branch')
        action.setCheckable(True)
        if self.tree.model():
            action.setChecked(self.tree.model().shows_branch())
        else:
            action.setChecked(True)
        action.toggled.connect(self._on_toggle_branch)

    def _on_toggle_one_liner_details(self, b):
        if self.tree.model():
            self.tree.model().set_one_liner_details(b)
        self._update_menus()
        self.update_all()

    def _on_toggle_branch(self, b):
        if self.tree.model():
            self.tree.model().set_show_branch(b)
        self._update_menus()
        self.update_all()
        
    def _create_model(self):
        model = ItemOpinionModel(self.app)
        model.offer_font(self.font())
        model.set_resourses(self.app.plugins().resources())
        return model

    def _on_double_click(self, index):
        # qt doc says index is always valid so:
        item = index.internalPointer()
        opinion_id = item and item.item_id or None
        if opinion_id is None:
            return
        cmd = self.app.cmds.ctrl.item_opinions.get_double_clicked_action(item and item.item_id or None, index.row())
        if cmd is None:
            return
        self._do_cmd(cmd, item.item_id)

    def _on_current_changed(self, current, previous):
        pass #print 'ITEM OPINION CURRENT CHANGED'
    
    def _on_selection_changed(self, selected, deselected):
        pass #print 'ITEM OPINION SELECTION CHANGED'

    def _on_context_menu(self, point):
        current_index, current_item, selected_items = self._get_items(point)
        current_item_id = None
        selected_item_ids = []
        if current_item:
            current_item_id = current_item.item_id
            selected_item_ids = [ i.item_id for i in selected_items ]
        
        label_and_cmds = self.app.cmds.ctrl.item_opinions.get_actions(
            current_item_id, selected_item_ids
        )
        
        menu = self._create_menu(label_and_cmds, current_item_id, selected_item_ids, current_index)
        if menu is not None:
            self._show_contextual_menu(menu, point)

    def showEvent(self, event):
        self.update_all()
        return super(ItemOpinionView, self).showEvent(event)
        
    def receive_event(self, event):
        if not self.isVisible():
            return
        #print 'ITEM OPINION VIEW RECEIVES EVENT', event.event_type, event.data_id, event.data

        if event.event_type == 'RESET' and event.data_id in ('stage', 'Scene', 'Opinions'):
            # Reset occurs when the whole content is invalidated
            # An update of item.current should follow soon.
            self.clear()
            return
        
        if event.event_type == 'UPDATE':

            if event.data_id in ('item.current', 'stage', 'Scene'):
                self.update_all()
                return
                        
            else:
                # let each item decide if it wants to react:
                self.tree.model().receive_event(event)
    
    def clear(self):
        self.tree.model().clear()
        
    def update_all(self):
        self.tree.model().reset()
        if self.app.cmds.item.current.get(): # don't show all if root -> request of Max
            self.tree.expandAll()