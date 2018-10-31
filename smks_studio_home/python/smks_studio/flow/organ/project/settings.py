# lib import
import os

import kabaret.flow as flow

from ..muster.submit import VrakSettingsGroup, UpdateEidsFromVrakAction as _UpdateEidsFromVrakAction
from .film.comp import NukeRenderSettingsGroup

class ImageSettings(flow.Object):

    frame_rate = flow.Param(25)
    width = flow.Param(1920)
    height = flow.Param(1080)
    padding = flow.Param(4)
    pixel_aspect_ratio = flow.Param(1.0)


class MayaSettings(flow.Object):

    _settings = flow.Parent()

    project_path = flow.Computed()
    user_away_path = flow.Computed()

    def compute_child_value(self, child_value):
        if child_value is self.project_path:
            self.project_path.set(self.get_maya_project_path())
        elif child_value is self.user_away_path:
            self.user_away_path.set(self.get_user_away_path())
        else:
            super(MayaSettings, self).compute_child_value(child_value)

    def get_maya_settings(self):
        image_settings = self._settings.image
        settings = dict(
            frame_rate=image_settings.frame_rate.get(),
            width=image_settings.width.get(),
            height=image_settings.height.get(),
            padding=image_settings.padding.get(),
            pixel_aspect_ratio=image_settings.pixel_aspect_ratio.get(),
            maya_project_path=self.project_path.get(),
            user_away_path=self.user_away_path.get(),
        )
        print('---------------------')
        print('---------------------')
        print('FETCHED MAYA SETTINGS')
        for k, v in settings.items():
            print('  %s=%r'%(k,v))
        print('---------------------')
        print('---------------------')
        return settings
        
    def get_maya_project_path(self):
        return os.path.join(self._settings.project.get_away_path(), 'MayaProjects').replace('\\', '/') # \->/ for python from mel from command line :/ 

    def get_user_away_path(self):
        return os.path.join(self._settings.project.get_away_path(), 'Users', os.environ['USERNAME']).replace('\\', '/') # \->/ for python from mel from command line :/ 


class HookSettings(flow.Object):

    for_anim_script = flow.Param("")


class AnimationQuotaValue(flow.values.Value):
    
    def summary(self):
        return ' (frames per day)'


class HRSettings(flow.Object):
    
    animation_quota = flow.Param(65, value_type=AnimationQuotaValue)

class UpdateEidsFromVrakAction(_UpdateEidsFromVrakAction):

    _settings = flow.Parent()
    _project = flow.Parent(2)

    def get_eids_value(self):
        return self._settings.render_settings.vrak_render_eids

    def get_vrak_stage(self):
        return self._project.vraks.render_settings


class Settings(flow.Object):
    
    project = flow.Parent()

    update_eids_from_vrak = flow.Child(UpdateEidsFromVrakAction)
    lighting_settings = flow.Child(VrakSettingsGroup)
    comp_settings = flow.Child(NukeRenderSettingsGroup)
    image = flow.Child(ImageSettings)
    maya = flow.Child(MayaSettings)
    hr = flow.Child(HRSettings).ui(label='H.R.')
    hook = flow.Child(HookSettings)

    def __init__(self, parent, name):
        super(Settings, self).__init__(parent, name)
        if not self.lighting_settings.vrak_render_eids.get():
            self.lighting_settings.vrak_render_eids.set(self.lighting_settings.vrak_render_eids.get_default())
        if not self.lighting_settings.vrak_render_layer.get():
            self.lighting_settings.vrak_render_layer.set(self.lighting_settings.vrak_render_layer.get_default())
        if not self.comp_settings.render_node_names.get():
            self.comp_settings.render_node_names.set(self.comp_settings.render_node_names.get_default())