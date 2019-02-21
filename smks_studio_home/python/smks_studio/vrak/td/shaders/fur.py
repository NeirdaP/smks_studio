
from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color, AColor
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class FurShader(Shader):

    transparency = Param(Color(0.65, 0.65, 0.65))

    def get_report(self, app):
        ret = super(FurShader, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p><span style="text-decoration: underline;"><span style="font-size: medium;"><strong>FurShader</strong></span></span></p>
<p>&nbsp;</p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Simple white hair material.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">No maps.</span></p>
        '''
        return ret

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):
        #--- Converting Material to python script
    
        scene = VRScene()

        #--- Declaration
        VRSceneObject(scene, 'BRDFHair3', 'fur_vr_MtlHair')
        VRSceneObject(scene, 'MtlSingleBRDF', 'fur_vr_MtlHair@mtlsingle')
        VRSceneObject(scene, 'MtlRenderStats', 'fur_vr_MtlStats@renderStats')

        #--- Configuration
        scene['fur_vr_MtlHair'].set(
            diffuse_amount=1.0,
            diffuse_color=vray.color.Color(0.9, 0.9, 0.9),
            light_multiplier=1.0,
            opaque_for_gi=1,
            opaque_for_shadows=1,
            overall_color=vray.color.Color(0.900000, 0.900000, 0.900000),
            primary_glossiness=0.8999999761581421,
            primary_specular=vray.color.Color(0.0, 0.0, 0.0),
            primary_specular_amount=0.25,
            secondary_glossiness=0.800000011920929,
            secondary_lock_to_transmission=1,
            secondary_specular=vray.color.Color(0.0, 0.0, 0.0),
            secondary_specular_amount=1.0,
            simplify_for_gi=1,
            transmission=vray.color.Color(0.0, 0.0, 0.0),
            transmission_amount=1.0,
            transmission_glossiness_length=0.949999988079071,
            transmission_glossiness_width=0.8500000238418579,
            transparency=self.transparency.to_vray(),
            use_cached_gi=1,
        )
        scene['fur_vr_MtlHair@mtlsingle'].set(
            allow_negative_colors=1,
            brdf=scene['fur_vr_MtlHair'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['fur_vr_MtlStats@renderStats'].set(
            base_mtl=scene['fur_vr_MtlHair@mtlsingle'],
            camera_visibility=1,
            gi_visibility=0,
            reflections_visibility=0,
            refractions_visibility=0,
            shadows_receive=0,
            shadows_visibility=0,
            visibility=1.0,
        )
        
        return scene
    
    def _get_plugin(self, cook_context, name):
        if self._vrscene is None:
            with cook_context.log_section('Create Python VRay Scene %r', self.eid):
                self._vrscene = self._create_vrscene(cook_context.get_vray())
        try:
            plugin = self._vrscene[name].plugin(self.eid.replace('/', '__'), cook_context.get_vray())
        except KeyError:
            raise KeyError('Unknown plugin %r in %r'%(name, self.eid))
        return plugin

    def get_material_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'fur_vr_MtlStats@renderStats')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'fur_vr_MtlHair')