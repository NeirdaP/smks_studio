'''


'''

from slop.app.input import FormInput
from slop.app.event import Event
from slop.model.opinions import Set, Group
from slop.model.stage import Stage

from slop.edk.cmd import Cmd
from slop.edk.cmd_collection import CmdCollection

class _OpinionCmd(Cmd):

    def _get_opinion(self, opinion_id):
        if opinion_id is None:
            return None
        stage = self.app.session().stage()

        # An opinion here may belong to an included stage
        # The opinion_id contains the stage id so we get the
        # actual stage from the session instead of using the root:
        return stage.session().get_opinion(opinion_id)    
    
    def _get_first_column_label(self):
        stage = self.app.session().stage()
        if stage is None:
            name = 'No Stage Loaded'
        else:
            name = stage.label()
        return name
    
class GetColumnLabels(_OpinionCmd):
    
    def run(self):        
        self._result = [self._get_first_column_label(), 'Details', 'Variants', 'Stage']

class GetData(_OpinionCmd):
    
    def run(self, opinion_id, one_liner):
        stage = self.app.session().stage()
        first_col = self._get_first_column_label()
        opinion = self._get_opinion(opinion_id)
        
        if opinion is None:
            # root data requested
            self._result = {
                first_col: 'All Opinions', 
                'Value': None, 
                'has_children': True,
                'column_features': {
                    first_col: {'drop':True}, # column None is used for root drop
                },
            }
            return
        
        is_ref = opinion.stage() == stage
        drag = True#is_ref
        try:
            referenced = opinion.get_referenced()
        except:
            drop = isinstance(opinion, Group) 
        else:
            drop = isinstance(referenced, Group)
        
        stage_label = opinion.stage().label()
        stage_col_features = {}
        if '*' in stage_label:
            stage_col_features['background-color'] = '#AA6666'
            
        self._result = {
            'item_id': opinion_id,
            first_col: opinion.label(),
            'Path': opinion.path(),
            'Details': '\n'.join(opinion.to_script(one_liner=one_liner, deep=False)),
            'Stage': stage_label,
            'has_children': opinion.opinions_count() > 0,
            'foreground-color': not is_ref and '#8888FF' or None,
            'column_features': {
                first_col: {'drag': drag, 'drop':drop},
                'Stage': stage_col_features,
            },
        }

class GetItemOpinions(_OpinionCmd):
    
    def run(self, item_id):
        try:
            item_id, property_name = item_id.split('.', 1)
        except (TypeError, ValueError):
            property_name = None
            
        if not item_id:
            self._result = []
            return

        item = self.app.session().stage().scene().get(item_id)
        opinions = item.get_opinions(branch=False)
        if property_name:
            opinions = [ o for o in opinions if property_name in o._data ]

        self._result = [ o.uid() for o in opinions ]

class GetBranchOpinions(_OpinionCmd):
    
    def run(self, item_id):
        try:
            item_id, _property_name = item_id.split('.', 1)
        except (TypeError, ValueError):
            pass
        else:
            # No branch for property path!
            self._result = []
            return

        if not item_id:
            self._result = []
            return

        item = self.app.session().stage().scene().get(item_id)
        self._result = [ o.uid() for o in item.get_opinions(branch=True) ]


class GetChildrenIds(_OpinionCmd):

    def run(self, opinion_id, use_entity_params=True):
        stage = self.app.session().stage()
        if stage is None:
            self._result = []
            return
        
        if opinion_id is None:
            # root children:
            self._result = [ op.uid() for op in reversed(stage.opinions()) ]
            return 

        opinion = self._get_opinion(opinion_id)
        self._result = [ op.uid() for op in reversed(opinion.opinions()) ]

class SelectOpinionItem(_OpinionCmd):
    
    def run(self, opinion_id):
        opinion = self._get_opinion(opinion_id)
        if opinion is None:
            return
        
        items = opinion.get_affected_items()
        if items:
            path = items[0].path()
            if isinstance(opinion, Set):
                # If only one property is affected by this opinion,
                # the property is selected:
                if len(opinion._data) == 1:
                    path += '.'+opinion._data.keys()[0]
        else:
            path = None
        
        self.app.cmds.item.current.set(path)

class GetOpinionActions(_OpinionCmd):
    
    def run(self, opinion_id, selected_opinion_ids):
        has_selection = True
        try:
            selected_opinion_ids[1]
        except:
            has_selection = False

        ret = []
        if not opinion_id:
            #
            # Actions for no item
            #
            ret = [
                ('Refresh', self.app.cmds.ctrl.opinions.refresh),
                ('Add Layer', self.app.cmds.ctrl.opinions.add_layer),
            ]
        else:
            if not opinion_id[1]:
                ret = [
                    ('Refresh', self.app.cmds.ctrl.opinions.refresh),
                    ('Add Layer', self.app.cmds.ctrl.opinions.add_layer),
                    (None, None)
                ]
            if has_selection:
                ret += [
                    ('Group %s Opinions'%(len(selected_opinion_ids,)), self.app.cmds.ctrl.opinions.group_opinions),
                    (None, None),
                    ('Delete %s Opinions'%(len(selected_opinion_ids,)), self.app.cmds.ctrl.opinions.delete_opinions),
                ]

            else:
                ret += [
                    ('Delete Opinions', self.app.cmds.ctrl.opinions.delete_opinions),
                ]
        self._result = ret

            
class GetDoubleClickedAction(_OpinionCmd):

    def run(self, opinion_id, column):
        self._result = self.app.cmds.ctrl.opinions.select_opinion_item

class DropOnOpinion(_OpinionCmd):
    
    def run(self, opinion_id, dropped_opinion_ids, row):
        #print '---- dropped on row ->', row
        if opinion_id is None:
            new_owner = self.app.session().stage()
        else:
            new_owner = self._get_opinion(opinion_id)
        if new_owner is None:
            raise ValueError('Could not drop on unknown Opinion %r.'%(opinion_id,))

        # drop on referenced node:        
        while True:
            try:
                new_owner = new_owner.get_referenced()
            except:
                break
        
        nb_children = new_owner.opinions_count()
        dropped_opinions = []
        for dropped_opinion_id in dropped_opinion_ids:
            dropped_opinion = self._get_opinion(dropped_opinion_id)
            if dropped_opinion is None:
                print('WARNING: Unknown opinion id dropped: %r'%(dropped_opinion_id,))
                continue
            dropped_opinions.append(dropped_opinion)
        
            at_index = nb_children - row
            if dropped_opinion.owner() == new_owner:
                opinion_index = new_owner._opinion_index(dropped_opinion)
                if opinion_index < at_index:
                    at_index -= 1
            
            if 0:
                # OBSOLET STUFF:
                if dropped_opinion.path() == new_owner.path():
                    dropped_opinion.set_path('')
                elif dropped_opinion.path().startswith(new_owner.path()+'/'):
                    dropped_opinion.set_path(
                        dropped_opinion.path()[len(new_owner.path()+'/'):]
                    )

            dropped_opinion.change_owner(new_owner, at_index)
                
        self.app.dispatch_event(
            Event(self, Event.TYPES.RESET, 'stage')
        )
        self.app.dispatch_event(
            Event(self, Event.TYPES.UPDATE, 'stage')
        )
        affected_items = new_owner.get_affected_items()
        self.app.cmds.item.current.set(affected_items and affected_items[0].path() or '')

class Refresh(_OpinionCmd):
    
    def run(self, opinion_id, selected_opinion_ids):
        self.app.session().stage().scene().refresh()
        
        self.app.dispatch_event(
            Event(self, Event.TYPES.RESET, 'Opinions')
        )
        self.app.dispatch_event(
            Event(self, Event.TYPES.UPDATE, 'Opinions')
        )

class AddLayer(_OpinionCmd):
    
    def run(self, opinion_id, opinion_ids):
        inputs = FormInput('AddLayer')
        inputs.add_text('Select a stage to reference')
        inputs.add_field('File Name', 'browse_open', None)
        inputs.add_button('Ok', 1)
        inputs.add_button('Cancel', 0)
        self.get_inputs(inputs)
        if not inputs.get_result():
            self.app.message('Open Canceled')
            return
        
        filename = inputs.get_value('File Name')
        referenced = self.app.session().include(filename)
        stage = self.app.session().stage()
        stage.add_reference(referenced)

        self.app.cmds.ctrl.scenes.refresh(None, [])
        self.app.cmds.ctrl.opinions.refresh(None, [])

class DeleteOpinions(_OpinionCmd):
    
    def run(self, opinion_id, opinion_ids):
        if not opinion_ids:
            if not opinion_id:
                return
            opinion_ids = [opinion_id]
            
        inputs = FormInput('Delete Opinions')
        inputs.add_text('Are you sure you want to delete %s opinion(s)?'%(len(opinion_ids),))
        inputs.add_button('Yes', 1)
        inputs.add_button('No, Cancel, Stahp!', 0)
        inputs = self.get_inputs(inputs)
        if not inputs.result:
            return
        
        # resolve to opinion BEFORE deleting!
        # (deleting changes the remaining opinions ids]        
        opinions = [ self._get_opinion(opinion_id) for opinion_id in opinion_ids ]
        for opinion in opinions:
            opinion.drop()
            
        self.app.cmds.ctrl.scenes.refresh(None, [])
        self.app.cmds.ctrl.opinions.refresh(None, [])

class GroupOpinions(_OpinionCmd):
    
    def run(self, opinion_id, opinion_ids):
        if not opinion_ids:
            if not opinion_id:
                return
            opinion_ids = [opinion_id]
        
        opinions = [ self._get_opinion(opinion_id) for opinion_id in opinion_ids ]
        owner = None
        for opinion in opinions:
            if opinion.owner() != owner:
                if owner is None:
                    owner = opinion.owner()
                else:
                    inputs = FormInput('Group %s opinion(s)' % (len(opinion_ids),))
                    inputs.add_text('Not all opinions have the same owner.\nCannot group them.')
                    inputs.add_button('Ok, I\'ll try again when I\'m sober.', 0)
                    self.get_inputs(inputs)
                    return
            if isinstance(opinion, Stage):
                inputs = FormInput('Move %s opinion(s)' % (len(opinion_ids),))
                inputs.add_text('Some Stage are selected, you cannot move stages.')
                inputs.add_button('Sorry, I\'ve been taking too much meth.', 0)
                self.get_inputs(inputs)
                return

        group = Group(owner, '')
        for opinion in opinions:
            opinion.change_owner(group)

        self.app.cmds.ctrl.scenes.refresh(None, [])
        self.app.cmds.ctrl.opinions.refresh(None, [])

class OpinionsCmds(CmdCollection):
    refresh = Refresh
    get_column_labels = GetColumnLabels
    get_data = GetData
    get_children_ids = GetChildrenIds
    
    get_item_opinions = GetItemOpinions
    get_branch_opinions = GetBranchOpinions

    get_actions = GetOpinionActions
    get_double_clicked_action = GetDoubleClickedAction
    select_opinion_item = SelectOpinionItem

    dropped = DropOnOpinion
    
    add_layer = AddLayer
    group_opinions = GroupOpinions
    delete_opinions = DeleteOpinions