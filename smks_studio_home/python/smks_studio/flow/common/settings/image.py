# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from kabaret import flow

from . import BaseSettings
from smks_kabaret.values.choices import SmksChoiceValue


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


class ColorSpaceChoice(SmksChoiceValue):
    _settings = flow.Parent()

    @classmethod
    def default(cls):
        return "ACES - ACEScg"

    def choices(self):
        import PyOpenColorIO as ocio
        config = ocio.Config.CreateFromFile(self._settings.config_path.get())
        color_spaces = list(config.getColorSpaceNames())
        return color_spaces


class DisplayChoices(SmksChoiceValue):
    _settings = flow.Parent()

    @classmethod
    def default(cls):
        return "ACES"

    def choices(self):
        import PyOpenColorIO as ocio
        config = ocio.Config.CreateFromFile(self._settings.config_path.get())
        displays = list(config.getDisplays())
        return displays


class ViewChoices(SmksChoiceValue):
    _settings = flow.Parent()

    @classmethod
    def default(cls):
        return "Rec.709"

    def choices(self):
        import PyOpenColorIO as ocio
        config = ocio.Config.CreateFromFile(self._settings.config_path.get())
        views = list(config.getViews(
            self._settings.display.get(),
            self._settings.color_space.get()
        ))
        return views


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


class ColorSpace(flow.Object):
    active = flow.BoolParam(True)
    config_path = flow.Param(r"R:\third_party\OpenColorIO-Configs\aces_1.2\config.ocio").watched()
    color_space = flow.Param(ColorSpaceChoice.default(), ColorSpaceChoice).watched()
    display = flow.Param(DisplayChoices.default(), DisplayChoices).watched()
    view = flow.Param(ViewChoices.default(), ViewChoices)

    def child_value_changed(self, child_value):

        if child_value is self.config_path:
            self.color_space.touch()
            self.display.touch()
            self.view.touch()

        if child_value is self.color_space:
            self.display.touch()
            self.view.touch()

        if child_value is self.display:
            self.view.touch()

        self.touch()

    def set_settings(self, settings):
        self.color_space.set(settings.color_space.get())
        self.display.set(settings.display.get())
        self.view.set(settings.view.get())

    def as_dict(self):
        if not self.active.get():
            return dict(
                config_file="",
                color_space="",
                display="",
                view=""
            )

        return dict(
            config_file=self.config_path.get(),
            color_space=self.color_space.get(),
            display=self.display.get(),
            view=self.view.get()
        )


class MayaColorSpace(ColorSpace):
    color_space = flow.Param(ColorSpaceChoice.default(), ColorSpaceChoice).watched().ui(label="Rendering Space")
    display = flow.Param(DisplayChoices.default(), DisplayChoices).watched()
    view = flow.Param(ViewChoices.default(), ViewChoices)


class NukeColorSpace(ColorSpace):
    color_space = flow.Param(ColorSpaceChoice.default(), ColorSpaceChoice).watched().ui(label="Working Space")
    display = flow.Param(DisplayChoices.default(), DisplayChoices).watched().ui(label="").ui(label="Monitor Out")
    view = flow.Param(ViewChoices.default(), ViewChoices).ui(label="View")


class ColorSpaceSettings(flow.Object):

    ICON = "colorspace"
    maya_color_space = flow.Child(MayaColorSpace).ui(icon="maya")
    nuke_color_space = flow.Child(NukeColorSpace).ui(icon="nuke")

    def set_settings(self, settings):
        self.maya_color_space.set_settings(settings.maya_color_space)
        self.nuke_color_space.set_settings(settings.nuke_color_space)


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
    color_space = flow.Child(ColorSpaceSettings)  # type: ColorSpaceSettings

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
        ret.update(self.color_space.nuke_color_space.as_dict())
        return ret

    def set_settings(self, image_settings):
        self.color_space.set_settings(image_settings.color_space)
        self.frame_rate.set(image_settings.frame_rate.get())
        self.width.set(image_settings.width.get())
        self.height.set(image_settings.height.get())

