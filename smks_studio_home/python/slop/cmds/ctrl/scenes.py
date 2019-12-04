import logging
import re
import os
try:
    from html import escape as html_escape
except ImportError:
    from cgi import escape as html_escape

from slop.app.input import FormInput
from slop.app.event import Event

from slop.edk.cmd import Cmd
from slop.edk.cmd_collection import CmdCollection


class _SceneCmd(Cmd):
    def _get_item_id_and_property_name(self, item_id):
        try:
            item_id, property_name = item_id.rsplit('.', 1)
        except ValueError:
            property_name = None
        return item_id, property_name
    
    def _get_item(self, stage, item_id):
        if stage is None:
            return None

        if item_id is None:
            return None  # item_id = ''
        
        item_id, _property_name = self._get_item_id_and_property_name(item_id)
        return stage.scene().get(item_id)
    
    def _get_properties(self, item, use_entity_params):
        '''
        Return a dict of properties for the item.
        If use_entity_params is True the entity params are returned instead
        of the item properties. If no entity is attached to the item, None
        is returned.
        '''
        if not use_entity_params:
            return item.properties()
        
        entity = item.entity()
        ret = item.properties()
        if entity is not None:
            # It is useful to see the entity params instead of the 
            # slop property because they have default values...
            ret.update(entity.get_params())
        ret = dict([(key, value) for key, value in ret.items() if not key.startswith('__')])
        return ret
    
class GetColumnLabels(_SceneCmd):
    
    def run(self):
        stage = self.app.session().stage()
        if stage is None:
            name = 'No Stage Loaded'
        else:
            name = stage.label()
        self._result = [name, 'Value', 'Kind', 'Nb Op.']

class GetData(_SceneCmd):
    
    def _get_property_data(self, stage, item, item_id, property_name, use_entity_params):
        if stage is None:
            return {}
        
        if item is None:
            raise Exception('CANNOT EXPLORE PROPERTY WITHOUT ITEM')

        properties = self._get_properties(item, use_entity_params)
        kind = use_entity_params and 'Param' or 'Property'
        if use_entity_params and properties is None:
            kind = 'Property'
            properties = self._get_properties(item, False)
            
        editor_type = '_DEFAULT_' # any unregistered editor type gives the default one
        try: 
            value = properties[property_name]
        except KeyError:
            # try on the other option:
            properties = self._get_properties(item, not use_entity_params)
            try:
                value = properties[property_name]
            except KeyError:
                value = None
            else:
                if use_entity_params:
                    kind = 'Property'
                else:
                    kind = 'Param'
            value = None
        else:
            if hasattr(value, 'get_editor_type'):
                editor_type = value.get_editor_type() # returns None for non-editable
        
        nb_ops = ''
        opinions = [ o for o in item.get_opinions(branch=False, used_only=False) if property_name in o._data ]
        if opinions:
            nb = len(opinions)
            used = len([o for o in opinions if item.is_opinion_used(o) ])
            if used == nb:
                nb_ops = nb
            else:
                nb_ops = '%s/%s'%(used, nb)
        
        value_column_features = {'editor_type':editor_type, 'drop':True, 'tooltip': str(value).replace(' ', '<br>')}
        if isinstance(value, bool):
            value_column_features['checked'] = value
        else:
            try:
                value_bg_color = value.to_hex_color()
            except:
                pass
            else:
                value_column_features['background-color'] = value_bg_color
                
        root_name = stage.label()
        return {
            'item_id': item_id+'.'+property_name,
            root_name: property_name,
            'Kind': kind,
            'Value': value,
            'Nb Op.': nb_ops,
            'has_children': False,
            'column_features': {
                'Value': value_column_features,
                #root_name: {'bold': True}
            },
        }

    def run(self, item_id, use_entity_params=True):
        self._result = {'Name': item_id, 'Value':'test', 'has_children': True}

        stage = self.app.session().stage()
        if stage is None:
            self._result = {}
            return 
        
        root_name = stage.label()

        item = self._get_item(stage, item_id)
        if not item:
            # Root data:
            self._result = {
                root_name: '<Root>',
                'Kind': None,
                'has_children': True,  # item._children and True or False
            }
            return
        
        item_id, property_name = self._get_item_id_and_property_name(item_id)
        if property_name:
            self._result = self._get_property_data(stage, item, item_id, property_name, use_entity_params)
            return
        
        name = item.name()
        if item_id == '':
            # root item...
            name = '<Root>'

        variants = ''
        selected_variants = item.get_selected_variants()
        if selected_variants:
            variants = ' '+', '.join([ '%s:%r'%(k,v) for k,v in selected_variants.items() ])
        
        kind = item.kind()
        factory_name_to_kinds = item.scene().stage().session().plugins().get_entity_kinds()
        ent_factory_name = None
        for factory_name, kinds in factory_name_to_kinds.items():
            if kind in kinds:
                ent_factory_name = factory_name
                break
        
        notes_text = []
        note_indic = ''
        notes = item.get_notes()
        if notes:
            notes_text.append('<ul>')
            for note in notes:
                source = note.get('short_source', '???')
                text = note.get('text', '???')
                notes_text.append('<li><b>%s</b><pre>%s</pre></li>' % (html_escape(source), html_escape(text)))
            notes_text.append('</ul>')
            note_indic = '(%s)'%(len(notes)*'+',)
        
        is_branch_active = item.is_branch_active()
        column_features = {
            root_name: {
                'italic': not is_branch_active, 
                'drag':True,
                'tooltip': '\n'.join(notes_text)
            }
        }
        if not is_branch_active:
            column_features[root_name]['foreground-color'] = '#AA6666'
            
        self._result = {
            'item_id': item.path(),
            root_name: name+variants+note_indic,
            'Kind': kind,
            'EntityFactoryName': ent_factory_name,
            'Nb Op.': item.opinions_count() or '',
            # NB for next line:
            # we can't be smart about the children or the newly
            # created item won't show up in the model :(
            # So:
            'has_children': True, #item._children and True or False
            'column_features': column_features,
        }
  
class Refresh(_SceneCmd):
    
    def run(self, item_id, selected_item_ids):
        self.app.session().stage().scene().refresh()
        
        self.app.dispatch_event(
            Event(self, Event.TYPES.RESET, 'Scene')
        )
#        self.app.dispatch_event(
#            Event(self, Event.TYPES.RESET, 'Opinions')
#        )
        self.app.dispatch_event(
            Event(self, Event.TYPES.UPDATE, 'Scene')
        )
        
class GetChildrenIds(_SceneCmd):
    
    def run(self, item_id, use_entity_params=True):
        stage = self.app.session().stage()
        self._result = []
        if stage is None:
            return
        
        if item_id is None:
            # root children:
            self._result = ['']
            return 
        
        item_id, property_name = self._get_item_id_and_property_name(item_id)
        if not property_name:
            item = self._get_item(stage, item_id)
            self._result = sorted(item.children_paths())

            properties = self._get_properties(item, use_entity_params)
            if use_entity_params and properties is None:
                properties = self._get_properties(item, False)
            property_names = sorted(properties.keys())
            self._result.extend([ item_id+'.'+pn for pn in property_names ])
            

class GetSceneActions(_SceneCmd):
    
    def run(self, item_id, selected_item_ids):
        has_selection = True
        try:
            selected_item_ids[1]
        except:
            has_selection = False

        ret = [
            ('Refresh', self.app.cmds.ctrl.scenes.refresh),
            (None, None)
        ]

        if not item_id:
            if item_id is not None:
                ret.append(('Create Here...', self.app.cmds.ctrl.scenes.create_under))
                ret.append((None, None))

            ret += [
                ('New', self.app.cmds.ctrl.scenes.ui_new),
                ('Open', self.app.cmds.ctrl.scenes.ui_open),
                (None, None),
                ('Save', self.app.cmds.ctrl.scenes.ui_save),
                ('Save As', self.app.cmds.ctrl.scenes.ui_save_as),
            ]
            self._result = ret
            return

        if has_selection:
            stage = self.app.session().stage()
            if stage is None:
                # Actions for no stage (should not happen)
                self._result = []
                return
            item = self._get_item(stage, item_id)
            
            if item.is_active():
                ret.append(('Desactivate', self.app.cmds.item.desactivate))
            else:
                ret.append(('Activate', self.app.cmds.item.activate))

            ret.append((None, None))

            entities = []
            for selected_id in selected_item_ids:
                item = self._get_item(stage, selected_id)
                if item.is_branch_active():
                    try:
                        ent = item.entity()
                    except RuntimeError as e:
                        logging.getLogger("slop").warning(str(e))
                    else:
                        if ent:
                            entities.append(ent)
            if entities:
                type = entities[0].__class__
                same = True
                for ent in entities:
                    if ent is not None:
                        if not isinstance(ent, type):
                            same = False
                            break
                if same:
                    ent = entities[0]
                    preset_names = [n for n in ent.preset_names() if not n.startswith('_')]
                    if preset_names:
                        ret.append(({'Apply Preset': preset_names}, self.app.cmds.item.apply_preset))
                    exec_names = [n for n in ent.exec_names() if not n.startswith('_')]
                    if exec_names:
                        if len(exec_names) == 1:
                            ret.append((exec_names[0].replace('_', ' ').title(), self.app.cmds.item.execute))
                        else:
                            ret.append(({'Execute': exec_names}, self.app.cmds.item.execute))
            self._result = ret

            return
        
        else:
            stage = self.app.session().stage()
            if stage is None:
                # Actions for no stage (should not happen)
                self._result = []
                return
                    
            item_id, property_name = self._get_item_id_and_property_name(item_id)

            if property_name is not None:
                #
                # Actions for Property
                #
                
                value_type_namespace = self.app.plugins().get_value_type_namespace()
                value_type_map = value_type_namespace.as_map()
                module_name_to_type_name = {}
                for type_name in value_type_map.keys():
                    try:
                        type_group, type_name = type_name.rsplit('.',1)
                    except ValueError:
                        type_group = ''
                    try:
                        l = module_name_to_type_name[type_group]
                    except KeyError:
                        l = [type_name]
                        module_name_to_type_name[type_group] = l
                    else:
                        l.append(type_name)
                    l.sort()
                ret.append((module_name_to_type_name, self.app.cmds.property.change_value_type))
                self._result = ret
                return

            #
            # Actions for Item
            #

            item = self._get_item(stage, item_id)
            
            variant_set_choices = item.get_variant_set_choices()
            ret.append((variant_set_choices, self.app.cmds.item.set_variant))
                
            ret.append((None, None))
            if item.is_active():
                ret.append(('Desactivate', self.app.cmds.item.desactivate))
            else:
                ret.append(('Activate', self.app.cmds.item.activate))
                
            ret.append((None, None))
            if item.is_branch_active():
                try:
                    ent = item.entity()
                except RuntimeError as e:
                    logging.getLogger("slop").warning(str(e))
                else:
                    if ent:
                        preset_names = [ n for n in ent.preset_names() if not n.startswith('_') ]
                        if preset_names:
                            ret.append(({'Apply Preset': preset_names}, self.app.cmds.item.apply_preset))
                        exec_names = [ n for n in ent.exec_names() if not n.startswith('_') ]
                        if exec_names:
                            if len(exec_names) == 1:
                                ret.append((exec_names[0].replace('_', ' ').title(), self.app.cmds.item.execute))
                            else:
                                ret.append(({'Execute': exec_names}, self.app.cmds.item.execute))
                    
            ret.append(('Add Note', self.app.cmds.item.add_note))
            ret.append(('Show Report', self.app.cmds.item.get_report))
            
            ret.append((None, None))
            ret.append(('Create Here...', self.app.cmds.ctrl.scenes.create_under))
            ret.append(('Rename...', self.app.cmds.ctrl.scenes.ui_rename_item))
            ret.append(('Duplicate...', self.app.cmds.ctrl.scenes.ui_duplicate_item))
            ret.append(('Delete...', self.app.cmds.ctrl.scenes.ui_delete_item))
            ret.append(
                ('Change Type',
                    ((item.scene().stage().session().plugins().get_entity_kinds(), self.app.cmds.item.change_kind),)
                )
            )

            self._result = ret

class UiRenameItem(_SceneCmd):
    
    def run(self, *args):
        item_id = args[0]
        if len(args) > 1:
            selected_item_ids = args[1]
        else:
            selected_item_ids = [item_id]
        inputs = FormInput('Rename Item')
        if '.' in item_id:
            raise Exception('Invalid item_id')
        
        stage = self.app.session().stage()
        item = self._get_item(stage, item_id)
        old_path = item.path()
        inputs.add_field('New Path', 'str', value=old_path)
        inputs.add_button('Rename', 1)
        inputs.add_button('Cancel', 0)
        inputs = self.get_inputs(inputs)
        if not inputs.result:
            return
        
        new_item_id = inputs.get_value('New Path')
        if not new_item_id or '.' in new_item_id:
            raise Exception('Invalid item path %r'%(new_item_id,))
        if new_item_id == item_id:
            return

        stages = set([ o.stage() for o in item.get_opinions(branch=True) ])
        label_to_stage = [ (s.label(), s) for s in stages ]
        if len(stages) > 1:
            inputs = FormInput('Rename Item')
            inputs.add_text(
                'There are several stages participating in the construction of this Item or its children.\n'
                'Please Select the stages you want to alter:'
            )
            inputs.add_field('Stages to modify', 'select_list', value=[ i[0] for i in label_to_stage ])
            inputs.add_button('Ok', 1)
            inputs.add_button('Cancel', 0)
            inputs = self.get_inputs(inputs)
            if not inputs.result:
                return
            stages = []
            labels_to_modify = inputs.get_value('Stages to modify')
            for label, stage in label_to_stage:
                if label in labels_to_modify:
                    stages.append(stage)
        
        if not stages:
            inputs = FormInput('Rename Item')
            inputs.add_text('No stage allowed for modification.\nCannot rename Item.')
            inputs.add_button('Mmmmkay!', 0)
            self.get_inputs(inputs)
            return
        
        self.app.cmds.item.rename(item_id, new_item_id, stages)
        self.app.cmds.ctrl.opinions.refresh(item_id, selected_item_ids)
        self.app.cmds.ctrl.scenes.refresh(item_id, selected_item_ids)

class UiDuplicateItem(_SceneCmd):
    
    def run(self, item_id, selected_item_ids):
        inputs = FormInput('Duplicate Item')
        if '.' in item_id:
            raise Exception('Invalid item_id')
        
        stage = self.app.session().stage()
        item = self._get_item(stage, item_id)
        old_path = item.path()
        inputs.add_field('New Path', 'str', value=old_path)
        inputs.add_button('Duplicate', 1)
        inputs.add_button('Cancel', 0)
        inputs = self.get_inputs(inputs)
        if not inputs.result:
            return
        
        new_item_id = inputs.get_value('New Path')
        if not new_item_id or '.' in new_item_id:
            raise Exception('Invalid item path %r'%(new_item_id,))
        
        stages = set([ o.stage() for o in item.get_opinions(branch=True) ])

        if not stages:
            inputs = FormInput('Duplicate Item')
            inputs.add_text('No stage allowed for modification.\nCannot duplicate Item.')
            inputs.add_button('Mmmmkay!', 0)
            self.get_inputs(inputs)
            return

        all_stages = [self.app.session().stage()] + self.app.session().stage().get_included_stages(True)
        stage = all_stages[0]

        label_to_stage = dict([(s.label(), s) for s in all_stages])
        if len(all_stages) > 1:
            inputs = FormInput('Duplicate Item')
            inputs.add_text(
                'Please Select the destination stage which will contains these modifications:'
            )
            inputs.add_field('Stages', 'select_one', value=label_to_stage.keys())
            inputs.add_button('Ok', 1)
            inputs.add_button('Cancel', 0)
            inputs = self.get_inputs(inputs)
            if not inputs.result:
                return
            label_to_modify = inputs.get_value('Stages')
            if label_to_modify:
                stage = label_to_stage[label_to_modify]

        if item_id == new_item_id:
            inputs = FormInput('Duplicate Item')
            inputs.add_text(
                'WARNING\nYou are about to duplicate an element with the same id\nThe opinions will be duplicated '
                'but it will not change the scene.\n Do you still want to duplicate ?'
            )
            inputs.add_button('No ! Abort please !', 0)
            inputs.add_button("Shut up ! I know wha't I am doing !", 1)
            inputs = self.get_inputs(inputs)
            if not inputs.result:
                return

        self.app.cmds.item.duplicate(item_id, new_item_id, stage)
        self.app.cmds.ctrl.opinions.refresh(item_id, selected_item_ids)
        self.app.cmds.ctrl.scenes.refresh(item_id, selected_item_ids)


class UiDeleteItem(_SceneCmd):
    
    def run(self, item_id, selected_item_ids):
        if not item_id or '.' in item_id:
            raise Exception('Invalid item_id')

        selected_item_ids = set([item_id] + selected_item_ids)

        inputs = FormInput('Delete Item')
        
        stage = self.app.session().stage()

        inputs.add_text("You are about to remove <br/>\n - %s" % '<br/>\n - '.join(selected_item_ids))
        inputs.add_field('Confirm delete ?', 'bool', value=False)
        inputs.add_button('Yes', 1)
        inputs.add_button('Nope', 0)
        inputs = self.get_inputs(inputs)
        if not inputs.result:
            return
            
        confirmed = inputs.get_value('Confirm delete ?')
        if not confirmed:
            return

        for selected in selected_item_ids:
            item = self._get_item(stage, selected)
            stages = set([o.stage() for o in item.get_opinions(branch=True)])
            label_to_stage = [(s.label(), s) for s in stages]
            if len(stages) > 1:
                inputs = FormInput('Delete Branch')
                inputs.add_text('<h2>-= DELTE THIS ITEM AND ALL SUB ITEMS =-</h2>')
                inputs.add_text(
                    'There are several stages participating in the construction of %r or its children.\n'
                    'Please Select the stages you want to alter:' % selected
                )
                inputs.add_field('Stages to modify', 'select_list', value=[ i[0] for i in label_to_stage ])
                inputs.add_button('Ok', 1)
                inputs.add_button('Cancel', 0)
                inputs = self.get_inputs(inputs)
                if not inputs.result:
                    continue
                stages = []
                labels_to_modify = inputs.get_value('Stages to modify')
                for label, stage in label_to_stage:
                    if label in labels_to_modify:
                        stages.append(stage)

            if not stages:
                inputs = FormInput('Delete Item')
                inputs.add_text('No stage allowed for modification.\nCannot delete Item %s.' % selected)
                inputs.add_button('Mmmmkay!', 0)
                self.get_inputs(inputs)
                continue
            self.app.cmds.item.delete(selected, stages)

        parent_id = item_id.rsplit('/', 1)[0]
        self.app.cmds.ctrl.opinions.refresh(parent_id, [parent_id])
        self.app.cmds.ctrl.scenes.refresh(parent_id, [parent_id])


class GetDoubleClickedAction(_SceneCmd):
    
    def run(self, item_id, column=0):
        if '.' in item_id:
            return None
        self._result = self.app.cmds.ctrl.scenes.ui_rename_item


class CreateUnder(_SceneCmd):
    
    def run(self, item_id, selected_item_ids):

        stage = self.app.session().stage()
        item = self._get_item(stage, item_id)
        
        type_labels = []
        label_to_factory_and_type_name = {}
        head_version_suffix = ' [Last Version]'
        ent_type_version_patt = '(.+)_V(\d+)$'
        for factory_name, type_names in  item.scene().stage().session().plugins().get_entity_kinds().items():
            for type_name in type_names:
                type_name_display = type_name or 'Group'
                if type_name is not None:
                    match = re.match(ent_type_version_patt, type_name_display)
                    if match is not None:
                        # Skip all the versionned types
                        continue
                    if type_name.endswith(head_version_suffix):
                        # ugly... but I need to test it before consolidation of this system...
                        type_name_display = type_name[:-len(head_version_suffix)]

                label = '%s: %s'%(factory_name, type_name_display)

                try:
                    label_to_factory_and_type_name[label]
                except:
                    type_labels.append(label)
                else:
                    if not type_name.endswith(head_version_suffix):
                        # We may override the type for a lable only 
                        # by a "head" type
                        continue
                label_to_factory_and_type_name[label] = (factory_name, type_name)

        inputs = FormInput('Create Item')
        inputs.add_field('Entity Type', ('select_one', 1), value=type_labels)
        inputs.add_field('Item Name', 'str', value='')
        inputs.add_button('Create', 1)
        inputs.add_button('Cancel', 0)
        inputs = self.get_inputs(inputs)
        if not inputs.result:
            return 
        
        type_label = inputs.get_value('Entity Type')
        factory_name, type_name = label_to_factory_and_type_name[type_label]

        item_name = inputs.get_value('Item Name')
        item_name = item_name or type_label.rsplit(':', 1)[-1].strip()
        
        if item_name is None:
            # No type and no name given... not much to do... 
            return 

        ppath = item.path()
        path = ppath and ppath+'/'+item_name or item_name
        
        if type_name is not None:
            self.app.cmds.item.change_kind(path, [], factory_name, type_name)
        
        self.app.cmds.ctrl.opinions.refresh(None, [])
        self.app.cmds.item.current.set(path)

class DropOnItem(_SceneCmd):
    
    def run(self, item_id, dropped_item_ids, row):
        self._ref_cache = {}
        entity_id = item_id.rsplit('.', 1)[0]
        paths = []

        for path in dropped_item_ids:
            relpath = os.path.relpath(path, entity_id).replace('\\', '/')
            if not relpath.startswith('.'):
                relpath = './' + relpath
            if len(relpath) < len(path):
                path = relpath
            paths.append(path)

        value = ' '.join([ self.get_ref_path(i, entity_id) for i in paths ])
        item_id, property_name = self._get_item_id_and_property_name(item_id)
        self.app.cmds.item.set_properties(item_id, [], **{property_name:value})
    
    def get_ref_path(self, item_id, rel_to_id):
        try:
            return self._ref_cache[item_id]
        except:
            pass
        
        abs_id = os.path.normpath(os.path.join(rel_to_id, item_id)).replace('\\', '/')
        try:
            item = self.app.session().stage().scene().get(abs_id, auto_create=False)
        except KeyError:
            self._ref_cache[item_id] = item_id
            return item_id
        
        entity = item.entity()
        if hasattr(entity, 'get_entities') and callable(entity.get_entities):
            # it's a Group
            ref = '@'+item_id
            self._ref_cache[item_id] = ref
            return ref
        if hasattr(entity, 'get_selected_nodes') and callable(entity.get_selected_nodes):
            # it's a Selector
            ref = '@'+item_id
            self._ref_cache[item_id] = ref
            return ref
        
        self._ref_cache[item_id] = item_id
        return item_id


class UiSave(Cmd):
    
    def run(self, item_id, selected_item_ids):
        stage = self.app.session().stage()
        self.app.cmds.io.save(stage.filename())


class UiSaveAs(Cmd):

    def run(self, item_id, selected_item_ids):
        self.app.cmds.io.save()


class UiOpen(Cmd):
    
    def run(self, item_id, selected_item_ids):
        self.app.cmds.io.open()

class UiNew(Cmd):
    
    def run(self, item_id, selected_item_ids):
        self.app.cmds.io.new()

class SceneCtrlCmds(CmdCollection):
    refresh = Refresh
    get_column_labels = GetColumnLabels
    get_data = GetData

    get_children_ids = GetChildrenIds    
    get_actions = GetSceneActions
    get_double_clicked_action = GetDoubleClickedAction

    create_under = CreateUnder
    dropped = DropOnItem
    
    # Commands returned by GetSceneActions must accept item_id and selected_item_id arguments
    # which are not relevant for all commands, so we wrap then in command with the right signature
    ui_rename_item = UiRenameItem
    ui_duplicate_item = UiDuplicateItem
    ui_delete_item = UiDeleteItem
    ui_save = UiSave
    ui_save_as = UiSaveAs
    ui_open = UiOpen
    ui_new = UiNew

