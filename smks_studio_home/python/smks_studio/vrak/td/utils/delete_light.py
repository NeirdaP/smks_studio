'''



'''
import fnmatch
import hashlib
import random
import json

from slop.app.input import Input

from vrak.entities._base_entities import GeomWithTargets, Light, Shader, Util
from vrak.entities._base_entities import Param, ChoiceParam, BoolParam

from vrak.entities.vrak_entities.factory import VRAKToolsFactory
from vrak.entities.value_types import AColor, Color, Transform, Matrix, Vector

class Delete_Light(GeomWithTargets):
    targets = Param('')

    def pre_cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No target set. Skipping...')
            return

        with cook_context.log_section('Finding targetable lights.'):
            lights = cook_context.get_vray().utils.findByType('Light*')
            sun = cook_context.get_vray().utils.findByType('SunLight')
            direct = cook_context.get_vray().utils.findByType('MayaLightDirect')
            nodes = sun+lights+direct

        # TODO: this code should be in a base class so that it does not duplicated the ShaderAssign code!
        with cook_context.log_section('Finding target nodes.'):
            # nodes = None  # cache of node plugins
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
            with cook_context.log_section('Deleting %d nodes.', len(plugins)):
                for node_plugin in plugins:
                    try:
                        geom = node_plugin.get('geometry')
                        cook_context.get_vray().utils.delete(geom.name())
                    except Exception, err:
                        cook_context.log('Warning: could not delete %r: %s', node_plugin.name(), err)
                    try:
                        cook_context.get_vray().utils.delete(node_plugin.name())
                    except Exception, err:
                        cook_context.log('Warning: could not delete %r: %s', node_plugin.name(), err)
        else:
            cook_context.log('No target node found to delete.')