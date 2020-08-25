"""
 .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
"""
import os
from six import string_types

from kabaret import flow
from kabaret.app import resources

from smks_studio.flow.organ.project.environment_manager import EnvironmentManager
from smks_studio.flow.organ.file.image import ColorSpaceConvertAction, MakeTXAction, MakeTXUIAction
from smks_studio.flow.supalib.browser import OpenLibraryBrowserAction, get_default_library

from .actions import *


class AddVariableAction(flow.Action):
    ICON = 'add'
    _map = flow.Parent()

    variable_name = flow.SessionParam("")
    value = flow.SessionParam("")

    CANCEL, OK = "Cancel", "Add"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return
        variable = self._map.add(self.variable_name.get())
        variable.value.set(self.value.get())
        self._map.touch()


class Variable(flow.Object):

    value = flow.Param('')


class EnvironmentVariables(flow.Map):

    add = flow.Child(AddVariableAction)

    @classmethod
    def mapped_type(cls):
        return Variable

    def columns(self):
        return ['Name', 'Value']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()
        row['Value'] = item.value()


class Launcher(flow.Action):

    exe_path = flow.Param()
    args = flow.Param("")
    icon = flow.Param()
    group = flow.Param()
    env_variables = flow.Child(EnvironmentVariables)

    def _fill_ui(self, ui):
        icon = self.icon.get()
        try:
            if isinstance(icon, string_types):
                resources.get('icons.flow', icon)
            else:
                resources.get(*icon)
        except:
            if isinstance(icon, string_types) and os.path.isfile(icon):
                ui['icon'] = icon
        else:
            ui['icon'] = icon
        ui['group'] = self.group.get()

    def needs_dialog(self):
        return False

    def run(self, button):
        import subprocess

        if not os.path.isfile(self.exe_path.get()):
            raise RuntimeError("Cannot run %s: %s" % (self.oid(), self.exe_path.get()))

        env = os.environ.copy()
        for variable in self.env_variables.mapped_items():
            env[variable.name()] = variable.value.get()

        args = [self.exe_path.get()]
        if self.args.get():
            args += self.args.get().split(' ')

        subprocess.Popen(args, env=env)


class AddLauncher(flow.Action):
    ICON = 'add'
    _map = flow.Parent()

    action_name = flow.SessionParam("")
    exe_path = flow.SessionParam("")
    icon = flow.SessionParam("action")
    group = flow.SessionParam("")

    CANCEL, OK = "Cancel", "Create"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return
        action = self._map.add(self.action_name.get())
        action.icon.set(self.icon.get())
        action.exe_path.set(self.exe_path.get())
        action.group.set(self.group.get())
        self._map.touch()


class Launchers(flow.Map):

    add_application = flow.Child(AddLauncher)

    @classmethod
    def mapped_type(cls):
        return Launcher

    def _fill_row_style(self, style, item, row):
        item._fill_ui(style)


class Applications(flow.Object):
    maya = flow.Child(OpenEmptyMayaAction).ui(group='3D')
    rumba = flow.Child(OpenEmptyRumbaAction).ui(group='3D')
    guerilla = flow.Child(OpenGuerillaAction).ui(group='3D',
                                                 hidden=OpenGuerillaAction.get_default_executable('') is None)
    z_brush = flow.Child(OpenZbrushAction).ui(group='3D',
                                              hidden=OpenZbrushAction.get_default_executable('') is None)
    substance = flow.Child(OpenSubstanceAction).ui(group='3D',
                                                   hidden=OpenSubstanceAction.get_default_executable('') is None)
    blender = flow.Child(OpenBlenderAction).ui(group='3D',
                                               hidden=OpenBlenderAction.get_default_executable('') is None)
    mari = flow.Child(OpenMariAction).ui(group='3D')
    mush3d = flow.Child(OpenMush3DAction).ui(group='3D')

    resolve = flow.Child(OpenEmptyResolveAction).ui(group='Edit')
    a_e = flow.Child(OpenEmptyAEAction).ui(group='Edit')

    sublime = flow.Child(SublimeTextEditor).ui(group='Text')
    text_pad = flow.Child(TextPadEditor).ui(group='Text')

    pd_player = flow.Child(OpenEmpytPDPlayer).ui(group='2D')
    djv_player = flow.Child(OpenEmptyDJV).ui(group='2D')
    photoshop = flow.Child(OpenPhotoshopAction).ui(group='2D',
                                                   hidden=OpenPhotoshopAction.get_default_executable('') is None)
    krita = flow.Child(OpenKritaAction).ui(group='2D', hidden=OpenKritaAction.get_default_executable('') is None)
    open_toonz = flow.Child(OpenToonzAction).ui(group='2D',
                                                hidden=OpenToonzAction.get_default_executable('') is None)

    kabaret = flow.Child(OpenKabaretAction).ui(group='Others')
    vrak = flow.Child(OpenEmptyVrakAction).ui(group='Others')
    houdini = flow.Child(OpenHoudiniAction).ui(group='Others',
                                               hidden=OpenHoudiniAction.get_default_executable('') is None)
    houdini_core = flow.Child(OpenHoudiniCoreAction).ui(group='Others',
                                                        hidden=OpenHoudiniCoreAction.get_default_executable(
                                                            '') is None)
    muster = flow.Child(OpenMusterAction).ui(group='Others')
    video_converter = flow.Child(OpenVideoConverter).ui(group='Others')
    color_space_converter = flow.Child(ColorSpaceConvertAction).ui(group='Others')
    make_tx = flow.Child(MakeTXAction).ui(group='Others')
    make_tx_ui = flow.Child(MakeTXUIAction).ui(group='Others')
    open_library = flow.Child(OpenLibraryBrowserAction).ui(group='Others')

    nuke = flow.Child(OpenEmptyNukeAction).ui(group='Comp')
    nuke_x = flow.Child(OpenEmptyNukeXAction).ui(group='Comp')
    natron = flow.Child(OpenEmptyNatronAction).ui(group='Comp')

    def get_library(self):
        return get_default_library(self.root())


class Appz(flow.Object):
    applications = flow.Child(Applications)
    customs = flow.Child(Launchers)
    environments = flow.Child(EnvironmentManager)

    def get_launcher_actions_oid(self):
        oid = self.applications.oid()
        actions = ["%s/%s" % (oid, child[0]) for child in self.root().session().cmds.Flow.ls(oid)[0]
                if child and child[2]]

        oid = self.customs.oid()
        actions += ["%s/%s" % (oid, action)
                    for action in self.customs.mapped_names()]
        return actions

    def get_environment(self, env_name):
        return self.environments.get_environment(env_name)

    def path_dirname(self):
        return r"L:\__TEMP__"

    def get_system_path(self):
        return os.path.join(self.path_dirname(), 'SYSTEM')

    def get_tools_path(self):
        return os.path.join(self.get_system_path(), 'TOOLS')

    def get_away_path(self):
        return os.path.join(self.path_dirname(), 'AWAY')

    def get_nuke_project_tools_path(self):
        return os.path.join(self.get_tools_path(), 'NUKE')

    def get_maya_project_path(self):
        return os.path.join(self.path_dirname(), 'MAYA_PROJECT')

    def get_default_maya_settings_dict(self):
        return dict()
