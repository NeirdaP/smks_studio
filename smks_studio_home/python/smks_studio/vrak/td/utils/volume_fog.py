'''

MtlSingleBRDF VRayMtl1@material {
  brdf=VRayMtl1@brdflayered;
  double_sided=1;
  allow_negative_colors=1;
}

EnvironmentFog VRayEnvironmentFog1 {
  gizmos=List(
  );
  color=Color(0.85, 0.85, 0.85);
  emission=Color(0, 0, 0);
  emission_mult=1;
  distance=10;
  density=1;
  subdivs=8;
  height=100;
  yup=1;
  deep_output=0;
  ior=1;
  fade_out_mode=0;
  fade_out_radius=0;
  per_object_fade_out_radius=0;
  scatter_gi=0;
  scatter_bounces=1;
  simplify_gi=0;
  step_size=1;
  max_steps=1000;
  tex_samples=4;
  cutoff_threshold=0.001;
  light_mode=1;
  affect_background=1;
  affect_reflections=1;
  affect_refractions=1;
  affect_shadows=1;
  affect_gi=1;
  affect_camera=1;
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

@VRAKToolsFactory.register
class Volume_material(UtilWithTargets):
    fog_color = Param(Color(0.85, 0.85, 0.85))
    emission = Param(Color(0, 0, 0))
    emission_mult = Param(1)
    distance = Param(100)
    density = Param(1)
    height = Param(1000)
    scatter_gi = Param(0)
    scatter_bounces = Param(1)
    affect_background = Param(1)
    affect_reflections = Param(1)
    affect_refractions = Param(1)
    affect_shadows = Param(1)
    affect_gi = Param(1)
    affect_camera = Param(1)
    targets = Param('')

    def get_report(self, app):
        report = super(Volume_material, self).get_report(app)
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

    def create_volume_plugin(self, cook_context, prefix):
        fog = cook_context.get_vray().utils.create('EnvironmentFog', prefix+'_EnvironmentFog')
        fog.set('color', self.fog_color.to_vray())
        fog.set('emission', self.emission.to_vray())
        fog.set('emission_mult', self.emission_mult)
        fog.set('distance', self.distance)
        fog.set('density', self.density)
        fog.set('subdivs', 8)
        fog.set('height', self.height)
        fog.set('yup', 1)
        fog.set('deep_output', 0)
        fog.set('ior', 1)
        fog.set('fade_out_mode', 0)
        fog.set('fade_out_radius', 0)
        fog.set('per_object_fade_out_radius', 0)
        fog.set('scatter_gi', self.scatter_gi)
        fog.set('scatter_bounces',self.scatter_bounces)
        fog.set('simplify_gi', 1)
        fog.set('step_size', 1)
        fog.set('max_steps', 1000)
        fog.set('tex_samples', 4)
        fog.set('cutoff_threshold', 0.001)
        fog.set('light_mode', 1)
        fog.set('affect_background', self.affect_background)
        fog.set('affect_reflections', self.affect_reflections)
        fog.set('affect_refractions', self.affect_refractions)
        fog.set('affect_shadows', self.affect_shadows)
        fog.set('affect_gi', self.affect_gi)
        fog.set('affect_camera', self.affect_camera)

        return fog

    def create_dummy_material(self, cook_context, prefix):
        mat = cook_context.get_vray().utils.create('MtlSingleBRDF', prefix + '_MtlSingleBRDF')
        brdf = cook_context.get_vray().utils.create('BRDFDiffuse', prefix + '_BRDFDiffuse')
        brdf.set('transparency', cook_context.get_vray().utils.Color(1, 1, 1))
        mat.set('brdf', brdf)
        return mat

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
            exec_context.debug_log('>>Applying volume material to %s nodes.', len(plugins))
            prefix = self.eid+('__VRAK_Vol_')
            volume_plugin = self.create_volume_plugin(exec_context, prefix)
            dummy_material = self.create_dummy_material(exec_context, prefix)
            for node_plugin in plugins:
                node_plugin.set('material', dummy_material)
                node_plugin.set('volume', volume_plugin)
        else:
            exec_context.log('No target node found.')