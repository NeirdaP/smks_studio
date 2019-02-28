from ..._base_entities import Light, Param
from ...value_types import AColor, Color, Transform, Matrix, Vector
from ..factory import VRAKLightsFactory

from ..gizmo import LightGizmo


class PointLightGizmo(LightGizmo):

    def _create_maya_gizmo(self, exec_context, gizmo_name):
        maya = exec_context.get_maya()

        # Fuck maya: shadingNode command has a "name" arg but maya does not use it...
        name = maya.cmds.shadingNode("VRayLightSphereShape", name=gizmo_name, asLight=True)

        if name != gizmo_name:
            # this would not set the requested name if not free, and would not complain :'(
            # but we are sure the gizmo does not exists so... fuck maya!
            maya.cmds.rename(name, gizmo_name)


@VRAKLightsFactory.register
class PointLight(Light):
    # vray type: LightOmni

    enabled = Param(1)

    affectDiffuse = Param(1)
    affectSpecular = Param(1)
    areaSpeculars = Param(False)
    bumped_below_surface_check = Param(1)
    causticMult = Param(1)
    causticSubdivs = Param(1000)
    color = Param(Color(0, 1, 1))
    cutoffThreshold = Param(0.005)
    decay = Param(2)
    diffuseMult = Param(1)
    intensity = Param(10)
    nsamples = Param(1)
    shadows = Param(0)
    shadowBias = Param(0.02)
    photonSubdivs = Param(500)
    transform = Param(Transform(Matrix(Vector(1, 0, 0), Vector(0, 1, 0), Vector(0, 0, 1)), Vector(0, 3.829690906243119, 0)))

#    channels = Param(List(
#    ))
#    channels_raw = Param(List(
#    ))
#    channels_diffuse = Param(List(
#    ))
#    channels_specular = Param(List(
#    ))
    storeWithIrradianceMap = Param(0)
    decay = Param(0)

    def __init__(self, eid, **param_values):
        super(PointLight, self).__init__(eid, **param_values)
        self._gizmo = PointLightGizmo(self)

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
        name = 'VRAK_PointLight_'+self.eid.replace('/', '_')
        light_plugin = vray.utils.create('LightOmni', name)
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
