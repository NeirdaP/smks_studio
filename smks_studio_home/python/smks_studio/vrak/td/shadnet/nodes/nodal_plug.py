from vrak.entities.vrak_entities.shadnet import SN_BaseEntity
from vrak.entities._base_entities import Param


class Nodal_Plug(SN_BaseEntity):

    entity = Param(None)

    def get_plugin(self, scene, cook_context):

        if self.entity is not None:
            entity = self.get_entity_from_path(cook_context.app, self.entity)
            try:
                entity_plugin = entity.get_plugin(scene, cook_context)
            except scene.DuplicateNameError, err:
                print "----> Already exising plugin !",
                print "----> err", err
                plugin = scene._objects[err.plugin_name]
                print plugin
                print 'PLUGGED +:'
                #print scene.to_script()
                return plugin
            else:
                print 'PLUGGED FIRST:'
                #print scene.to_script()
            print "----> entity.eid", entity.eid

        return entity_plugin