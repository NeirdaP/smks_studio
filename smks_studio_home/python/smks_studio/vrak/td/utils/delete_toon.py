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

class Delete_Toon(GeomWithTargets):
    targets = Param('')

    def cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No target set. Skipping...')
            return
        # TODO: this code should be in a base class so that it does not duplicated the ShaderAssign code!
        with cook_context.log_section('Finding target nodes.'):
            nodes = None  # cache of node plugins
            if nodes is None:
                nodes = cook_context.get_vray().utils.findByType('SettingsEnvironment')

        if nodes:
            with cook_context.log_section('Deleting toon.'):
                for node_plugin in nodes:
                    try:
                        environment_volume = node_plugin.get('environment_volume')
                        new_env = []
                        i = 0
                        for env in environment_volume:
                            if not fnmatch.fnmatch(env.name(), targets):
                                print 'Keeping %s'%(env.name())
                                new_env.append(env)
                            i += 1
                        node_plugin.set('environment_volume', new_env)
                    except Exception, err:
                        cook_context.log('Warning: could not delete %r: %s', node_plugin.name(), err)
        else:
            cook_context.log('No target node found to delete.')