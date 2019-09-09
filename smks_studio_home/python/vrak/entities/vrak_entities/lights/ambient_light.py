'''


'''

from ..._base_entities import Light, Param
from ...value_types import AColor, Color, Transform, Matrix, Vector
from ..factory import VRAKLightsFactory


@VRAKLightsFactory.register
class AmbientLight(Light):
    enabled = Param(1)
    color = Param(Color(1, 1, 1))
    ambient_shade = Param(0)

    def cook(self, cook_context):
        super(AmbientLight, self).cook(cook_context)
        vray = cook_context.get_vray()
        name = 'VRAK_AmbientLight_'+self.eid.replace('/', '_')
        light_plugin = vray.utils.create('LightAmbient', name)
        self.configure_plugin(cook_context, light_plugin)
