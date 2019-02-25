'''

RenderChannelObjectSelect vrayRE_Object_select {
  name="objectSelect";
  id=0;
  ids=ListInt(
    5,7);
  use_mtl_id=0;
  affect_matte_objects=1;
  consider_for_aa=0;
  invert_selection=0;
}

'''
import fnmatch
import hashlib
import random

from slop.app.input import Input

from vrak.entities._base_entities import Geom, Light, Shader, UtilWithTargets
from vrak.entities._base_entities import Param, ChoiceParam, BoolParam

from vrak.entities.vrak_entities.factory import VRAKToolsFactory
from vrak.entities.value_types import AColor, Color, Transform, Matrix, Vector

from vrak.entities.vrak_entities import shaders  # needed to declare the entity types in the factories
from vrak.entities.vrak_entities import shadnet  # needed to declare the entity types in the factories
from vrak.entities.vrak_entities import group  # needed to declare the entity types in the factories
from vrak.entities.vrak_entities import lights  # needed to declare the entity types in the factories
from vrak.entities.vrak_entities import render  # needed to declare the entity types in the factories
from vrak.entities.vrak_entities import selectors  # needed to declare the entity types in the factories
from vrak.entities.vrak_entities import alembic  # needed to declare the entity types in the factories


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
            cook_context.log('No target set. Skipping...')
            return

        with cook_context.log_section('Finding target nodes.'):
            nodes = None  # cache of node plugins
            plugins = []
            patterns = self._get_patterns(targets)
            for pattern in patterns:
                matching_nodes = []
                with cook_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(cook_context)
                    else:
                        if nodes is None:
                            nodes = cook_context.get_vray().utils.findByType('Node')
                        matching_nodes = [node for node in nodes if fnmatch.fnmatch(node.name(), pattern)]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)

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
