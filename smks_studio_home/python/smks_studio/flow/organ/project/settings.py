# lib import
import os

import kabaret.flow as flow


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


class CompSettings(flow.Object):

    use_render_layers = flow.Param(False).ui(editor='bool')


class Settings(flow.Object):
    
    project = flow.Parent()
    
    image = flow.Child(ImageSettings)
    maya = flow.Child(MayaSettings)
    hr = flow.Child(HRSettings).ui(label='H.R.')
    hook = flow.Child(HookSettings)
    comp = flow.Child(CompSettings)
