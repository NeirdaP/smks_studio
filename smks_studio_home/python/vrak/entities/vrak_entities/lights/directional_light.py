'''



'''

from ..._base_entities import Light, Param
from ...value_types import AColor, Color, Transform, Matrix, Vector
from ..factory import VRAKLightsFactory

from ..gizmo import TransformGizmo


class DirectionalLightGizmo(TransformGizmo):

    def _create_maya_gizmo(self, exec_context, gizmo_name):
        maya = exec_context.get_maya()

        # Fuck maya: shadingNode command has a "name" arg but maya does not use it...
        name = maya.cmds.shadingNode("directionalLight", name=gizmo_name, asLight=True)
        if name != gizmo_name:
            # this would not set the requested name if not free, and would not complain :'(
            # but we are sure the gizmo does not exists so... fuck maya!
            maya.cmds.rename(name, gizmo_name)

@VRAKLightsFactory.register
class DirectionalLight(Light):
    affectDiffuse = Param(1)
    affectSpecular = Param(1)
    causticSubdivs = Param(1000)
    channels = Param([])
#    channels_diffuse = Param([])
#    channels_raw = Param([])
#    channels_specular = Param([])
    color = Param(AColor(1.000000, 1.000000, 1.000000, 1.000000))
    color_tex = Param(Color(1.000000, 1.000000, 1.000000))
    diffuse_contribution = Param(1.0)
    enabled = Param(True)
    intensity = Param(1.0)
    intensity_tex = Param(1.0)
    nsamples = Param(1)
    photonSubdivs = Param(500)
    shadowBias = Param(0.019999999552965164)
    shadowColor = Param(Color(0.000000, 0.000000, 0.000000))
    shadowColor_tex = Param(Color(0.000000, 0.000000, 0.000000))
    shadowRadius = Param(0.0)
    shadowSubdivs = Param(1)
    shadows = Param(0)
    specular_contribution = Param(1.0)
    storeWithIrradianceMap = Param(0)
    transform = Param(Transform(Matrix(Vector(1.000000, 0.000000, -0.000000), Vector(-0.000000, 0.791640, -0.610988), Vector(0.000000, 0.610988, 0.791640)), Vector(0.000000, 0.000000, 0.000000)))

    def __init__(self, eid, **param_values):
        super(DirectionalLight, self).__init__(eid, **param_values)
        self._gizmo = DirectionalLightGizmo(self)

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
        name = 'VRAK_MayaLightDirect_'+self.eid.replace('/', '_')
        light_plugin = vray.utils.create('MayaLightDirect', name)
        for name, value in self.iter_params():
            try:
                value = value.to_vray()
            except AttributeError:
                pass
            cook_context.debug_log('setting %s: %r', name, value) 
            light_plugin.set(name, value)
        
        # We must delete the default lighting since we added one light:
        defaultLighting_list = vray.utils.findByName('defaultLighting')
        if defaultLighting_list:
            for plugin in defaultLighting_list:
                vray.utils.delete(plugin)
                