
from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color, AColor
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class ChromeShader(Shader):

    color = Param(Color( 1, 1, 1 ))

    def get_report(self, app):
        ret = super(ChromeShader, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p><span style="text-decoration: underline;"><span style="font-size: medium;"><strong>Chrome Shader</strong></span></span></p>
<p>&nbsp;</p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Simple chrome material.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">No parameters.</span></p>
        '''
        return ret

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):
        #--- Converting Material to python script
    
        scene = VRScene()

        #--- Declaration
        VRSceneObject(scene, 'BRDFLayered', 'CHROME@brdflayered')
        VRSceneObject(scene, 'BRDFDiffuse', 'CHROME@diffuse')
        VRSceneObject(scene, 'MtlSingleBRDF', 'CHROME@material')
        VRSceneObject(scene, 'BRDFMirror', 'CHROME@mirror')
        VRSceneObject(scene, 'MayaGamma', 'gammaCorrect18')

        #--- Configuration
        scene['CHROME@brdflayered'].set(
            additive_mode=None,
            brdfs=[scene['CHROME@mirror'], scene['CHROME@diffuse']],
            channels=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            weights=None,
        )
        scene['CHROME@diffuse'].set(
            color=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=scene['gammaCorrect18']['color'],
            color_tex_alpha_as_transparency=None,
            color_tex_mult=1.0,
            roughness=0.0,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex_mult=1.0,
            use_irradiance_map=1,
        )
        scene['CHROME@material'].set(
            allow_negative_colors=1,
            brdf=scene['CHROME@brdflayered'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['CHROME@mirror'].set(
            affect_alpha=0,
            back_side=0,
            color=self.color,
            color_tex=self.color,
            color_tex_mult=1.0,
            cutoff=0.009999999776482582,
            reflect_dim_distance=100.0,
            reflect_dim_distance_falloff=0.0,
            reflect_dim_distance_on=0,
            reflect_exit_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            trace_depth=5,
            trace_reflections=1,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex_mult=1.0,
        )
        scene['gammaCorrect18'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=vray.color.Color(0.000000, 0.000000, 0.000000),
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
        return self._get_plugin(cook_context, 'CHROME@material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'CHROME@diffuse')