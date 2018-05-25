'''


'''

from ..._base_entities import Light, Param
from ...value_types import AColor, Color, Transform, Matrix, Vector
from ..factory import VRAKLightsFactory


@VRAKLightsFactory.register
class AmbientLight(Light):
    enabled = Param(1)
    color = Param(Color(1, 1, 1))
#    shadows = Param(0)
#    shadowBias = Param(0.02)
#    photonSubdivs = Param(500)
#    causticSubdivs = Param(1000)
#    diffuseMult = Param(1)
#    causticMult = Param(1)
#    cutoffThreshold = Param(0.005)
#    bumped_below_surface_check = Param(1)
#    nsamples = Param(1)
#    decay = Param(0)
    ambient_shade = Param(0)

    def cook(self, cook_context):
        vray = cook_context.get_vray()
        name = 'VRAK_AmbientLight_'+self.eid.replace('/', '_')
        light_plugin = vray.utils.create('LightAmbient', name)
        for name, value in self.iter_params():
            try:
                value = value.to_vray()
            except AttributeError:
                pass
            cook_context.debug_log('setting %s: %r', name, value) 
            light_plugin.set(name, value)
                        