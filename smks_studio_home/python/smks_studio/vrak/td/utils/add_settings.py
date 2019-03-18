from vrak.entities._base_entities import Settings, Util, Param, BoolParam
from vrak.entities.vray_plugins.factory import VrayPluginFactory
from vrak.entities.vray_plugins.settings import _VraySettingEntity

from vrak.entities.value_types import AColor, Color, Matrix, Vector


@VrayPluginFactory.register
class SettingsRaycaster(_VraySettingEntity):
    maxLevels = 80
    minLeafSize = 0
    faceLevelCoef = 1
    dynMemLimit = Param(5000)
    optLevel = 0
    embreeUse = Param(1)
    embreeUseMB = Param(1)
    embreeHair = Param(1)
    embreeLowMemory = Param(0)
    embreeRayPackets = Param(1)


@VrayPluginFactory.register
class SettingsRegionsGenerator(_VraySettingEntity):
    xc = Param(64)
    yc = Param(64)
    xymeans = (0)
    seqtype = Param(4)
    reverse = (0)
    dynbuckets = (1)


'''
RenderChannelMtlID vrayRE_Multi_Matte_ID {
    name="multimatteID";
}
'''

@VrayPluginFactory.register
class RenderChannelMtlID(_VraySettingEntity):
    name = Param("multimatteID")


@VrayPluginFactory.register
class RenderChannelCryptomatte(_VraySettingEntity):
    '''
    RenderChannelCryptomatte vrayRE_Cryptomatte {
  name="cryptomatte";
  alias=157;
  id_type=0;
  num_level=6;
}
    '''
    name = Param("cryptomatte")
    id_type = Param(2)
    num_level = Param(6)

    def pre_cook(self, exec_context):
        plugin = super(RenderChannelCryptomatte, self).pre_cook(exec_context)
        plugin.set('alias', 157)