'''
SettingsEnvironment vraySettingsEnvironment {
  bg_tex=AColor(1, 1, 1, 1);
  gi_tex=AColor(0, 0, 0, 1);
  reflect_tex=AColor(0, 0, 0, 1);
  refract_tex=AColor(0, 0, 0, 1);
  environment_volume=List(
    VRayToon1
  );
  num_environment_objects=0;
}

VolumeVRayToon VRayToon1 {
  lineColor=Color(0, 0, 0);
  widthType=0;
  lineWidth=7.625899;
  opacity=1;
  compensateExposure=0;
  hideInnerEdges=0;
  normalThreshold=0.7;
  overlapThreshold=0.95;
  doSecondaryRays=0;
  traceBias=0.2;
  excludeList=List(
    hair_baseShape@node
  );
  excludeType=1;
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

class Toon_Outline(UtilWithTargets):

    lineColor = Param(Color(0, 0, 0))
    widthType = Param(0)
    lineWidth = Param(1.5)
    opacity = Param(1)
    compensateExposure = BoolParam(False)
    hideInnerEdges = BoolParam(False)
    normalThreshold = Param(0.7)
    overlapThreshold = Param(0.95)
    doSecondaryRays = BoolParam(False)
    traceBias = Param(0.2)
    target_mode = BoolParam(True)
    targets = Param('')

    def create_toon(self, cook_context, prefix, plugins):
        toon = cook_context.get_vray().utils.create('VolumeVRayToon', prefix + '_VRayToon')
        toon.set('lineColor', self.lineColor.to_vray())
        toon.set('widthType', self.widthType)
        toon.set('lineWidth', self.lineWidth)
        toon.set('opacity', self.opacity)
        toon.set('compensateExposure', self.compensateExposure)
        toon.set('hideInnerEdges', self.hideInnerEdges)
        toon.set('normalThreshold', self.normalThreshold)
        toon.set('overlapThreshold', self.overlapThreshold)
        toon.set('doSecondaryRays', self.doSecondaryRays)
        toon.set('traceBias', self.traceBias)
        toon.set('excludeList', plugins)
        toon.set('excludeType', self.target_mode)
        return toon

    def cook(self, exec_context):
        targets = self.targets
        if not targets:
            exec_context.log('No target set. Skipping...')
            return

        with exec_context.log_section('Finding target nodes.'):
            nodes = None  # cache of node plugins
            plugins = []
            patterns = self._get_patterns(targets)
            for pattern in patterns:
                matching_nodes = []
                with exec_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(exec_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(exec_context)
                    else:
                        if nodes is None:
                            nodes = exec_context.get_vray().utils.findByType('Node')
                        matching_nodes = [node for node in nodes if fnmatch.fnmatch(node.name(), pattern)]
                    if exec_context.verbose():
                        for node in matching_nodes:
                            exec_context.debug_log(node.name())
                plugins.extend(matching_nodes)

        if plugins:
            exec_context.debug_log('>>Applying toon to %s nodes.', len(plugins))
            prefix = self.eid+('__VRAK_Toon_')
            volume_plugin = self.create_toon(exec_context, prefix, plugins)
            environment = exec_context.get_vray().utils.findByType('SettingsEnvironment')
            environment_volume = environment[0].get('environment_volume')
            if not environment_volume:
                environment_volume = [volume_plugin]
            else:
                environment_volume.append(volume_plugin)
            environment[0].set('environment_volume', environment_volume)

        else:
            exec_context.log('No target node found.')
