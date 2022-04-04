# lib import
import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

from smks_studio.flow.common.settings.image import ImageSettings, ImageExtensionValue
from smks_studio.flow.common.settings import BaseSettings


class LightingRenderSettings(SmksObject):
    ICON = 'settings'

    extension = flow.Param('exr', ImageExtensionValue)

    def reset(self):
        self.extension.set('exr')

    def as_dict(self):
        ret = dict(
            extension=self.extension.get(),
        )
        return ret

    def set_settings(self, lighting_render_settings):
        self.extension.set(lighting_render_settings.extension.get())


class CompExtensionValue(flow.values.ChoiceValue):

    STRICT_CHOICES = False

    def choices(self):
        import smks_studio.flow.common.dcc_scripts.nuke.py_render.out_config as out_config
        return out_config.get_config_names()

    def get_extension(self):
        import smks_studio.flow.common.dcc_scripts.nuke.py_render.out_config as out_config
        return out_config.get_config_extension(self.get())


class CompoRenderSettings(SmksObject):
    ICON = 'settings'

    extension = flow.Param('png', CompExtensionValue)

    def reset(self):
        self.extension.set('png')

    def as_dict(self):
        ret = dict(
            extension=self.extension.get(),
        )
        return ret

    def set_settings(self, compo_render_settings):
        self.extension.set(compo_render_settings.extension.get())


class MayaUnits(flow.values.ChoiceValue):

    CHOICES = {
        'centimeter': 1,
        'decimeter': 2,
        'meter': 3
    }

    DEFAULT = 'meter'

    def choices(self):
        return self.CHOICES.keys()

    def get_maya_value(self):
        return self.CHOICES[self.get()]


class MayaSettings(SmksObject):
    ICON = 'settings'

    _main_settings = flow.Parent()

    def __init__(self, parent, name):
        super(MayaSettings, self).__init__(parent, name)
        self.project_path = self.get_maya_project_path()
        self.user_away_path = self.get_user_away_path()

    def as_dict(self):
        ret = dict(
            maya_project_path=self.project_path,
            user_away_path=self.user_away_path,
            height=self._main_settings.image.height.get(),
            width=self._main_settings.image.width.get(),
            frame_rate=self._main_settings.image.frame_rate.get()
        )
        return ret

    def get_maya_project_path(self):
        return os.path.join(self.root().project().get_away_path(), 'MayaProjects').replace('\\', '/')

    def get_user_away_path(self):
        return os.path.join(self.root().project().get_away_path(), 'Users', os.environ['USERNAME'])

    def set_settings(self, settings):
        pass


class Settings(BaseSettings):
    ICON = 'settings'

    image = flow.Child(ImageSettings)  # type: ImageSettings
    maya = flow.Child(MayaSettings).ui(hidden=True)

    def get_maya_settings_dict(self):
        settings = self.image.as_dict()
        settings.update(self.maya.as_dict())
        return settings

    def set_settings(self, settings):
        self.image.set_settings(settings.image)

    def as_dict(self):
        result_dict = self.image.as_dict()
        result_dict.update(self.maya.as_dict())
        return result_dict

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST)

