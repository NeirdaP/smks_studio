from vrak.entities.vrak_entities.shadnet import SN_BaseEntity
from vrak.entities._base_entities import Param


class Nodal_Plug(SN_BaseEntity):

    entity = Param(None)

    def get_plugin(self, scene, cook_context):
        entity_plugin = None
        if self.entity:
            entity = self.get_entity_from_path(cook_context.app, self.entity)
            try:
                entity_plugin = entity.get_plugin(scene, cook_context)
            except scene.DuplicateNameError as err:
                plugin = scene._objects[err.plugin_name]
                return plugin
        return entity_plugin
