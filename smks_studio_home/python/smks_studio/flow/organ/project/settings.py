# lib import
import os

import kabaret.flow as flow


class ImageSettings(flow.Object):

    frame_rate = flow.Param(25)
    width = flow.Param(1920)
    height = flow.Param(1080)
    padding = flow.Param(4)
    pixel_aspect_ratio = flow.Param(1.0)

    def reset(self):
        self.frame_rate.set(25)
        self.width.set(1920)
        self.height.set(1080)
        self.padding.set(4)
        self.pixel_aspect_ratio.set(1.0)

    def as_dict(self):
        ret = dict(
            frame_rate=self.frame_rate.get(),
            width=self.width.get(),
            height=self.height.get(),
            padding=self.padding.get(),
            pixel_aspect_ratio=self.pixel_aspect_ratio.get(),
        )
        return ret


class LightingRenderSettings(flow.Object):

    extension = flow.Param('exr')

    def reset(self):
        self.extension.set('exr')

    def as_dict(self):
        ret = dict(
            extension=self.extension.get(),
        )
        return ret


class CompoRenderSettings(flow.Object):
    extension = flow.Param('png')

    def reset(self):
        self.extension.set('png')

    def as_dict(self):
        ret = dict(
            extension=self.extension.get(),
        )
        return ret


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

    def as_dict(self):
        ret = dict(
            maya_project_path=self.project_path.get(),
            user_away_path=self.user_away_path.get(),
        )
        return ret

    def get_maya_project_path(self):
        return self.root().project().get_maya_project_path().replace('\\', '/')

    def get_user_away_path(self):
        return self.root().project().get_user_away_path().replace('\\', '/')


class HookSettings(flow.Object):

    for_anim_script = flow.Param("")


class Settings(flow.Object):

    image = flow.Child(ImageSettings)
    lighting_render = flow.Child(LightingRenderSettings)
    compo_render = flow.Child(CompoRenderSettings)
    maya = flow.Child(MayaSettings)
    hook = flow.Child(HookSettings)

    def get_maya_settings_dict(self):
        settings = self.image.as_dict()
        settings.update(self.maya.as_dict())
        return settings
