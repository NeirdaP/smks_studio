# lib import
import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject


class GlobalSettings(SmksObject):
    ICON = "settings"
    shots_start_frame = flow.Param(None)
    bake_start_frame = flow.Param(None)
    simulation_preroll = flow.Param(101)

    def reset(self):
        self.shots_start_frame.set(None)
        self.bake_start_frame.set(None)
        self.simulation_preroll.set(101)

    def as_dict(self):
        ret = dict(
            shots_start_frame=self.shots_start_frame.get(),
            bake_start_frame=self.bake_start_frame.get(),
            simulation_preroll=self.simulation_preroll.get(),
        )
        return ret

    def set_settings(self, image_settings):
        self.shots_start_frame.set(image_settings.shots_start_frame.get())
        self.bake_start_frame.set(image_settings.bake_start_frame.get())
        self.simulation_preroll.set(image_settings.simulation_preroll.get())


class RenderingSpaceChoice(flow.values.ChoiceValue):

    _settings = flow.Parent()

    @classmethod
    def default(cls):
        return "ACES - ACEScg"

    def choices(self):
        return [
            "ACES - ACEScg",
            "ACES - ACES2065 - 1",
            "ACES - ACEScc",
            "ACES - ACEScct",
            "ACES - ACESproxy",
            "Output - DCDM",
            "Output - P3-D60",
            "Output - P3D65",
            "Output - Rec.2020",
            "Output - Rec.709",
            "Output - Rec.709 (D60 sim.)",
            "Output - sRGB",
            "Output - sRGB (D60 sim.)"
        ]


class DeliverySpaceChoice(flow.values.ChoiceValue):

    _settings = flow.Parent()

    @classmethod
    def default_delivery(cls):
        return "sRGB"

    @classmethod
    def default_monitor(cls):
        return "Rec.709"

    def choices(self):
        return ['ACES2065-1', 'ACEScc', 'ACEScct', 'ACESproxy', 'ACEScg',
                'sRGB', 'DCDM', 'DCDM P3 gamut clip', 'P3-D60',
                'P3-D60 ST2084 (1000 nits)', 'P3-D60 ST2084 (2000 nits)', 'P3-D60 ST2084 (4000 nits)',
                'P3-DCI', 'Rec.2020', 'Rec.2020 ST2084 (1000 nits)',
                'Rec.709', 'Rec.709 (D60 sim.)', 'sRGB (D60 sim.)', 'Raw', 'Log']


class ColorspaceSettings(SmksObject):

    ICON = "colorspace"

    active = flow.BoolParam(False)
    config_path = flow.Param(r"P:\SYSTEM\OpenColorIO-Configs")
    config_name = flow.Param("aces_1.2")
    rendering_space = flow.Param(RenderingSpaceChoice.default(), RenderingSpaceChoice)
    monitor_space = flow.Param(DeliverySpaceChoice.default_monitor(), RenderingSpaceChoice)
    delivery_space = flow.Param(DeliverySpaceChoice.default_delivery(), DeliverySpaceChoice)

    def as_dict(self):
        if not self.active.get():
            return dict(
                ocio_config_file="",
                rendering_color_space="",
                monitor_color_space="sRGB gamma",
                delivery_color_space="sRGB"
            )

        return dict(
            ocio_config_file=os.path.join(self.config_path.get(), self.config_name.get(), "config.ocio"),
            rendering_color_space=self.rendering_space.get(),
            monitor_color_space=self.monitor_space.get(),
            delivery_color_space=self.delivery_space.get()
        )


class ImageSettings(SmksObject):

    ICON = 'settings'

    frame_rate = flow.Param(25)
    width = flow.Param(1920)
    height = flow.Param(1080)
    padding = flow.Param(4)
    pixel_aspect_ratio = flow.Param(1.0)
    color_space = flow.Child(ColorspaceSettings)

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
        ret.update(self.color_space.as_dict())
        return ret

    def set_settings(self, image_settings):
        self.frame_rate.set(image_settings.frame_rate.get())
        self.width.set(image_settings.width.get())
        self.height.set(image_settings.height.get())
        self.padding.set(image_settings.padding.get())
        self.pixel_aspect_ratio.set(image_settings.pixel_aspect_ratio.get())


class LightingExtensionValue(flow.values.ChoiceValue):

    CHOICES = [
        'png',
        'jpg',
        'vrimg',
        'hdr',
        'exr',
        'exr (multichannel)',
        'exr (deep)',
        'tga',
        'bmp',
        'sgi',
        'tif',
    ]


class LightingRenderSettings(SmksObject):
    ICON = 'settings'

    extension = flow.Param('exr', LightingExtensionValue)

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
        import smks_studio.flow.organ.organ_procs.nuke.py_render.out_config as out_config
        return out_config.get_config_names()

    def get_extension(self):
        import smks_studio.flow.organ.organ_procs.nuke.py_render.out_config as out_config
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


class MayaSettings(SmksObject):
    ICON = 'settings'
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


class Settings(SmksObject):
    ICON = 'settings'
    global_settings = flow.Child(GlobalSettings).ui(label="Global")
    image = flow.Child(ImageSettings)
    lighting_render = flow.Child(LightingRenderSettings)
    compo_render = flow.Child(CompoRenderSettings)
    maya = flow.Child(MayaSettings)

    def get_maya_settings_dict(self):
        settings = self.image.as_dict()
        settings.update(self.maya.as_dict())
        return settings

    def set_settings(self, settings):
        self.image.set_settings(settings.image)
        self.lighting_render.set_settings(settings.lighting_render)
        self.compo_render.set_settings(settings.compo_render)

    def as_dict(self):
        result_dict = self.image.as_dict()
        result_dict.update(self.lighting_render.as_dict())
        result_dict.update(self.compo_render.as_dict())
        result_dict.update(self.maya.as_dict())
        return result_dict

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST)

