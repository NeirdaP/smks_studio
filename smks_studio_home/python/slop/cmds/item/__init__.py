

from slop.app.input import FormInput
from slop.app.event import Event

from slop.edk.cmd import Cmd
from slop.edk.cmd_collection import CmdCollection

from . import current

#FIXME: most of those cmds take item_id and selected_item_ids as parameter and don't use them
# 

class _ItemCmd(Cmd):

    def _get_item(self, item_id):
        return self.app.session().stage().scene().get(item_id)

    def _notify_update(self, item_id, **data):
        self.app.dispatch_event(
            Event(self, Event.TYPES.UPDATE, item_id, **data)
        )

class SetProperties(_ItemCmd):
    
    def run(self, item_id, selected_item_ids, **properties):
        item = self._get_item(item_id)
        item.set_properties(**properties)
        self.app.session().stage().scene().refresh()
        
        self._notify_update(item_id)

class SetVariant(_ItemCmd):
    
    def run(self, item_id, selected_item_ids, variant_set_name, choice):
        item = self._get_item(item_id)
        item.select_variants({variant_set_name:choice})
        self.app.session().stage().scene().refresh()
        
        self._notify_update(item_id)
        

class Desactivate(_ItemCmd):
    
    def run(self, item_id, selected_item_ids):
        all_ids = selected_item_ids or [item_id]
        for item_id in all_ids:
            item = self._get_item(item_id)
            item.set_active(False)
        self.app.session().stage().scene().refresh()
        
        for item_id in all_ids:
            self._notify_update(item_id)
        
class Activate(_ItemCmd):
    
    def run(self, item_id, selected_item_ids):
        all_ids = selected_item_ids or [item_id]
        for item_id in all_ids:
            item = self._get_item(item_id)
            item.set_active(True)
        self.app.session().stage().scene().refresh()

        for item_id in all_ids:
            self._notify_update(item_id)

class ChangeKind(_ItemCmd):
    
    def run(self, item_id, selected_item_ids, plugin_name, kind):
        item = self._get_item(item_id)
        item.set_kind(kind)

        self._notify_update(item_id)

class Rename(_ItemCmd):
    '''
    Renames an Item by changing the path of all opinions affecting it
    and any of its children.
    The stages_allowed_to_modify parameter can be used to restrict the affected
    opinions: None -> all opinions will be affected, [stage1, stage2] -> only
    opinions from those stages will be affected.
    '''
    def run(self, item_id, new_item_id, stages_allowed_to_modify=None):
        item = self._get_item(item_id)
        
        opinions = item.get_opinions(branch=True)
        old_len = len(item_id)
        for opinion in opinions:
            if stages_allowed_to_modify is not None and opinion.stage() not in stages_allowed_to_modify:
                # This stage is not in the list of stage we are allowed to modify
                continue
            if opinion.is_smart():
                # Skip smart opinions
                continue
            path = opinion.path()
            if not path.startswith(item_id):
                print('WARNING: an opinion does not have a path starting with the renamed item path.' )
                continue
            end = path[old_len:]
            print('move', path)
            print('  to', new_item_id+end)
            opinion.set_path(new_item_id+end)

        self._notify_update(item_id)
        self.app.cmds.item.current.set(new_item_id)


class Duplicate(_ItemCmd):
    '''
    Create a new item with the same kind and properties as the given source item.
    '''
    
    def run(self, item_id, new_item_id, destination_stage):
        item = self._get_item(item_id)

        opinions = item.get_opinions(branch=True)
        old_len = len(item_id)
        for opinion in opinions:
            if opinion.is_smart():
                # Skip smart opinions
                continue
            path = opinion.path()
            if not path.startswith(item_id):
                continue
            end = path[old_len:]
            opinion.copy(new_item_id+end, owner=destination_stage)

        self._notify_update(new_item_id)
        self.app.cmds.item.current.set(new_item_id)


class Delete(_ItemCmd):
    '''
    Delete all opinion participating to item in the given stages.
    '''
    
    def run(self, item_id, stages_allowed_to_modify=None):
        
        item = self._get_item(item_id)
        parent_id = item_id.rsplit('/', 1)[0]
        
        opinions = item.get_opinions(branch=True)
        for opinion in opinions:
            if stages_allowed_to_modify is not None and opinion.stage() not in stages_allowed_to_modify:
                # This stage is not in the list of stage we are allowed to modify
                continue
            if opinion.is_smart():
                # Skip smart opinions
                continue
            path = opinion.path()
            if not path.startswith(item_id):
                continue
            opinion.drop()

        item.scene().refresh()
        self._notify_update(parent_id)
        self.app.cmds.item.current.set(parent_id)


class AddNote(_ItemCmd):
    
    def run(self, item_id, selected_item_ids):
        item = self._get_item(item_id)
        
        inputs = FormInput('Add Note')
        inputs.add_field('Note', 'multiline', value='')
        inputs.add_button('Add Note', 1)
        inputs.add_button('Cancel', 0)
        inputs = self.get_inputs(inputs)
        if not inputs.result:
            return
        note_text = str(inputs.get_value('Note'))
        item.add_note(note_text)
        self.app.session().stage().scene().refresh()

        self._notify_update(item_id)

class GetReport(_ItemCmd):
    
    def run(self, item_id, selected_item_ids):
        item = self._get_item(item_id)
        
        report = None
        entity = item.entity()
        if entity is not None:
            report = entity.get_report(self.app)
            
        # Build and Show a dialog with the report in an html entry:
        inputs = FormInput('Entity Report')
        if report is None:
            inputs.add_text('No report here.')
            inputs.add_button('Close', 0)
        else:
            inputs.add_field('_report', 'html', value=report)
            inputs.add_button('Close', 0)
        self.get_inputs(inputs)

class GetExecutableIds(_ItemCmd):
    
    def run(self, exec_name):
        import time
        start_t = time.time()

        print('Querying Entities for %r execution'%(exec_name,))
        scene = self.app.session().stage().scene(refreshed=True)
        
        self._result = []
        for item_id, item in scene.iteritems():
            if item.can_exec(exec_name):
                self._result.append(item_id)

        print('Executable Entities queried in %s seconds'%(time.time()-start_t,))


class GetItemIds(_ItemCmd):

    def run(self, type, only_active=True):
        import time
        start_t = time.time()

        print('Querying Entities with type %r' % (self,))
        scene = self.app.session().stage().scene(refreshed=True)

        self._result = []
        for item_id, item in scene.iteritems():
            if item.is_active() and item.kind() and (not only_active or item.is_branch_active()) and type in item.kind():
                self._result.append(item_id)

        print('Executable Entities queried in %s seconds' % (time.time() - start_t,))

        
class Execute(_ItemCmd):
    
    def run(self, item_id, selected_item_ids, exec_label=None, exec_name=None):
        print('Executing Entity', item_id, exec_label, exec_name)

        item = self._get_item(item_id)
        entity = item.entity()
        
        if exec_name is None:
            # This can be used on entities with only one exec_name
            # Use the first name available:
            exec_name = entity.exec_names()[0]
            
        #if not entity.executable():
        #    raise ValueError('Entity at %r is not executable!')
        self._result = entity.execute(self.app, exec_name)


class Call(_ItemCmd):

    def run(self, item_id, selected_item_ids, func_name, *args, **kwargs):
        print('Calling Entity', item_id, func_name, args, kwargs)
        selected_item_ids = selected_item_ids or []
        selected_item_ids.append(item_id)

        self._result = []
        for id in set(selected_item_ids):
            item = self._get_item(id)
            entity = item.entity()
            self._result.append(getattr(entity, func_name)(*args, **kwargs))
        self._result = self._result[0] if len(self._result) == 1 else self._result


class ApplyPreset(_ItemCmd):
    
    def run(self, item_id, selected_item_ids, exec_label=None, preset_name=None):
        print('Applying Preset on Entity', item_id, preset_name)
        
        item = self._get_item(item_id)
        entity = item.entity()
        properties = entity.get_preset(self.app, preset_name)
        
        # use a cmd to apply preset do that ui updates correctly:
        self.app.cmds.item.set_properties(item_id, [], **properties)


class ItemCmds(CmdCollection):
    set_properties = SetProperties
    set_variant = SetVariant
    desactivate = Desactivate
    activate = Activate
    change_kind = ChangeKind
    rename = Rename
    duplicate = Duplicate
    delete = Delete
    
    add_note = AddNote
    get_report = GetReport
    get_executable_ids = GetExecutableIds
    get_item_ids = GetItemIds
    apply_preset = ApplyPreset
    execute = Execute
    call = Call

    def __init__(self, app):
        super(ItemCmds, self).__init__(app)
        self.add_cmds('current', current.CurrentPathCmds)
