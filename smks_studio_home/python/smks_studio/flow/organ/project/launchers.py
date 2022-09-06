# lib imports

from smks_kabaret.flow import SmksObject

from smks_studio.flow.supalib.browser import OpenLibraryBrowserAction, get_default_library
from smks_studio.flow.muster import OpenMusterConsoleAction

from smks_studio.flow.common.action.standalones import *


class OpenMusterAction(OpenMusterConsoleAction):

    def run(self, button):
        self._muster = self.root().project().muster
        super(OpenMusterAction, self).run(button)


class Launchers(SmksObject):
    monkey_patch = flow.Child(SmksObject).ui(hidden=True)
    help__ = flow.Child(SmksObject).ui(hidden=True)

    maya = flow.Child(OpenEmptyMayaAction).ui(group='3D')
    rumba = flow.Child(OpenEmptyRumbaAction).ui(group='3D')
    guerilla = flow.Child(OpenGuerillaAction).ui(group='3D', hidden=OpenGuerillaAction.get_default_executable('') is None)
    z_brush = flow.Child(OpenZbrushAction).ui(group='3D', hidden=OpenZbrushAction.get_default_executable('') is None)
    substance = flow.Child(OpenSubstanceAction).ui(group='3D', hidden=OpenSubstanceAction.get_default_executable('') is None)
    blender = flow.Child(OpenBlenderAction).ui(group='3D', hidden=OpenBlenderAction.get_default_executable('') is None)
    mari = flow.Child(OpenMariAction).ui(group='3D')
    mush3d = flow.Child(OpenMush3DAction).ui(group='3D')

    resolve = flow.Child(OpenEmptyResolveAction).ui(group='Edit')
    a_e = flow.Child(OpenEmptyAEAction).ui(group='Edit')

    sublime = flow.Child(SublimeTextEditor).ui(group='Text')
    text_pad = flow.Child(TextPadEditor).ui(group='Text')

    pd_player = flow.Child(OpenEmptyPDPlayer).ui(group='2D')
    djv_player = flow.Child(OpenEmptyDJV).ui(group='2D')
    mr_viewer = flow.Child(OpenMrViewer).ui(group='2D')
    photoshop = flow.Child(OpenPhotoshopAction).ui(group='2D', hidden=OpenPhotoshopAction.get_default_executable('') is None)
    krita = flow.Child(OpenKritaAction).ui(group='2D', hidden=OpenKritaAction.get_default_executable('') is None)
    open_toonz = flow.Child(OpenToonzAction).ui(group='2D', hidden=OpenToonzAction.get_default_executable('') is None)

    kabaret = flow.Child(OpenKabaretAction).ui(group='Others')
    vrak = flow.Child(OpenEmptyVrakAction).ui(group='Others')
    houdini = flow.Child(OpenEmptyHoudiniAction).ui(group='Others', hidden=OpenEmptyHoudiniAction.get_default_executable('') is None)
    houdini_core = flow.Child(OpenHoudiniCoreAction).ui(group='Others', hidden=OpenHoudiniCoreAction.get_default_executable('') is None)
    muster = flow.Child(OpenMusterAction).ui(group='Others')
    video_converter = flow.Child(OpenVideoConverter).ui(group='Others')
    color_space_converter = flow.Child(ColorSpaceConvertAction).ui(group='Others')

    make_tx = flow.Child(MakeTXAction).ui(group='Others')
    make_tx_ui = flow.Child(MakeTXUIAction).ui(group='Others')
    convert_image = flow.Child(ConvertImageAction).ui(group='Others')

    mayapy = flow.Child(OpenEmptyMayapyAction).ui(group='Others')

    nuke = flow.Child(OpenEmptyNukeAction).ui(group='Comp')
    nuke_x = flow.Child(OpenEmptyNukeXAction).ui(group='Comp')

    def get_library(self):
        return get_default_library(self.root())

    def path(self):  # compatibility for certain Editors which need edition path
        logging.getLogger("kabaret.smks_studio.appz").warning(
            "This function Launchers.path() should not be called."
        )
        return os.path.expanduser("~")
