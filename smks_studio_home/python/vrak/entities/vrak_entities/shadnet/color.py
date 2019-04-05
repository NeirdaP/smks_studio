from vrak.entities.vrak_entities.factory import VRAKShadNetFactory
from vrak.entities._base_entities import ChoiceParam, Param
from vrak.entities.value_types import Color
from vrak.entities.vrak_entities.maya_to_vrak import VRSceneObject

from ._sn_entity import SN_BaseEntity

@VRAKShadNetFactory.register
class SN_Color(SN_BaseEntity):

    color = Param(Color(1, 0, 0))

    _GAMMA_NAMES = ['Linear', 'sRGB']
    _GAMMA_VALUES = [1, 0.45454543828964233]
    gamma = ChoiceParam(_GAMMA_NAMES, _GAMMA_NAMES[1])

    def _get_gamma(self):
        g_name = self.gamma
        return dict(zip(self._GAMMA_NAMES, self._GAMMA_VALUES))[g_name]

    @classmethod
    def create_plugin(cls, scene, cook_context, namespace, color, gamma_value=_GAMMA_VALUES[1]):

        try:
            color = color.to_vray()
        except:
            if not isinstance(color, scene.vray.color.Color):
                cook_context.log('Could not use color %r for SN_Color %r'%(color, namespace))
                color = scene.vray.color.Color(1, 0, 0)

        gamma = VRSceneObject(scene, 'MayaGamma', 'gamma_'+namespace)
        gamma.set(
            color=None,
            gamma=scene.vray.color.Color(gamma_value, gamma_value, gamma_value),
            input=color,
        )

        plugin = VRSceneObject(scene, 'TexAColorOp', 'SN_Color_'+namespace)
        plugin.set(
            alpha=None,
            blue=None,
            color_a=gamma,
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

        return plugin

    def get_plugin(self, scene, cook_context):
        return self.create_plugin(scene, cook_context, self.eid, self.color, self._get_gamma())
