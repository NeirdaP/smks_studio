from vrak.entities._base_entities import Geom


class ForceRaytrace(Geom):

    def cook(self, cook_context):
        nodes = cook_context.get_vray().utils.findByType('BRDFSSS2Complex')
        if nodes:
            for node in nodes:
                cook_context.log('Force prepass mode to raytrace on node %s' % node.name())
                node.set('geometry_based_sampling', 2)
