
from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color, AColor
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class LashesShader(Shader):

    diffuse_color = Param(Color(0, 0, 0))
    specular_color = Param(Color(0.048000, 0.048000, 0.048000))

    def get_report(self, app):
        ret = super(LashesShader, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p><span style="text-decoration: underline;"><span style="font-size: medium;"><strong>LashesShader</strong></span></span></p>
<p>&nbsp;</p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Simple hair material.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">No transparency.</span></p>
        '''
        return ret

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):
        #--- Converting Material to python script
    
        scene = VRScene()

        #--- Declaration
        VRSceneObject(scene, 'BRDFHair3', 'lashes_vr_MtlHair')
        VRSceneObject(scene, 'MtlSingleBRDF', 'lashes_vr_MtlHair@mtlsingle')

        #--- Configuration
        scene['lashes_vr_MtlHair'].set(
            diffuse_amount=1.0,
            diffuse_color=self.diffuse_color.to_vray(),
            light_multiplier=1.0,
            opaque_for_gi=0,
            opaque_for_shadows=0,
            overall_color=vray.color.Color(0.900000, 0.900000, 0.900000),
            primary_glossiness=0.800000011920929,
            primary_specular=self.specular_color.to_vray(),
            primary_specular_amount=0.25,
            secondary_glossiness=0.5,
            secondary_lock_to_transmission=1,
            secondary_specular=vray.color.Color(0.000000, 0.000000, 0.000000),
            secondary_specular_amount=1.0,
            simplify_for_gi=1,
            transmission=vray.color.Color(0.000000, 0.000000, 0.000000),
            transmission_amount=1.0,
            transmission_glossiness_length=0.949999988079071,
            transmission_glossiness_width=0.8500000238418579,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            use_cached_gi=1,
        )
        scene['lashes_vr_MtlHair@mtlsingle'].set(
            allow_negative_colors=1,
            brdf=scene['lashes_vr_MtlHair'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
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
        return self._get_plugin(cook_context, 'lashes_vr_MtlHair')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'lashes_vr_MtlHair@mtlsingle')