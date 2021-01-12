# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from kabaret import flow

# smks_studio.flow.organ imports
from smks_studio.flow.common.action.edit_action import EditAction
from smks_studio.flow.common.action.maya import MayaEdit
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.flow.common.action.max import MaxEdit
from smks_studio.flow.common.action.rumba import RumbaEdit
from smks_studio.flow.common.action.krita import KritaEdit
from smks_studio.flow.common.action.blender import BlenderEdit
from smks_studio.flow.common.action.resolve import ResolveEdit
from smks_studio.flow.common.action.afterfx import AfterFXEdit
from smks_studio.flow.common.action.vrak import VrakEdit
from smks_studio.flow.common.action.nuke import NukeEdit, NukeXEdit
from smks_studio.flow.common.action.nuke_client_actions import NukeContextTools
from smks_studio.flow.common.action.natron import NatronEdit
from smks_studio.flow.common.action.images import PDPlayer, DJVPlayer, MrViewer
from smks_studio.flow.common.file.video import ConvertVideoAction
from smks_studio.flow.common.file.image import ColorSpaceConvertAction, MakeTXAction, MakeTXUIAction


class EmptyMayaContext(MayaContext):
    pass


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


class OpenEmptyMayapyAction(OpenEmptyMayaAction):

    ICON = 'mayapy'

    def _get_executable(self, button):
        executable = super(OpenEmptyMayapyAction, self)._get_executable(button)
        return executable.replace('maya.', 'mayapy.')

    def execute(self, button):
        import subprocess
        command_args = self._get_command_args(button)
        if command_args is None:
            return
        env = self.get_environment_dict(button)
        for key in list(env):
            if 'python' in key.lower() and key != "PYTHONPATH":
                del env[key]

        command_args = ['start'] + command_args
        popen = subprocess.Popen(command_args, env=env, shell=True)

        if self.TRACK_PROCESS:
            self.popen = popen


class OpenEmptyRumbaAction(RumbaEdit):
    _empty_maya_context = flow.Child(EmptyMayaContext)

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]

    def _get_edited_object(self):
        return None


class OpenEmptyMaxAction(MaxEdit):

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]


class EmptyNukeContext(NukeContextTools):
    message = flow.Label('<h4><font color="orange">Empty Nuke disconnected from any Assets or Shots</font></h4>')


class OpenEmptyNukeAction(NukeEdit):
    _empty_nuke_context = flow.Child(EmptyNukeContext)

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]

    def _get_edited_object(self):
        return None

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

    def _get_edited_object(self):
        return None


class OpenEmptyPDPlayer(PDPlayer):

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]

    def _get_edited_object(self):
        return None

    def _get_edited_path(self, button):
        return ''


class OpenMrViewer(MrViewer):

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]

    def _get_edited_object(self):
        return None

    def _get_edited_path(self, button):
        return ''


class OpenEmptyDJV(DJVPlayer):

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]

    def _get_edited_object(self):
        return None

    def _get_edited_path(self, button):
        return ''


class OpenEmptyResolveAction(ResolveEdit):

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]

    def _get_edited_object(self):
        return None


class OpenEmptyAEAction(AfterFXEdit):

    def _get_edited_object(self):
        return None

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
        import glob
        for p in cls.EXES:
            found = glob.glob(p)
            if found:
                return found[0]
        return None

    def _get_edited_object(self):
        return None

    def get_environment_dict(self, button, for_rendering=False):
        env = dict()
        for key, value in os.environ.items():
            if 'python' in value.lower():
                continue
            env[key] = value
        return env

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
        if button == self.CANCEL:
            return
        return self.execute(button)

    def cwd(self, command_args):
        return os.path.dirname(command_args[0])

    def execute(self, button):
        import subprocess

        command_args = self._get_command_args(button)
        env = self.get_environment_dict(button)

        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags = subprocess.CREATE_NEW_PROCESS_GROUP
        except (AttributeError, NameError):
            subprocess.Popen(command_args, env=env, cwd=self.cwd(command_args))  # Not windows
        else:
            subprocess.Popen(command_args, env=env, startupinfo=si, cwd=self.cwd(command_args))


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

    @classmethod
    def get_default_executable(cls, button):
        return KritaEdit.get_default_executable(button)


class OpenBlenderAction(BlenderEdit):

    def _get_edited_object(self):
        return None


class OpenZbrushAction(_NullableNoArgExecution):
    ICON = 'zbrush'
    EDITOR_NAME = 'ZBrush'


class OpenSubstanceAction(EditAction):
    ICON = 'substance_painter'
    EDITOR_NAME = 'Substance'

    def _get_edited_object(self):
        return None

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

    def _get_child_env(self, button):
        import os
        env = os.environ.copy()
        env['foundry_LICENSE'] = '4101@supafarm01'
        return env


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


class OpenMush3DAction(_NullableNoArgExecution):
    ICON = 'mush3d'
    EXES = (
        r'I:\bin\Mush3d\Mush3d.exe',
    )

    def get_environment_dict(self, button, for_rendering=False):
        return os.environ.copy()


class OpenKabaretAction(EditAction):
    ICON = ('icons.gui', 'kabaret_icon')

    @classmethod
    def get_default_executable(cls, button):
        import sys
        return sys.executable

    def _get_edited_object(self):
        return None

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
            return [executable, "-m", "smks_studio.gui.configurable_gui"] + argv
        return [executable, "-m", "smks_studio.gui.app"] + argv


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

    def _get_edited_object(self):
        return None


class OpenVideoConverter(ConvertVideoAction):
    ICON = 'vide_convert'

    source = flow.Param('').ui(editor='path', multi=True, mode='r', placeholder="Video File or Images Folder")
    source_sound = flow.Param("").ui(editor='path', mode='r', filters="*.mp3; *.wav; *.m4a; *.flac; *.aac",
                                     placeholder="Sound File")

    conversion_preset = ConvertVideoAction.conversion_preset
    export_path = ConvertVideoAction.export_path
    export_name = ConvertVideoAction.export_name

    def allow_context(self, context):
        return True

    def source_path(self):
        return self.source.get()

    def sound_path(self):
        return self.source_sound.get()

