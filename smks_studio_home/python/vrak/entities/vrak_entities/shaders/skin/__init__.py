'''



'''
raise Exception('OBSOLETE MODULE '+__name__)

import os

from ....value_types import AColor, Color
from ...._base_entities import Shader, Param
from ...factory import VRAKEntityFactory

#DESACTIVATED (NOW IN PROJECT BDS): @VRAKEntityFactory.register
class SkinShader(Shader):
    
    overall_color = Param(AColor(1, 1, 1, 1))

    def __init__(self, eid, **param_values):
        super(SkinShader, self).__init__(eid, **param_values)
        self._material_plugin = None
        
    def pre_cook(self, cook_context):
        self._material_plugin = None
    
    def _create_all(self, vray):
        scene_file = os.path.normpath(__file__+'/../skin.vrscene').replace('\\', '/')
        prefix = self.eid.replace('@', '_')+'::'
        #vray.utils.appendSceneContent(scene_file, prefix) does not work for several assignations :/
        vray.utils.addSceneContent(scene_file, prefix)

        try:
            overall_color = self.overall_color.to_vray()
        except Exception as err:
            raise Exception('Invalid Value for parameter "overall_color" of %r (%s)'%(self.eid, err))
        else:
            overall_color_plugin_name = prefix+'SKIN_PINK_vr_fSSS@sss'
            plugins = vray.utils.findByName(overall_color_plugin_name)
            if not plugins:
                raise Exception('?!? Could not find the %r plugin I just created :/'%(overall_color_plugin_name,))
            else:
                plugins[0].set('overall_color', overall_color)

        material_plugin_name = prefix+'SKIN_PINK_vr_fSSS@mtl'
        plugins = vray.utils.findByName(material_plugin_name)
        if not plugins:
            raise Exception('?!? Could not find the %r plugin I just created :/'%(overall_color_plugin_name,))
        else:
            self._material_plugin = plugins[0]

    def get_material_plugin(self, cook_context):
        with cook_context.log_section('REQUEST MATERIAL FROM SHADER %r', self.eid):
            if self._material_plugin is None:
                cook_context.log('Creating all plugins')
                self._create_all(cook_context.vray)
            else:
                cook_context.log('Using Previously Created Plugins: %r', self._material_plugin)
            
        return self._material_plugin
