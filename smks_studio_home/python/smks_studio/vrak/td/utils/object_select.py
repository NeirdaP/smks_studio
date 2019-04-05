from vrak.entities._base_entities import UtilWithTargets
from vrak.entities._base_entities import Param, BoolParam

from vrak.entities.vrak_entities.factory import VRAKToolsFactory


@VRAKToolsFactory.register
class ObjectSelect(UtilWithTargets):
    name = Param()
    targets = Param('')
    affect_matte_objects = BoolParam(True)
    consider_for_aa = BoolParam(False)
    invert_selection = BoolParam(False)

    def get_report(self, app):
        report = super(ObjectSelect, self).get_report(app)
        report += '<br>'.join((
            'Assigns an object id to some (vray) Nodes or their connected material.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            'If the <b>object_id</b> parameter is "AUTO", the ID is generated from the node name. If not, it must be an int.',
            'If the <b>object_id</b> parameter is an int and the <b>auto_increment</b> parameter is not False, the id will be '
            'incremented for each node.'
            '',
            'If the <b>set_material_id</b> parameter is not False, the id is set on the material instead of the node. (And the '
            'material name is used to generate "AUTO" ids).'
        ))
        return report

    def post_cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return
        plugins = self.get_nodes_from_pattern(cook_context, targets)

        if plugins:
            self._material_id_plugin_affected = set()
            param_name = 'objectID'
            ids = []

            with cook_context.log_section('Setting Object ID on %d nodes.', len(plugins)):
                for node_plugin in plugins:
                    try:
                        ids.append(node_plugin.get(param_name))

                    except Exception, err:
                        cook_context.log('Warning: could not set object id on %r: %s', node_plugin.name(), err)
                cook_context.log('Activating object select for ids %r'%ids)
            obj_sel_current = cook_context.get_vray().utils.findByType('RenderChannelObjectSelect')
            # obj_select_element_name = 'vrak_object_select_' + str(len(obj_sel_current) + 1)
            obj_select_element_name = 'vrak_objsel_'+str(self.name)
            obj_select_element = cook_context.get_vray().utils.create('RenderChannelObjectSelect', obj_select_element_name)
            obj_select_element.set('name', obj_select_element_name)
            obj_select_element.set('ids', ids)
            obj_select_element.set('use_mtl_id', 0)
            obj_select_element.set('affect_matte_objects', self.affect_matte_objects)
            obj_select_element.set('consider_for_aa', self.consider_for_aa)
            obj_select_element.set('invert_selection', self.invert_selection)

        else:
            cook_context.log('No target node found.')
