'''



'''
import fnmatch
import hashlib
import random 
import json

from slop.app.input import Input

from vrak.entities._base_entities import Geom, Light, Shader, Util
from vrak.entities._base_entities import Param, ChoiceParam, BoolParam

from vrak.entities.vrak_entities.factory import VRAKToolsFactory
from vrak.entities.value_types import AColor, Color, Transform, Matrix, Vector


class YetiTweak(Geom):
    targets = Param()
    density = Param()
    width = Param()
    cache_file = Param()
    length = Param(None)

    def get_report(self, app):
        report = super(IgnorePartitions, self).get_report(app)
        report += '<br>'.join((
            'Allow to access yeti render options.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            '.'
        ))
        return report


    def get_nodes(self, cook_context, patterns):

        with cook_context.log_section('Finding target nodes.'):
            nodes = None # cache of node plugins
            plugins = []
            patterns = self._get_patterns(patterns)
            for pattern in patterns:
                matching_nodes = []
                with cook_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                        nodes = selector.get_selected_nodes(cook_context)
                        matching_nodes = [ node.get('geometry') for node in nodes ]
                    else:
                        if nodes is None:
                            nodes = cook_context.get_vray().utils.findByType('pgYetiVRay')
                        matching_nodes = [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)
            return plugins

    def cook(self, cook_context):

        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return

        nodes = self.get_nodes(cook_context, targets)

        if nodes:
            for node in nodes:
                cook_context.log('Applying yeti tweaks on node %s'%node.name())
                if not self.density:
                    cook_context.log('No density value to set. Skipping...')
                else:
                    node.set('density', self.density)
                if not self.width:
                    cook_context.log('No width value to set. Skipping...')
                else:
                    node.set('width', self.width)
                if not self.cache_file:
                    cook_context.log('No width value to set. Skipping...')
                else:
                    node.set('file', self.cache_file)
                if self.length is None:
                    cook_context.log('No width value to set. Skipping...')
                else:
                    node.set('length', self.length)