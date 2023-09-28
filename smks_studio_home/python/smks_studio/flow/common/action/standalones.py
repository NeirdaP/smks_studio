"""
Standalones software
List Action which run software without specific files or environment
"""
import os
import logging

from kabaret import flow
from smks_kabaret.utils import copy_param, copy_child

# smks_studio.flow.organ imports
from smks_studio.flow.common.action.edit_action import EditAction
from smks_studio.flow.common.action.maya import MayaEdit
from smks_studio.flow.common.action.houdini import HoudiniEdit
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.flow.common.action.max import MaxEdit
from smks_studio.flow.common.action.rumba import RumbaEdit
from smks_studio.flow.common.action.krita import KritaEdit
from smks_studio.flow.common.action.blender import BlenderEdit
from smks_studio.flow.common.action.resolve import ResolveEdit
from smks_studio.flow.common.action.after_effects import AfterEffectsEdit
from smks_studio.flow.common.action.vrak import VrakEdit
from smks_studio.flow.common.action.nuke import NukeEdit, NukeXEdit
from smks_studio.flow.common.action.nuke_client_actions import NukeContextTools
from smks_studio.flow.common.action.images import PDPlayer, DJVPlayer, MrViewer
from smks_studio.flow.common.action.video import ConvertVideoAction
from smks_studio.flow.common.file.image import ColorSpaceConvertAction, MakeTXAction, MakeTXUIAction, ConvertImageAction
from smks_studio.utils.file import is_image


class EmptyMayaContext(MayaContext):

    def get_edited_object(self):
        return None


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


class EmptyNukeContext(NukeContextTools):
    message = flow.Label('<h4><font color="orange">Empty Nuke disconnected from any Assets or Shots</font></h4>')


class OpenEmptyNukeAction(NukeEdit):
    _empty_nuke_context = flow.Child(EmptyNukeContext)

    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        if logging.getLogger("kabaret.smks_studio").level == logging.DEBUG:
            return [executable, "-V"]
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


class OpenEmptyAEAction(AfterEffectsEdit):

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

    @classmethod
    def is_available(cls, button=""):
        exe = cls.get_default_executable(button)
        if not exe:
            return False
        return os.path.isfile(exe)

    def _fill_ui(self, ui):
        super(_NoArgExecution, self)._fill_ui(ui)
        if ui.get("hidden") is None:
            ui["hidden"] = not self.allow_context("")

    def allow_context(self, context):
        if not super(_NoArgExecution, self).allow_context(context):
            return False
        return self.is_available("")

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
        try:
            self._get_executable('')
        except RuntimeError:
            return True
        return super(_NullableNoArgExecution, self).needs_dialog()

    def allow_context(self, context):
        return True

    def get_buttons(self):
        try:
            self._get_executable('')
        except RuntimeError as e:
            self.message.set("Sorry this application is not available\n{}".format(e))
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
        r'C:\software\Adobe\Adobe Photoshop 2021\Photoshop.exe',
        r'C:\Program Files\Adobe\Adobe Photoshop 2021\Photoshop.exe',
        r'C:\software\Adobe\Adobe Photoshop 2020\Photoshop.exe',
        r'C:\Program Files\Adobe\Adobe Photoshop 2020\Photoshop.exe',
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

    def run(self, button):
        from smks_studio.utils.file import get_user_folder
        import shutil

        preset_path = r'Documents\Adobe\Adobe Substance 3D Painter\assets\presets\materials'
        source_path = self.root().project().common_resources.substance_export_preset.filename.get()
        file_name = '\\' + self.root().project().name() + '_export_preset.spexp'
        if not os.path.exists(get_user_folder() + preset_path):
            os.makedirs(get_user_folder() + preset_path)
        if not os.path.exists(get_user_folder() + preset_path + file_name):
            shutil.copyfile(source_path, get_user_folder() + preset_path + file_name)
        super().run(button)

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


class OpenEmptyHoudiniAction(HoudiniEdit):
    def _get_command_args(self, button):
        '''Overridden to not use any filename'''
        executable = self._get_executable(button)
        return [executable]

    def _get_context_node(self, button):
        return None

    def _get_edited_object(self):
        return None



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

    conversion_preset = copy_param(ConvertVideoAction.conversion_preset, keep_order=False)
    export_path = copy_param(ConvertVideoAction.export_path, keep_order=False)
    export_name = copy_param(ConvertVideoAction.export_name, keep_order=False)
    parameters = copy_child(ConvertVideoAction.parameters, keep_order=False)

    def allow_context(self, context):
        return True

    def source_path(self):
        from smks_studio.utils.file import get_ffmpeg_sequence_pattern
        source = self.source.get()
        if os.path.isfile(source) and is_image(source):
            return get_ffmpeg_sequence_pattern(source)
        return source

    def sound_path(self):
        return self.source_sound.get()
