# lib imports
import os
import logging

import kabaret.flow as flow

# smks_studio.flow.organ imports
from ..action.edit_action import EditAction, TextEditorsAction, NoContextView
from ..action.maya import MayaEdit, MayaEnv2015
from ..action.max import MaxEdit
from ..action.resolve import ResolveEdit
from ..action.afterfx import AfterFXEdit
from ..action.vrak import VrakEdit
from ..action.nuke import NukeEdit, NukeXEdit
from ..action.natron import NatronEdit
from ..muster import OpenMusterConsoleAction
from ..file.browsing.browser import PDPlayer
from ..file.browsing.browser import ConvertVideoAction


class InitMayaSettings(flow.Action):
    _maya_edit = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        from ..organ_procs.assets.maya import apply_maya_settings
        from ..organ_procs.assets import print_message

        apply_maya_settings(self.root().project().get_default_maya_settings_dict(), print_message)


class EmptyMayaContext(flow.Object):
    message = flow.Label('<h4><font color="orange">Empty Maya disconnected from any Assets or Shots</font></h4>')
    init_settings = flow.Child(InitMayaSettings)


class OpenEmptyMayaAction(MayaEdit):
    _empty_maya_context = flow.Child(EmptyMayaContext)

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]

    def _get_context_node(self, button):
        return self._empty_maya_context

    def _get_edited_object(self):
        return None


class OpenEmptyMaxAction(MaxEdit):

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]


#    def _get_environment_dict(self, button):
#        '''Overridden to not use any context node'''
#        env = MayaEnv2015(os.environ.copy())
#        #context_node = self._get_maya_context_node()
#        #env.set_context_oid(context_node.oid())
#        return env.get_env()

class EmptyNukeContext(flow.Object):

    message = flow.Label('<h4><font color="orange">Empty Nuke disconnected from any Assets or Shots</font></h4>')


class OpenEmptyNukeAction(NukeEdit):

    _empty_nuke_context = flow.Child(EmptyNukeContext)
    
    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]

    def _get_context_node(self, button):
        return self._empty_nuke_context


class OpenEmptyNukeXAction(NukeXEdit):
    _empty_nuke_context = flow.Child(EmptyNukeContext)

    def _get_edited_object(self):
        return None

    def _get_context_node(self, button):
        return self._empty_nuke_context


class OpenEmptyNatronAction(NatronEdit):

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]


class OpenEmpytPDPlayer(PDPlayer):

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]

    def _get_edited_object(self):
        return None

class OpenEmptyResolveAction(ResolveEdit):

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]


class OpenEmptyAEAction(AfterFXEdit):

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable, '-m']


class TextPadEditor(EditAction):
    LABEL = 'TextPad'
    ICON = 'text_pad'

    @classmethod
    def get_default_executable(cls, button):
        return r"I:\bin\TextPad\TextPad.exe"

    def _get_edited_object(self):
        return None


class SublimeTextEditor(EditAction):
    LABEL = 'SublimeText'
    ICON = 'sublime_text'

    @classmethod
    def get_default_executable(cls, button):
        return r'I:\bin\SublimeText\current\sublime_text.exe'

    def _get_edited_path(self, button):
        return ''

    def _get_edited_object(self):
        return None


class _NoArgExecution(EditAction):
    EXE = None

    @classmethod
    def get_default_executable(cls, button):
        return cls.EXE

    def _get_command_args(self, button):
        return [self._get_executable(button)]

    def _get_edited_object(self):
        return None


class _NullableNoArgExecution(_NoArgExecution):
    EXES = ()
    CANCEL = 'Cancel'

    @classmethod
    def get_default_executable(cls, button):
        for p in cls.EXES:
            if os.path.exists(p):
                return p
        return None

    def _get_edited_object(self):
        return None

    def get_environment_dict(self, button, for_rendering=False):
        return dict()

    def needs_dialog(self):
        if self._get_executable('') is None:
            return True
        return super(_NullableNoArgExecution, self).needs_dialog()

    def allow_context(self, context):
        if self._get_executable('') is None:
            return False
        return True

    def get_buttons(self):
        if self._get_executable('') is None:
            self.message.set("Sorry this application is not available")
            return [self.CANCEL]
        return super(_NullableNoArgExecution, self).get_buttons()

    def run(self, button):
        if button != self.CANCEL:
            return super(_NullableNoArgExecution, self).run(button)


class OpenSmedgeAction(_NoArgExecution):
    ICON = 'smedge'
    EXE = r'I:\bin\Smedge3\SmedgeGui.exe'


class OpenPhotoshopAction(_NullableNoArgExecution):
    EDITOR_NAME = "Photoshop"

    ICON = 'photoshop'
    EXES = (
        r'C:\software\Adobe\Adobe Photoshop CC 2019\Photoshop.exe',
        r'C:\Program Files\Adobe\Adobe Photoshop CC 2019\Photoshop.exe',
        r'D:\Adobe\Adobe Photoshop CS6 (64 Bit)\Photoshop.exe',
        r'D:\Adobe\Adobe Photoshop CS5 (64 Bit)\Photoshop.exe',
    )


class OpenGuerillaAction(_NullableNoArgExecution):
    EDITOR_NAME = "Guerilla"

    ICON = 'guerilla'
    EXES = (
        r'I:\bin\GuerillaRender\2.1.0b19_smks\guerilla.exe',
    )


class OpenKritaAction(_NullableNoArgExecution):
    ICON = 'krita'
    EXES = (
        r'C:\software\krita\4.1.7\bin\krita.exe',
        r'I:\bin\krita\bin\krita.exe',
        r'D:\krita\bin\krita.exe'
    )

    def get_environment_dict(self, button, for_rendering=False):
        return os.environ.copy()


class OpenBlenderAction(_NullableNoArgExecution):
    ICON = 'blender'
    EXES = (
        r'I:\bin\Blender Foundation\Blender\blender.exe',
    )


class OpenZbrushAction(_NullableNoArgExecution):
    ICON = 'zbrush'
    EDITOR_NAME = 'ZBrush'


class OpenSubstanceAction(_NoArgExecution):
    ICON = 'substance_painter'
    EDITOR_NAME = 'Substance'

    @classmethod
    def get_default_executable(cls, button):
        return r'I:\bin\Allegorithmic\Substance Painter 2\Substance Painter 2.exe'


class OpenMariAction(EditAction):

    ICON = 'mari'

    EDITOR_NAME = 'Mari'

    _item = flow.Parent()

    def _get_edited_object(self):
        return None

    def get_default_executable(cls, button):
        return r'I:\bin\TheFoundry\Mari4.0v1\Bundle\bin\Mari4.0v1.exe'



class OpenToonzAction(_NullableNoArgExecution):
    ICON = 'open_toonz'
    EXES = (
        r'I:\bin\OpenToonz\OpenToonz.exe',
    )


class OpenHoudiniAction(_NullableNoArgExecution):
    ICON = 'houdini'
    EXES = (
        r"C:\Program Files\Side Effects Software\Houdini 17.5.173\bin\houdini.exe",
        r'D:\Side Effects Software\Houdini 17.0.352\bin\houdinifx.exe',
    )


class OpenHoudiniCoreAction(_NullableNoArgExecution):
    ICON = 'houdini'
    EXES = (
        r"C:\Program Files\Side Effects Software\Houdini 17.5.173\bin\houdinicore.exe",
        r'D:\Side Effects Software\Houdini 17.0.352\bin\houdinicore.exe',
    )


class OpenKabaretAction(EditAction):
    ICON = ('icons.gui', 'kabaret_icon')

    @classmethod
    def get_default_executable(cls, button):
        import sys
        return sys.executable

    def _get_edited_object(self):
        return None

    def _get_edited_path(self, button):
        return ''

    def get_environment_dict(self, button, for_rendering=False):
        import sys
        result = super(OpenKabaretAction, self).get_environment_dict(button, for_rendering)
        result['PYTHONPATH'] = ';'.join(sys.path)
        return result

    def _get_command_args(self, button):
        import sys
        executable = self._get_executable(button)
        argv = sys.argv[1:]
        if len(argv) > 1:
            return [executable, "-m", "smks_studio.configurable_gui"] + argv
        return [executable, "-m", "smks_studio.gui"] + argv


class OpenEmptyVrakAction(VrakEdit):

    def _get_command_args(self, button):

        args = [
            '-c', (
                'import sys, os; '
                'import slop.gui.standalone as GUI; '
                'GUI.main("Vrak", "")'
            )
        ]
        return [self._get_executable(button)] + args


class OpenMusterAction(OpenMusterConsoleAction):

    def run(self, button):
        self._muster = self.root().project().muster
        super(OpenMusterAction, self).run(button)


class OpenVideoConverter(ConvertVideoAction):

    ICON = 'vide_convert'

    source = flow.Param('')
    conversion_preset = ConvertVideoAction.conversion_preset
    export_path = ConvertVideoAction.export_path
    export_name = ConvertVideoAction.export_name

    def allow_context(self, context):
        return True

    def source_path(self):
        return self.source.get()


class Launchers(flow.Object):
    maya = flow.Child(OpenEmptyMayaAction).ui(group='3D')
    max = flow.Child(OpenEmptyMaxAction).ui(group='3D')
    guerilla = flow.Child(OpenGuerillaAction).ui(group='3D', hidden=OpenGuerillaAction.get_default_executable('') is None)
    z_brush = flow.Child(OpenZbrushAction).ui(group='3D', hidden=OpenZbrushAction.get_default_executable('') is None)
    substance = flow.Child(OpenSubstanceAction).ui(group='3D', hidden=OpenSubstanceAction.get_default_executable('') is None)
    blender = flow.Child(OpenBlenderAction).ui(group='3D', hidden=OpenBlenderAction.get_default_executable('') is None)
    mari = flow.Child(OpenMariAction).ui(group='3D')

    nuke = flow.Child(OpenEmptyNukeAction).ui(group='Comp')
    nuke_x = flow.Child(OpenEmptyNukeXAction).ui(group='Comp')
    natron = flow.Child(OpenEmptyNatronAction).ui(group='Comp')
    pd_player = flow.Child(OpenEmpytPDPlayer).ui(group='2D')
    photoshop = flow.Child(OpenPhotoshopAction).ui(group='2D', hidden=OpenPhotoshopAction.get_default_executable('') is None)
    krita = flow.Child(OpenKritaAction).ui(group='2D', hidden=OpenKritaAction.get_default_executable('') is None)
    open_toonz = flow.Child(OpenToonzAction).ui(group='2D', hidden=OpenToonzAction.get_default_executable('') is None)

    resolve = flow.Child(OpenEmptyResolveAction).ui(group='Edit')
    a_e = flow.Child(OpenEmptyAEAction).ui(group='Edit')

    sublime = flow.Child(SublimeTextEditor).ui(group='Text')
    text_pad = flow.Child(TextPadEditor).ui(group='Text')

    # smedge = flow.Child(OpenSmedgeAction).ui(group='Others', hidden=True)
    kabaret = flow.Child(OpenKabaretAction).ui(group='Others')
    vrak = flow.Child(OpenEmptyVrakAction).ui(group='Others')
    houdini = flow.Child(OpenHoudiniAction).ui(group='Others', hidden=OpenHoudiniAction.get_default_executable('') is None)
    houdini_core = flow.Child(OpenHoudiniCoreAction).ui(group='Others', hidden=OpenHoudiniCoreAction.get_default_executable('') is None)
    muster = flow.Child(OpenMusterAction).ui(group='Others')
    video_converter = flow.Child(OpenVideoConverter).ui(group='Others')
