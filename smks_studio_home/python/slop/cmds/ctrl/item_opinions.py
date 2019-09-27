import logging

from slop.app.input import FormInput
from slop.app.event import Event
from slop.model.opinions import Group
from slop.model.stage import Stage


from slop.edk.cmd import Cmd
from slop.edk.cmd_collection import CmdCollection

class _ItemOpinionsCmd(Cmd):

    def _get_current_item_id_and_property_name(self):
        item_id = self.app.cmds.item.current.get()
        try:
            item_id, property_name = item_id.rsplit('.', 1)
        except ValueError:
            property_name = None
        return item_id, property_name

    def _get_opinion(self, opinion_id):
        stage = self.app.session().stage()

        # An opinion here may belong to an included stage
        # The opinion_id contains the stage id so we get the
        # actual stage from the session instead of using the root:
        return stage.session().get_opinion(opinion_id)    
    

class GetColumnLabels(_ItemOpinionsCmd):
    
    def run(self):
        item_id, _property_name = self._get_current_item_id_and_property_name()
        if not item_id:
            name = 'No Current Item'
        else:
            name = item_id.rsplit('/',1)[-1]
            
        self._result = [name, 'Details']#, 'Variants', 'Stage']

class GetOpinionsData(_ItemOpinionsCmd):
    '''
    Returns a list of opinions data.
    Each of this opinion is a Stage, the data contains GUI infos and the ids of
    the opinions from this stage affecting the current item.
    '''
    
    
    def run(self, branch):
        item_id, property_name = self._get_current_item_id_and_property_name()
        #TODO: filter on the current property??? 
        if not item_id:
            self._result = []
            return

        item = self.app.session().stage().scene().get(item_id)
        
        branch = not property_name and branch or False # no branch on property name
        opinions = item.get_opinions(branch)
        if property_name and not branch:
            opinions = [ o for o in opinions if property_name in o._data ]
             
        stages_data = []
        stages = {}
        stage_data = None
        for opinion in opinions:
            if isinstance(opinion, Stage):
                continue
            stage_uid = opinion.stage().uid()
            try:
                stage_data = stages[stage_uid]
            except:
                stage_data = {'uid':stage_uid, 'children_ids': []}
                stages_data.append(stage_data)
                stages[stage_uid] = stage_data
            stage_data['children_ids'].append(opinion.uid())
        
        self._result = stages_data

class GetOpinionData(_ItemOpinionsCmd):
    
    def run(self, opinion_id, one_liner):
        item_id, _property_name = self._get_current_item_id_and_property_name()
        if not item_id:
            root_name = 'No Current Item'
        else:
            root_name = item_id.rsplit('/',1)[-1]
        
        item = self.app.session().stage().scene().get(item_id)
        
        opinion = self._get_opinion(opinion_id)

        details = ''
        try:
            details = '\n'.join(opinion.to_script(0, one_liner=one_liner, deep=False))
        except:
            details = 'Error :/' 
            import traceback
            traceback.print_exc()
        
        full_details = '\n'.join(opinion.to_script(0, one_liner=False, deep=True))
        
        droppable = isinstance(opinion, Group)
        
        opinion_label = opinion.stage().label()
        root_col_features = {'drag': True, 'drop': droppable, 'tooltip':full_details }
        if '*' in opinion_label:
            root_col_features['background-color'] = '#AA6666'

        is_ref = opinion.stage() != item.scene().stage()
        used = item.is_opinion_used(opinion)
        self._result = {
            'item_id': opinion_id,
            root_name: opinion.label(),
            'Details': details,
            #'Stage': opinion.stage().display_name(),
            #'Variants': ', '.join(variants),
            'Used': used,
            'has_children': False,
            'foreground-color': is_ref and '#888888' or None,
            'column_features': {
                #'Value': {'editor':'PythonValue', 'drag':True},
                root_name: root_col_features,
            },
        }

class GetChildrenIds(_ItemOpinionsCmd):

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

class GetOpinionActions(_ItemOpinionsCmd):
    
    def run(self, opinion_id, selected_opinion_ids):
        has_selection = True
        try:
            selected_opinion_ids[1]
        except:
            has_selection = False

        if opinion_id is None:
            #
            # Actions for no item
            #
            self._result = [
                ('Refresh', self.app.cmds.ctrl.item_opinions.refresh),
            ]
        elif has_selection:
            #
            # Actions for several items
            #
            all_stages = True
            for opinion_id in selected_opinion_ids:
                opinion = self._get_opinion(opinion_id)
                if not isinstance(opinion, Stage):
                    all_stages = False
            result = []
            if all_stages:
                result.append(
                    ('Save %s Stages'%(len(selected_opinion_ids,)), self.app.cmds.ctrl.item_opinions.save_stages),
                )
            else:
                result.append(
                    ('Move %s Opinions'%(len(selected_opinion_ids,)), self.app.cmds.ctrl.item_opinions.move_opinions),
                )
            result.extend([
                (None, None),
                ('Delete %s Opinions'%(len(selected_opinion_ids,)), self.app.cmds.ctrl.item_opinions.delete_opinions),
            ])
            self._result = result
        else:
            #
            # Actions for single item
            #
            result = []
            opinion = self._get_opinion(opinion_id)
            if isinstance(opinion, Stage):
                save_label = 'Save As'
                if opinion.need_save():
                    save_label = 'Save Changes'
                result.extend([
                    ("Clean", self.app.cmds.ctrl.item_opinions.clean_opinions),
                    (None, None),
                    (save_label, self.app.cmds.ctrl.item_opinions.save_stages)
                ])
            else:
                result.append(
                    ('Move Opinion', self.app.cmds.ctrl.item_opinions.move_opinions),
                )
            result.extend([
                (None, None),
                ('Delete Opinion', self.app.cmds.ctrl.item_opinions.delete_opinions),
            ])
            self._result = result
            

class GetDoubleClickedAction(_ItemOpinionsCmd):

    def run(self, opinion_id, column):
        self._result = self.app.cmds.ctrl.opinions.select_opinion_item

class Refresh(Cmd):
    
    def run(self, item_id, selected_item_ids):        
        self.app.dispatch_event(
            Event(self, Event.TYPES.UPDATE, 'item.current', path=self.app.cmds.item.current.get())
        )


class CleanOpinions(_ItemOpinionsCmd):

    def run(self, opinion_id, opinion_ids):
        stages = []
        if opinion_ids:
            ids = set(opinion_ids + [opinion_id])  # is that usefull? o_O
            opinions = [self._get_opinion(opinion_id) for opinion_id in ids]
            stages = set([opinion.stage() for opinion in opinions])
        elif opinion_id:
            #
            #    One stage to save
            #
            stages = [self._get_opinion(opinion_id)]
        to_drop = []
        for stage in stages:
            scene = stage.scene(True)
            reduced = dict()
            for path, item in scene.items():
                opinions = item.get_opinions(used_only=False)
                for opinion in opinions:
                    path = opinion.path()
                    if path in reduced:
                        if reduced[path].can_merge(stage, path):
                            to_drop.append(reduced[path])
                    reduced[path] = opinion

        if to_drop:
            inputs = FormInput('Delete Item')

            inputs.add_field('message', 'multiline', value="You are about to remove <br/>\n - %s" % '<br/>\n - '.join([repr(o) for o in to_drop]),
                             read_only=True, html=True)
            inputs.add_field('Confirm delete ?', 'bool', value=False)
            inputs.add_button('Yes', 1)
            inputs.add_button('Nope', 0)
            inputs = self.get_inputs(inputs)

            if not inputs.result:
                return

            for opinion in to_drop:
                opinion.drop()

            self.app.cmds.ctrl.scenes.refresh(None, [])
            self.app.cmds.ctrl.opinions.refresh(None, [])


class DeleteOpinions(_ItemOpinionsCmd):
    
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

        # resolve to opinion BEFORE dropping!
        # (dropping changes the remaining opinions ids]        
        opinions = [ self._get_opinion(opinion_id) for opinion_id in opinion_ids ]
        for opinion in opinions:
            opinion.drop()
            
        self.app.cmds.ctrl.scenes.refresh(None, [])
        self.app.cmds.ctrl.opinions.refresh(None, [])


class MoveOpinions(_ItemOpinionsCmd):
    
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
                    inputs = FormInput('Move %s opinion(s)' % (len(opinion_ids),))
                    inputs.add_text('Not all opinions have the same owner.\nCannot move this selection.')
                    inputs.add_button('Ok, I\'ll try again when I\'m sober.', 0)
                    self.get_inputs(inputs)
                    return
            if isinstance(opinion, Stage):
                inputs = FormInput('Move %s opinion(s)' % (len(opinion_ids),))
                inputs.add_text('Some Stage are selected, you cannot move stages.')
                inputs.add_button('Sorry, I\'ve been taking too much meth.', 0)
                self.get_inputs(inputs)
                return
                
        main_stage = self.app.session().stage()
        display_and_stage = [] # cant use a dict or we lose order
        for stage in [main_stage]+main_stage.get_included_stages(deep=True):
            if stage != owner.stage():
                display_and_stage.append((stage.filename(), stage))
        inputs = FormInput('Move %s opinion(s)' % (len(opinion_ids),))
        inputs.add_text('Select the new opinion owner')
        inputs.add_field('Stages', 'select_one', value=[ i[0] for i in display_and_stage ])
        inputs.add_button('Move Opinions', 1)
        inputs.add_button('Cancel', 0)
        inputs = self.get_inputs(inputs)
        if not inputs.result:
            return
        
        owner_key = inputs.get_value('Stages')
        if not owner_key:
            inputs = FormInput('Move %s opinion(s)' % (len(opinion_ids),))
            inputs.add_text('Nothing selected, move aborted.')
            inputs.add_button('Yup, I suck at selecting stuff...', 0)
            self.get_inputs(inputs)
            return
        
        new_owner = dict(display_and_stage)[owner_key]
        for opinion in opinions:
            opinion.change_owner(new_owner)

        self.app.cmds.ctrl.scenes.refresh(None, [])
        self.app.cmds.ctrl.opinions.refresh(None, [])


class SaveStages(_ItemOpinionsCmd):
    
    def run(self, opinion_id, opinion_ids):
        stages = []
        allow_overwrite = False
        if opinion_ids:
            ids = set(opinion_ids + [opinion_id]) # is that usefull? o_O
            opinions = [ self._get_opinion(opinion_id) for opinion_id in ids ]
            stages = set([ opinion.stage() for opinion in opinions ])
            stages = [ stage for stage in stages if stage.need_save() ]
            if not stages:
                inputs = FormInput('Save Stages')
                inputs.add_text('None of those stages need to be saved.\nPlease save them individually if you want to force or save as.')
                inputs.add_button('Mkayyyy....', 0)
                self.get_inputs(inputs)
                return
            
            for stage in stages:
                if not stage.filename():
                    inputs = FormInput('Save Stages')
                    inputs.add_text('Cannot save several Stages at once if one of them does not have a filename.')
                    inputs.add_button('Okayyyyyy...', 0)
                    self.get_inputs(inputs)
                    return
            inputs = FormInput('Save Stages')
            inputs.add_text('Confirm save')
            inputs.add_field('File Names', 'select_list', value=[ stage.filename() for stage in stages ])
            inputs.add_field('Allow File Overwrite', 'bool', value=True)
            inputs.add_button('Save All', 1)
            inputs.add_button('Save Selected Only', 2)
            inputs.add_button('Cancel', 0)
            inputs = self.get_inputs(inputs)
    
            if not inputs.result:
                return
            
            if inputs.result == 2:
                selected_file_names = inputs.get_value('File Names')
                stages = [ stage for stage in stages if stage.filename() in selected_file_names ]
        
            allow_overwrite = inputs.get_value('Allow File Overwrite')
        elif opinion_id:
            #
            #    One stage to save
            #
            stage = self._get_opinion(opinion_id)
            inputs = FormInput('Save Stage')
            inputs.add_text('Confirm save')
            inputs.add_field('File Name', 'browse_save', value=stage.filename())
            inputs.add_button('Save', 1)
            inputs.add_button('Cancel', 0)
            inputs = self.get_inputs(inputs)
            if not inputs.result:
                return
            filename = inputs.get_value('File Name')
            allow_overwrite = True
            if filename != stage.filename():
                stage.rename(filename)
                allow_overwrite = False
            stages = [stage]
        
        for stage in stages:
            logging.getLogger('slop.cmds').debug('Saving Stage', stage.filename())
            stage.save(allow_overwrite)
            
class ItemOpinionsCmds(CmdCollection):
    refresh = Refresh
    
    get_column_labels = GetColumnLabels
    get_opinions_data = GetOpinionsData
    get_opinion_data = GetOpinionData
    get_children_ids = GetChildrenIds
    
    get_actions = GetOpinionActions
    get_double_clicked_action = GetDoubleClickedAction
    
    move_opinions = MoveOpinions
    delete_opinions = DeleteOpinions

    clean_opinions = CleanOpinions
    
    save_stages = SaveStages