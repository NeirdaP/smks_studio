# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from kabaret import flow

from . import BaseSettings


class ImageExtensionValue(flow.values.ChoiceValue):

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


class ColorspaceSettings(flow.Object):

    ICON = "colorspace"

    active = flow.BoolParam(False)
    config_path = flow.Param(r"R:\third_party\OpenColorIO-Configs")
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


class BlenderEngineValue(flow.values.ChoiceValue):
    CHOICES = [
        'CYCLES',
        'BLENDER_EEVEE',
        'BLENDER_WORKBENCH'
    ]

    @classmethod
    def default_value(cls):
        return cls.CHOICES[0]


class RenderDeviceValue(flow.values.ChoiceValue):
    CHOICES = [
        'CPU',
        'GPU'
    ]

    @classmethod
    def default_value(cls):
        return cls.CHOICES[0]


class ImageSettings(BaseSettings):

    ICON = 'settings'

    frame_rate = flow.Param(25)
    width = flow.Param(1920)
    height = flow.Param(1080)
    color_space = flow.Child(ColorspaceSettings)  # type: ColorspaceSettings

    def reset(self):
        self.frame_rate.set(25)
        self.width.set(1920)
        self.height.set(1080)

    def get_resolution(self):
        return self.width.get(), self.height.get()

    def as_dict(self):
        ret = dict(
            frame_rate=self.frame_rate.get(),
            width=self.width.get(),
            height=self.height.get(),
        )
        ret.update(self.color_space.as_dict())
        return ret

    def set_settings(self, image_settings):
        self.frame_rate.set(image_settings.frame_rate.get())
        self.width.set(image_settings.width.get())
        self.height.set(image_settings.height.get())

    def get_render_colorspace(self):
        return self.color_space.rendering_space.get()

