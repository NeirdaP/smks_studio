from ..._base_entities import Light, Param, FileParam
from ..shadnet import SN_BitmapTex
from ...value_types import AColor, Color, Transform, Matrix, Vector
from ..factory import VRAKLightsFactory
from ..maya_to_vrak import VRScene

from ..gizmo import LightGizmo


class RectLightGizmo(LightGizmo):

    def _create_maya_gizmo(self, exec_context, gizmo_name):
        maya = exec_context.get_maya()

        # Fuck maya: shadingNode command has a "name" arg but maya does not use it...
        name = maya.cmds.shadingNode('VRayLightRectShape', name=gizmo_name, asLight=True)
        if name != gizmo_name:
            # this would not set the requested name if not free, and would not complain :'(
            # but we are sure the gizmo does not exists so... fuck maya!
            maya.cmds.rename(name, gizmo_name)


@VRAKLightsFactory.register
class RectLight(Light):
    affectDiffuse = Param(1)
    affectReflections = Param(1)
    affectSpecular = Param(1)
    bumped_below_surface_check = Param(1)
    causticMult = Param(1.0)
    causticSubdivs = Param(1000)
    channels = Param([])
    channels_diffuse = Param([])
    channels_raw = Param([])
    channels_specular = Param([])
    color = Param(AColor(1.000000, 1.000000, 1.000000, 1.000000))
    color_tex = Param(None)
    cutoffThreshold = Param(0.0010000000474974513)
    diffuseMult = Param(1.0)
    diffuse_contribution = Param(1.0)
    directional = Param(0.0)
    doubleSided = Param(0)
    enabled = Param(True)
    ignoreLightNormals = Param(1)
    intensity = Param(30.0)
    intensity_tex = Param(None)
    invisible = Param(0)
    lightPortal = Param(0)
    noDecay = Param(0)
    nsamples = Param(1)
    objectID = Param(0)
    photonSubdivs = Param(500)
    shadowBias = Param(0.019999999552965164)
    shadowColor = Param(AColor(0.000000, 0.000000, 0.000000, 1.000000))
    shadowColor_tex = Param(None)
    shadows = Param(1)
    specular_contribution = Param(1.0)
    storeWithIrradianceMap = Param(0)
    subdivs = Param(8)
    tex_adaptive = Param(1.0)
    tex_resolution = Param(512)
    transform = Param(Transform(Matrix(Vector(1.000000, 0.000000, -0.000000), Vector(-0.000000, 0.620765, -0.783997), Vector(0.000000, 0.783997, 0.620765)), Vector(0.000000, 2.622717, 0.000000)))
    u_size = Param(1.0)
    units = Param(0)
    use_global_light_level = Param(None)
    v_size = Param(1.0)
    filename = FileParam()

    def __init__(self, eid, **param_values):
        super(RectLight, self).__init__(eid, **param_values)
        self._gizmo = RectLightGizmo(self)

    @Light.exec_name
    def Show_Gizmo(self, exec_context):
        self._gizmo.apply_to_maya(exec_context)

    @Light.exec_name
    def Apply_Gizmo(self, exec_context):
        self._gizmo.apply_from_maya(exec_context)

    def apply_gizmo_before_render(self, cook_context):
        self._gizmo.pre_cook(cook_context)
        
    def cook(self, cook_context):

        vray = cook_context.get_vray()
        vrscene = VRScene()

        name = 'VRAK_LightRectangle_' + self.eid.replace('/', '_')
        light_plugin = vray.utils.create('LightRectangle', name)
        for name, value in self.iter_params():
            if name == 'filename':
                filepath = value.get()
                if filepath:
                    uv = [1, 1]
                    bitmap = SN_BitmapTex.create_plugin(vrscene, 'Default_light_bitmap', filepath, uv, 0.454, None)
                    value = vray.utils.create('TexAColorOp', self.eid + '/Default_light_op')
                    value.set('color_a', bitmap.plugin(self.eid, vray))
                    light_plugin.set('use_rect_tex', 1)
                    light_plugin.set('rect_tex', value)
                continue
            try:
                value = value.to_vray()
            except AttributeError:
                pass
            light_plugin.set(name, value)

        # We must delete the default lighting since we added one light:
        default_lights = vray.utils.findByName('defaultLighting')
        if default_lights:
            for plugin in default_lights:
                vray.utils.delete(plugin)
