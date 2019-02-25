'''


'''

from vrak.entities.vrak_entities.maya_to_vrak import VRScene, VRSceneObject

from ..._base_entities import Shader
from ..factory import VRAKShadersFactory

@VRAKShadersFactory.register
class PWorldShader(Shader):

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):        
        scene = VRScene()
        
        #--- Declaration
        VRSceneObject(scene, 'BRDFLight', 'XTRAPASS__PWORLD_ss@light_brdf')
        VRSceneObject(scene, 'TexAColorOp', 'XTRAPASS__PWORLD_ss@light_brdf@color')
        VRSceneObject(scene, 'MtlSingleBRDF', 'XTRAPASS__PWORLD_ss@material')
        VRSceneObject(scene, 'MayaMtlMatte', 'XTRAPASS__PWORLD_ss@matte')
        VRSceneObject(scene, 'TexAColorOp', 'XTRAPASS__PWORLD_ss@matte_color')
        VRSceneObject(scene, 'TexAColorOp', 'XTRAPASS__PWORLD_ss@matte_transp')
        VRSceneObject(scene, 'TexSampler', 'XTRAPASS__P_si')
        VRSceneObject(scene, 'TexVectorToColor', 'XTRAPASS__P_si_point@vectorToColor')
        
        #--- Configuration
        scene['XTRAPASS__PWORLD_ss@light_brdf'].set(
            channels=[],
            color=scene['XTRAPASS__PWORLD_ss@light_brdf@color'],
            colorMultiplier=1.0,
            compensateExposure=None,
            doubleSided=1,
            emitOnBackSide=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
        )
        scene['XTRAPASS__PWORLD_ss@light_brdf@color'].set(
            alpha=None,
            blue=None,
            color_a=scene['XTRAPASS__P_si_point@vectorToColor']['color'],
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=1.0,
            result_b=None,
            sum=None,
        )
        scene['XTRAPASS__PWORLD_ss@material'].set(
            allow_negative_colors=1,
            brdf=scene['XTRAPASS__PWORLD_ss@light_brdf'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['XTRAPASS__PWORLD_ss@matte'].set(
            alpha_transparency=scene['XTRAPASS__PWORLD_ss@matte_transp']['intensity'],
            base_mtl=scene['XTRAPASS__PWORLD_ss@material'],
            matte_opacity=scene['XTRAPASS__PWORLD_ss@matte_color']['intensity'],
            mode=3,
        )
        scene['XTRAPASS__PWORLD_ss@matte_color'].set(
            alpha=None,
            blue=None,
            color_a=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )
        scene['XTRAPASS__PWORLD_ss@matte_transp'].set(
            alpha=None,
            blue=None,
            color_a=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )
        scene['XTRAPASS__P_si'].set(
            camToWorld=None,
            cameraFarClipPlane=None,
            cameraNearClipPlane=None,
            facing_ratio=None,
            flipped_normal=None,
            frame_time=None,
            gnormal=None,
            material_id=None,
            normal=None,
            normalCamera=None,
            normalObject=None,
            normalReference=None,
            object_id=None,
            parent_object_id=None,
            path_length=None,
            pixelCenter=None,
            point=None,
            pointCamera=None,
            pointObject=None,
            pointReference=None,
            rayDirection=None,
            ray_depth=None,
            ray_time=None,
            tangentUCamera=None,
            tangentVCamera=None,
            uvCoord=None,
            view_dir=None,
        )
        scene['XTRAPASS__P_si_point@vectorToColor'].set(
            color=None,
            input=scene['XTRAPASS__P_si']['point'],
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
        return self._get_plugin(cook_context, 'XTRAPASS__PWORLD_ss@material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'XTRAPASS__P_si_point@vectorToColor')




@VRAKShadersFactory.register
class PCamShader(Shader):

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):        
        scene = VRScene()
        
        #--- Declaration
        VRSceneObject(scene, 'BRDFLight', 'XTRAPASS__PCAM_ss@light_brdf')
        VRSceneObject(scene, 'TexAColorOp', 'XTRAPASS__PCAM_ss@light_brdf@color')
        VRSceneObject(scene, 'MtlSingleBRDF', 'XTRAPASS__PCAM_ss@material')
        VRSceneObject(scene, 'MayaMtlMatte', 'XTRAPASS__PCAM_ss@matte')
        VRSceneObject(scene, 'TexAColorOp', 'XTRAPASS__PCAM_ss@matte_color')
        VRSceneObject(scene, 'TexAColorOp', 'XTRAPASS__PCAM_ss@matte_transp')
        VRSceneObject(scene, 'TexSampler', 'XTRAPASS__P_si')
        VRSceneObject(scene, 'TexVectorToColor', 'XTRAPASS__P_si_pointCamera@vectorToColor')
        
        #--- Configuration
        scene['XTRAPASS__PCAM_ss@light_brdf'].set(
            channels=[],
            color=scene['XTRAPASS__PCAM_ss@light_brdf@color'],
            colorMultiplier=1.0,
            compensateExposure=None,
            doubleSided=1,
            emitOnBackSide=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
        )
        scene['XTRAPASS__PCAM_ss@light_brdf@color'].set(
            alpha=None,
            blue=None,
            color_a=scene['XTRAPASS__P_si_pointCamera@vectorToColor']['color'],
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=1.0,
            result_b=None,
            sum=None,
        )
        scene['XTRAPASS__PCAM_ss@material'].set(
            allow_negative_colors=1,
            brdf=scene['XTRAPASS__PCAM_ss@light_brdf'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['XTRAPASS__PCAM_ss@matte'].set(
            alpha_transparency=scene['XTRAPASS__PCAM_ss@matte_transp']['intensity'],
            base_mtl=scene['XTRAPASS__PCAM_ss@material'],
            matte_opacity=scene['XTRAPASS__PCAM_ss@matte_color']['intensity'],
            mode=3,
        )
        scene['XTRAPASS__PCAM_ss@matte_color'].set(
            alpha=None,
            blue=None,
            color_a=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )
        scene['XTRAPASS__PCAM_ss@matte_transp'].set(
            alpha=None,
            blue=None,
            color_a=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )
        scene['XTRAPASS__P_si'].set(
            camToWorld=None,
            cameraFarClipPlane=None,
            cameraNearClipPlane=None,
            facing_ratio=None,
            flipped_normal=None,
            frame_time=None,
            gnormal=None,
            material_id=None,
            normal=None,
            normalCamera=None,
            normalObject=None,
            normalReference=None,
            object_id=None,
            parent_object_id=None,
            path_length=None,
            pixelCenter=None,
            point=None,
            pointCamera=None,
            pointObject=None,
            pointReference=None,
            rayDirection=None,
            ray_depth=None,
            ray_time=None,
            tangentUCamera=None,
            tangentVCamera=None,
            uvCoord=None,
            view_dir=None,
        )
        scene['XTRAPASS__P_si_pointCamera@vectorToColor'].set(
            color=None,
            input=scene['XTRAPASS__P_si']['pointCamera'],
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
        return self._get_plugin(cook_context, 'XTRAPASS__PCAM_ss@material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'XTRAPASS__P_si_pointCamera@vectorToColor')
    
    