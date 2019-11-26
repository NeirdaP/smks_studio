

from slop.app.input import FormInput
from slop.app.event import Event

from slop.edk.cmd import Cmd
from slop.edk.cmd_collection import CmdCollection


class _PropertyCmd(Cmd):

    def _get_item_id_and_property_name(self, item_id):
        try:
            item_id, property_name = item_id.rsplit('.', 1)
        except ValueError:
            property_name = None
        return item_id, property_name

    def _get_item_and_property_name(self, property_id):
        item_id, property_name = self._get_item_id_and_property_name(property_id)
        return self.app.session().stage().scene().get(item_id), property_name

    def _get_properties(self, item, use_entity_params=True):
        properties = None
        if use_entity_params:
            entity = item.entity()
            if entity is not None:
                # It is useful to see the entity params instead of the 
                # slop property because they have default values...
                properties = entity.get_params()

        if properties is None:
                properties = item.properties()
                
        return properties

    def _notify_update(self, item_id, **data):
        self.app.dispatch_event(
            Event(self, Event.TYPES.UPDATE, item_id, **data)
        )
        

class ChangeValueType(_PropertyCmd):
    
    def run(self, property_id, selected_property_ids, type_group, type_name):
        item, property_name = self._get_item_and_property_name(property_id)

        type_name = type_group and type_group+'.'+type_name or type_name
        
        properties = self._get_properties(item)
        value = properties.get(property_name, None)
        session = item.scene().stage().session()
        new_type = session.get_value_type(type_name)
        new_value = session.convert_value(value, new_type)
        
        self.app.cmds.item.set_properties(item.path(), [], **{property_name: new_value})


class GetValue(_PropertyCmd):

    def run(self, property_id, selected_property_ids):
        item, property_name = self._get_item_and_property_name(property_id)

        properties = self._get_properties(item)
        value = properties.get(property_name, None)
        self._result = repr(value)


class SetValue(_PropertyCmd):

    def run(self, property_id, selected_property_ids, value):
        item, property_name = self._get_item_and_property_name(property_id)
        value = self.app.session().interpret_value(value)
        self.app.cmds.item.set_properties(item.path(), [], **{property_name: value})


class PropertyCmds(CmdCollection):
    change_value_type = ChangeValueType
    get_value = GetValue
    set_value = SetValue
