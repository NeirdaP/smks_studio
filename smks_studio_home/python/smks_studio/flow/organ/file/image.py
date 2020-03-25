import os

from kabaret import flow
from smks_kabaret.flow import SmksAction


class InputSpaceChoice(flow.values.ChoiceValue):

    _settings = flow.Parent()

    @classmethod
    def default(cls):
        return "Utility - sRGB - Texture"

    def choices(self):
        return [
            "ACES - ACES2065 - 1",
            "ACES - ACEScc",
            "ACES - ACEScct",
            "ACES - ACESproxy",
            "ACES - ACEScg",
            "Utility - Curve - Rec.1886",
            "Utility - Curve - Rec.2020",
            "Utility - Curve - Rec.709",
            "Utility - Curve - sRGB",
            "Utility - Linear - Adobe RGB",
            "Utility - Linear - Adobe Wide Gamut RGB",
            "Utility - Linear - P3 - D60",
            "Utility - Linear - P3 - D65",
            "Utility - Linear - P3 - DCI",
            "Utility - Linear - Rec.2020",
            "Utility - Linear - Rec.709",
            "Utility - Linear - sRGB",
            "Utility - Rec.2020 - Camera",
            "Utility - Rec.2020 - Display",
            "Utility - Rec.709 - Camera",
            "Utility - Rec.709 - Display",
            "Utility - XYZ - D60",
            "Utility - sRGB - Texture",
            "Utility - Raw",
        ]


class DeliverySpaceChoice(flow.values.ChoiceValue):

    _settings = flow.Parent()

    @classmethod
    def default(cls):
        return "ACES - ACEScg"

    def choices(self):

        return [
            "ACES - ACES2065 - 1",
            "ACES - ACEScc",
            "ACES - ACEScct",
            "ACES - ACESproxy",
            "ACES - ACEScg",
            "Output - DCDM",
            "Output - P3-D60",
            "Output - P3D65",
            "Output - Rec.2020",
            "Output - Rec.709",
            "Output - Rec.709 (D60 sim.)",
            "Output - sRGB",
            "Output - sRGB (D60 sim.)",
            "Output - P3-D65 ST2084 (1000 nits)",
            "Output - P3D65 ST2084 (108 nits)",
            "Output - P3-D65 ST2084 (2000 nits)",
            "Output - P3-D65 ST2084 (4000 nits)",
            "Output - Rec.2020 HLG (1000 nits)",
            "Output - Rec.2020 ST2084 (1000 nits)",
            "Output - Rec.2020 ST2084 (2000 nits)",
            "Output - Rec.2020 ST2084 (4000 nits)",
        ]


class ColorSpaceConvertAction(SmksAction):

    ICON = 'colorspace'

    EXE = r"I:\bin\OpenColorIO\bin\ocioconvert.exe"
    DEFAULT_CONFIG = r"P:\SYSTEM\OpenColorIO-Configs\aces_1.2\config.ocio"

    source = flow.Param('').ui(editor='path', mode='r', filters='*.exr;*.png;*.jpg;*.jpeg;*.bmp')

    config = flow.Param(DEFAULT_CONFIG).ui(editor='path', mode='r')
    input_space = flow.Param(InputSpaceChoice.default(), InputSpaceChoice)
    output_space = flow.Param(DeliverySpaceChoice.default(), DeliverySpaceChoice)

    destination = flow.Param('').ui(editor='path', mode='w', filters='*.exr;*.png;*.jpg;*.jpeg;*.bmp')

    OK = 'Convert'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Utility for running ocioconvert:")
        return super(ColorSpaceConvertAction, self).get_buttons()

    def run(self, button):
        import subprocess
        if button == self.CANCEL:
            return
        environ = os.environ.copy()
        environ["OCIO"] = self.config.get()
        try:
            process = subprocess.Popen(["cmd", "/C", self.EXE, self.source.get(), self.input_space.get(),
                                            self.destination.get(), self.output_space.get()],
                                          env=environ, shell=True, stdout=subprocess.PIPE, stderr= subprocess.STDOUT)
            out, err = process.communicate()
        except subprocess.CalledProcessError:
            self.message.set("Running conversion failed !")
        else:
            self.message.set("Running conversion ended: \n%s" % out.decode("utf-8"))
        return self.get_result(close=False)

