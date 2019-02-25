'''


'''

from vrak.entities.vrak_entities.maya_to_vrak import VRScene, VRSceneObject

from ..._base_entities import Shader
from ..factory import VRAKShadersFactory

@VRAKShadersFactory.register
class UVRefractShader(Shader):

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):
        scene = VRScene()
        
        #--- Declaration
        VRSceneObject(scene, 'TexSampler', 'XTRAPASS__RefrSamplerInfo')
        VRSceneObject(scene, 'TexVectorToColor', 'XTRAPASS__RefrSamplerInfo_normalCamera@vectorToColor')
        VRSceneObject(scene, 'TexAColorOp', 'XTRAPASS__RefrSamplerInfo_normalCamera@vectorToColor@color')
        VRSceneObject(scene, 'BRDFLight', 'XTRAPASS__UVREFRACT_ss@light_brdf')
        VRSceneObject(scene, 'TexAColorOp', 'XTRAPASS__UVREFRACT_ss@light_brdf@color')
        VRSceneObject(scene, 'MtlSingleBRDF', 'XTRAPASS__UVREFRACT_ss@material')
        VRSceneObject(scene, 'MayaMtlMatte', 'XTRAPASS__UVREFRACT_ss@matte')
        VRSceneObject(scene, 'TexAColorOp', 'XTRAPASS__UVREFRACT_ss@matte_color')
        VRSceneObject(scene, 'TexAColorOp', 'XTRAPASS__UVREFRACT_ss@matte_transp')
        VRSceneObject(scene, 'TexSetRange', 'XTRAPASS__UVsetRange')
        VRSceneObject(scene, 'Float3ToAColor', 'XTRAPASS__UVsetRange@value_float3toacolor')
        
        #--- Configuration
        scene['XTRAPASS__RefrSamplerInfo'].set(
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
        scene['XTRAPASS__RefrSamplerInfo_normalCamera@vectorToColor'].set(
            color=None,
            input=scene['XTRAPASS__RefrSamplerInfo']['normalCamera'],
        )
        scene['XTRAPASS__RefrSamplerInfo_normalCamera@vectorToColor@color'].set(
            alpha=None,
            blue=None,
            color_a=scene['XTRAPASS__RefrSamplerInfo_normalCamera@vectorToColor'],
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
        scene['XTRAPASS__UVREFRACT_ss@light_brdf'].set(
            channels=[],
            color=scene['XTRAPASS__UVREFRACT_ss@light_brdf@color'],
            colorMultiplier=1.0,
            compensateExposure=None,
            doubleSided=1,
            emitOnBackSide=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
        )
        scene['XTRAPASS__UVREFRACT_ss@light_brdf@color'].set(
            alpha=None,
            blue=None,
            color_a=scene['XTRAPASS__UVsetRange']['color'],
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
        scene['XTRAPASS__UVREFRACT_ss@material'].set(
            allow_negative_colors=1,
            brdf=scene['XTRAPASS__UVREFRACT_ss@light_brdf'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['XTRAPASS__UVREFRACT_ss@matte'].set(
            alpha_transparency=scene['XTRAPASS__UVREFRACT_ss@matte_transp']['intensity'],
            base_mtl=scene['XTRAPASS__UVREFRACT_ss@material'],
            matte_opacity=scene['XTRAPASS__UVREFRACT_ss@matte_color']['intensity'],
            mode=3,
        )
        scene['XTRAPASS__UVREFRACT_ss@matte_color'].set(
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
        scene['XTRAPASS__UVREFRACT_ss@matte_transp'].set(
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
        scene['XTRAPASS__UVsetRange'].set(
            color=None,
            newMax=vray.color.Color(1.000000, 1.000000, 0.000000),
            newMin=vray.color.Color(0.000000, 0.000000, 1.000000),
            oldMax=vray.color.Color(1.000000, 1.000000, 1.000000),
            oldMin=vray.color.Color(-1.000000, -1.000000, 0.000000),
            value=scene['XTRAPASS__UVsetRange@value_float3toacolor']['color'],
        )
        scene['XTRAPASS__UVsetRange@value_float3toacolor'].set(
            alpha=None,
            color=None,
            float1=scene['XTRAPASS__RefrSamplerInfo_normalCamera@vectorToColor@color']['red'],
            float2=scene['XTRAPASS__RefrSamplerInfo_normalCamera@vectorToColor@color']['green'],
            float3=scene['XTRAPASS__RefrSamplerInfo']['facing_ratio'],
            invert=None,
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
        return self._get_plugin(cook_context, 'XTRAPASS__UVREFRACT_ss@material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'XTRAPASS__UVsetRange')


@VRAKShadersFactory.register
class UVShader(Shader):

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):
        scene = VRScene()
        
        #--- Declaration
        VRSceneObject(scene, 'BRDFLight', 'XTRAPASS__UV_ss@light_brdf')
        VRSceneObject(scene, 'TexAColorOp', 'XTRAPASS__UV_ss@light_brdf@color')
        VRSceneObject(scene, 'MtlSingleBRDF', 'XTRAPASS__UV_ss@material')
        VRSceneObject(scene, 'MayaMtlMatte', 'XTRAPASS__UV_ss@matte')
        VRSceneObject(scene, 'TexAColorOp', 'XTRAPASS__UV_ss@matte_color')
        VRSceneObject(scene, 'TexAColorOp', 'XTRAPASS__UV_ss@matte_transp')
        VRSceneObject(scene, 'Float3ToAColor', 'XTRAPASS__UV_ss@outColor_float3toacolor')
        VRSceneObject(scene, 'TexSampler', 'samplerInfo1')
        VRSceneObject(scene, 'TexVectorToColor', 'samplerInfo1_uvCoord@vectorToColor')
        VRSceneObject(scene, 'TexAColorOp', 'samplerInfo1_uvCoord@vectorToColor@color')
        
        #--- Configuration
        scene['XTRAPASS__UV_ss@light_brdf'].set(
            channels=[],
            color=scene['XTRAPASS__UV_ss@light_brdf@color'],
            colorMultiplier=1.0,
            compensateExposure=None,
            doubleSided=1,
            emitOnBackSide=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
        )
        scene['XTRAPASS__UV_ss@light_brdf@color'].set(
            alpha=None,
            blue=None,
            color_a=scene['XTRAPASS__UV_ss@outColor_float3toacolor']['color'],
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
        scene['XTRAPASS__UV_ss@material'].set(
            allow_negative_colors=1,
            brdf=scene['XTRAPASS__UV_ss@light_brdf'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['XTRAPASS__UV_ss@matte'].set(
            alpha_transparency=scene['XTRAPASS__UV_ss@matte_transp']['intensity'],
            base_mtl=scene['XTRAPASS__UV_ss@material'],
            matte_opacity=scene['XTRAPASS__UV_ss@matte_color']['intensity'],
            mode=3,
        )
        scene['XTRAPASS__UV_ss@matte_color'].set(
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
        scene['XTRAPASS__UV_ss@matte_transp'].set(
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
        scene['XTRAPASS__UV_ss@outColor_float3toacolor'].set(
            alpha=None,
            color=None,
            float1=scene['samplerInfo1_uvCoord@vectorToColor@color']['red'],
            float2=scene['samplerInfo1_uvCoord@vectorToColor@color']['green'],
            float3=0.0,
            invert=None,
        )
        scene['samplerInfo1'].set(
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
        scene['samplerInfo1_uvCoord@vectorToColor'].set(
            color=None,
            input=scene['samplerInfo1']['uvCoord'],
        )
        scene['samplerInfo1_uvCoord@vectorToColor@color'].set(
            alpha=None,
            blue=None,
            color_a=scene['samplerInfo1_uvCoord@vectorToColor'],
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
        return self._get_plugin(cook_context, 'XTRAPASS__UV_ss@material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'XTRAPASS__UV_ss@outColor_float3toacolor')
