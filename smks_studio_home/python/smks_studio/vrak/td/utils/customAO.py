import fnmatch
from slop.app.input import Input

from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import AColor
from vrak.entities._base_entities import Param, ChoiceParam, BoolParam, EntityWithTargets
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

@VRAKShadersFactory.register
class customAmbientOcclusion(VrayShadingNetwork, EntityWithTargets):
    _PLUGINS = {
        'light_brdf': 'BRDFLight',
        'texture': 'TexAColorOp',
        'dirt': 'TexDirt',
        'material': 'MtlSingleBRDF',
        'matte': 'MayaMtlMatte',
        'matte_color': 'TexAColorOp',
        'matte_transp': 'TexAColorOp',
    }
    _QUALITY_NAMES = ['Fast&Dirty', 'Fast', 'Ok', 'Good', 'Clean&Slow']
    _QUALITY_VALUES = [4, 8, 16, 32, 64]
    
    _RADIUS_NAMES = ['Tiny', 'Small', 'Normal', 'Wide', 'Your Sister']
    _RADIUS_VALUES = [2, 10, 20, 80, 180]
    
    quality = ChoiceParam(_QUALITY_NAMES, _QUALITY_NAMES[3])
    radius = ChoiceParam(_RADIUS_NAMES, _RADIUS_NAMES[2])
    targets = Param()
    ignore_for_gi = BoolParam(True)
    consider_same_object_only = BoolParam(False)
    invert_normal = BoolParam(False)
    double_sided = BoolParam(False)
    work_with_transparency = BoolParam(False)
    ignore_self_occlusion = BoolParam(False)
    mode = Param(0)
    environment_occlusion = BoolParam(False)
    affect_reflection_elements = BoolParam(False)
    glossiness = BoolParam(True)
    render_nodes_inclusive = BoolParam(False)
    affect_result_nodes_inclusive = BoolParam(False)

    def create_shading(self, exec_context):
        with exec_context.log_section('Creating Selector'):
            app = exec_context.app
            path = self.eid  # should be in VRAKEntity

            inputs = Input('Create Selector')
            inputs.add_field('Selector patterns', 'str', '*')
            inputs.add_button('Create and Connect', 1)
            inputs.add_button('Cancel', 0)
            inputs = exec_context.get_inputs(inputs)
            if not inputs.result:
                return
            targets = inputs.get_value('Selector patterns')
            parent_path, name = path.rsplit('/', 1)
            # Create the ShaderAssign and the Selector:
            assigner = self._create_shading(app, parent_path, targets)

            # Connect the shader with the ShaderAssign
            app.cmds.ctrl.opinions.refresh(assigner, [path, assigner])
            app.cmds.ctrl.scenes.refresh(assigner, [path, assigner])

    @VrayShadingNetwork.exec_name
    def create_selector(self, exec_context):
        EntityWithTargets.create_selector(self, exec_context)

    def _create_selector(self, app, path, targets):
        EntityWithTargets._create_selector(self, app, path, targets)

    def _create_shading(self, app, path, targets):
        VrayShadingNetwork._create_selector(self, app, path, targets)

    def _get_quality(self):
        q_name = self.quality
        return dict(zip(self._QUALITY_NAMES, self._QUALITY_VALUES))[q_name]
        
    def _get_radius(self):
        r_name = self.radius
        return dict(zip(self._RADIUS_NAMES, self._RADIUS_VALUES))[r_name]
    
    def _create_texture(self, cook_context):

      with cook_context.log_section('Finding target nodes.'):
        nodes = None # cache of node plugins
        plugins = []
        patterns = self._get_patterns(self.targets)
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
                  matching_nodes = [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
              if cook_context.verbose():
                  for node in matching_nodes:
                      cook_context.debug_log(node.name())
          plugins.extend(matching_nodes)

        print 'plugins :::', plugins

        vray = cook_context.get_vray()
        
        quality = self._get_quality()
        radius = self._get_radius()
        
        dirt = self._create(
            vray, 'dirt',
            white_color=AColor(1, 1, 1, 1).to_vray(),
            black_color=AColor(0, 0, 0, 1).to_vray(),
            radius=radius,
            distribution=1,
            falloff=1,
            subdivs=quality,
            bias_x=0,
            bias_y=0,
            bias_z=0,
            ignore_for_gi=self.ignore_for_gi,
            consider_same_object_only=self.consider_same_object_only,
            invert_normal=self.invert_normal,
            double_sided=self.double_sided,
            work_with_transparency=self.work_with_transparency,
            ignore_self_occlusion=self.ignore_self_occlusion,
            mode=self.mode,
            environment_occlusion=self.environment_occlusion,
            affect_reflection_elements=self.affect_reflection_elements,
            glossiness=self.glossiness,
            render_nodes=plugins,
            render_nodes_inclusive=self.render_nodes_inclusive,
            affect_result_nodes_inclusive=self.affect_result_nodes_inclusive,
        )
        
        self._create(
            vray, 'texture',
            color_a=dirt,
            result_alpha=1,
        )

    def _create_plugins(self, cook_context):
        if 'texture' not in self._plugins:
            self._create_texture(cook_context)
        
        vray = cook_context.get_vray()

        light_brdf = self._create(
            vray, 'light_brdf',
            color=self._plugins['texture'],
            transparency=AColor(0, 0, 0, 1).to_vray(),
            doubleSided=1,
            channels=[],
        )
        
        material = self._create(
            vray, 'material',
            brdf=light_brdf,
            allow_negative_colors=1,
        )
        
        matte_color = self._create(
            vray, 'matte_color',
            color_a=AColor(1,1,1,1).to_vray()
        )
        
        matte_transp = self._create(
            vray, 'matte_transp',
            color_a=AColor(0,0,0,1).to_vray()
        )
        
        matte = self._create(
            vray, 'matte',
            mode=3,
            base_mtl=material,
            matte_opacity=matte_color.output('intensity'),
            alpha_transparency=matte_transp.output('intensity'),
        )
        
    def get_material_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'matte')
    
    def get_texture_plugin(self, cook_context):
        # Let's not creat all if not requested yet:
        if not 'AO_VRayDirt' in self._plugins:
            self._create_texture(cook_context)
        return self._get_plugin(cook_context, 'texture')
    
