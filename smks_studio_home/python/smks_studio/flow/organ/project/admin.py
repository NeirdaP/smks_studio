"""
Admin module
"""

# lib imports
import os

# kabaret.flow imports

import kabaret.flow as flow
from kabaret.app.actors.flow.generic_home_flow import ProjectStatusChoiceValue

from smks_kabaret.flow import SmksObject

# smks_studio.flow.organ imports
from smks_studio.flow.common.action.edit_action import TextEditorsAction
from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.action.video import ConversionPresets


from smks_studio.flow.common.prod_trackers.aquarium import AquariumClient

from smks_studio.flow.organ.project.prod.kitsu import KitsuClient


def map_linux_path(path):
    path = path.replace('\\', '/')
    if path.startswith('X:'):
        path = path.replace('X:', '/data/SMKS_DEV')
    else:
        path = path.replace('P:', '/data/SMKS_SITE/WORKING')
    return path


class CreateMountScriptAction(flow.Action):
    
    _rvs_admin = flow.Parent()
    
    def get_buttons(self):
        sp = self.script_path()
        if os.path.exists(sp):
            self.message.set('This will overwrite the existing script!')
        else:
            self.message.set('This will create the mount script.')
        return ['Ok']

    def needs_dialog(self):
        return True

    def run(self, button):
        if button != 'Ok':
            self.message.set('Unknow button %r'%(button,))
            return self.get_result(close=False)

        self.create_linux_script()
    
    def script_path(self):
        admin = self._rvs_admin
        return os.path.join(os.path.dirname(admin.get_repo_path(False)), 'rvs_mount.sh')
    
    def create_linux_script(self):
        admin = self._rvs_admin
        script_content = admin.get_mount_command()
        script_path = self.script_path()
        import io
        try:
            os.makedirs(os.path.dirname(script_path))
        except OSError:
            pass
        with io.open(script_path, 'w', newline='\n') as fh:
            fh.write(script_content)
        self.message.set('Script saved:\n%s'%(script_path,))


class ReversionAdmin(SmksObject):

    admin = flow.Parent()

    repo_path = flow.Computed()
    repo_exists = flow.Computed()
    work_path = flow.Computed()
    work_exists = flow.Computed()
    is_up = flow.Computed()
    no_threads = flow.Param(False).ui(editor='bool')
    
    mount_command = flow.Computed().ui(editor='textarea', wrap=False)
    create_mount_script = flow.Child(CreateMountScriptAction)  # type: CreateMountScriptAction

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.SUP)
    
    def child_value_changed(self, child_value):
        if child_value == self.no_threads:
            self.mount_command.touch()
            
    def compute_child_value(self, child_value):
        if child_value is self.repo_path:
            self.repo_path.set(self.get_repo_path(False))
        elif child_value is self.repo_exists:
            self.repo_exists.set(self.get_repo_path_exists())
        elif child_value is self.work_path:
            self.work_path.set(self.get_work_path(False))
        elif child_value is self.work_exists:
            self.work_exists.set(self.get_work_path_exists())
        elif child_value is self.is_up:
            self.is_up.set(self.get_is_up())
        elif child_value is self.mount_command:
            self.mount_command.set(self.get_mount_command())
        else:
            super(ReversionAdmin, self).compute_child_value(child_value)

    def get_repo_path(self, linux):
        path = os.path.join(self.admin.project.get_system_path(), 'RVS', 'REPO')
        path = os.path.abspath(path)
        if linux:
            local_store = self.admin.project.path().split(os.sep, 1)[0]
            path = path.replace('\\', '/').replace(local_store, '/data/SMKS_SITE/WORKING')
        return path
    
    def get_repo_path_exists(self):
        return os.path.exists(self.get_repo_path(False))
    
    def get_work_path(self, linux):
        path = self.admin.project.get_work_path()
        if linux:
            local_store = self.admin.project.path().split(os.sep, 1)[0]
            path = path.replace('\\', '/').replace(local_store, '/data/SMKS_SITE/WORKING')
        return path
    
    def get_work_path_exists(self):
        return os.path.exists(self.get_work_path(False))
    
    def get_is_up(self):
        work_path = self.get_work_path(linux=False) 
        return os.path.exists(os.path.join(work_path, '[REVERSION_ROOT]'))
    
    def get_smks_studio_path(self, linux):
        import smks_studio
        path = os.path.abspath(os.path.dirname(os.path.dirname(smks_studio.__file__)))
        network_path = r"P:\DEV\dev\smks_studio\smks_studio_home\python"
        if os.path.exists(network_path):
            path = network_path
        if linux:
            path = path.replace('\\', '/')
            if path.startswith('X:'):
                path = path.replace('X:', '/data/SMKS_DEV')
            else:
                path = path.replace('P:', '/data/SMKS_SITE/WORKING')
        return path
    
    def get_mount_command(self):
        # commands for reversion3 are different:
        no_thread_flag = ''
        if self.no_threads.get():
            no_thread_flag = 'NoThread'
        commands = [
            'if [ $(id -un) != "rvs_user" ]',
            '  then',
            '  (',
            '     echo "You must su -l rvs_user to mount a reversion filesystem !"',
            '  )',
            '  else',
            '  (',
            '    export SMKS_STUDIO_HOME='+self.get_smks_studio_path(True),
            '    export PYTHONPATH=$SMKS_STUDIO_HOME',
            '    python2 -m reversion3.rvsfs '+self.get_repo_path(True)+' '+self.get_work_path(True)+' '+no_thread_flag,
            '  )',
            'fi',
            ''
        ]
            
        return '\n'.join(commands)


class CreateFoldersAction(flow.Action):
    
    _CREATE_ALL = '<-Create All->'
    _CANCEL = 'Ok'
    
    _project = flow.Parent(2)

    def _get_folders(self):
        project = self._project
        return {
            'WORK': project.get_work_path(),
            'SYSTEM': project.get_system_path(),
            'RVS REPO': project.admin.reversion.get_repo_path(linux=False),
            'TOOLS': project.get_tools_path(),
            'NUKE_TOOLS': os.path.join(project.get_tools_path(), "NUKE", "SCRIPTS"),
            'MAYA_TOOLS': os.path.join(project.get_tools_path(), "MAYA", "SCRIPTS"),
            'AWAY': project.get_away_path(),
            'REFS': project.get_refs_path(),
            'PROD': project.get_prod_path(),
            'MayaProjects': project.get_maya_project_path(),
        }
    
    def _get_missign_folders(self):
        missing = {}
        for name, path in self._get_folders().items():
            if not os.path.exists(path):
                missing[name] = path
        return missing
    
    def get_buttons(self):
        _buttons = sorted(self._get_missign_folders().keys())
        if not _buttons:
            self.message.set('Everything Already Exists.')
            _buttons = [self._CANCEL]
        else:
            self.message.set('Select the folders to create, or click %r'% self._CREATE_ALL)
            _buttons.append(self._CREATE_ALL)
        return _buttons

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self._CANCEL:
            return
        
        if button == self._CREATE_ALL:
            to_create = self._get_missign_folders()
        else:
            to_create = {button: self._get_folders()[button]}
        for name, path in to_create.items():
            self.message.set('Creating %r'%(name,))
            os.makedirs(path)
        self.message.set('Done.')
        
        return self.get_result(close=False, refresh=True)


class ReloadOrganAction(flow.Action):
    
    def get_buttons(self):
        return ['Confirm']

    def needs_dialog(self):
        return True
    
    def run(self, button):
        import sys
        import smks_studio.flow.organ
        module_name = smks_studio.flow.organ.__name__
        unloaded = []
        for k in sorted(sys.modules.keys()):
            m = sys.modules[k]
            if m is None:
                continue
            n = m.__name__
            if n.startswith(module_name):
                unloaded.append(n)
                del sys.modules[k]
            else:
                pass
        
        for name in unloaded:
            __import__(name)


class OrganActions(SmksObject):
    
    reload = flow.Child(ReloadOrganAction)  # type: ReloadOrganAction

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.SUP)


class ProjectMonkeyPatch(File):
    
    _admin = flow.Parent()

    edit = flow.Child(TextEditorsAction)  # type: TextEditorsAction
    
    def path_extension(self):
        return 'py'
    
    def path_dirname(self):
        return self._admin.project.get_tools_path()
    
    def apply(self):
        script_filename = self.filename.get()
        if not os.path.isfile(script_filename):
            return
        
        namespace = dict(
            __file__=script_filename,
            project=self._admin.project
        )
        try:
            exec(open(script_filename).read(), namespace, namespace)
        except:
            import traceback
            traceback.print_exc()


class InitializeProject(flow.Action):

    _admin = flow.Parent()

    CANCEL, OK = 'Cancel', 'I know what i\'m doing !'
    AUTORIZED_USERS = ['dee', 'firegreen', 'max', 'zwib', 'simon']

    def needs_dialog(self):
        return True

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return True
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.SUP)

    def get_buttons(self):
        self.message.set("You are about to initialize the project in the server. Are you sure to do that ?")
        return [self.CANCEL, self.OK]

    def _get_folders(self):
        project = self.root().project()
        return {
            'WORK': project.get_work_path(),
            'SYSTEM': project.get_system_path(),
            'RVS REPO': project.admin.reversion.get_repo_path(linux=False),
            'TOOLS': project.get_tools_path(),
            'NUKE_TOOLS': os.path.join(project.get_tools_path(), "NUKE", "SCRIPTS"),
            'MAYA_TOOLS': os.path.join(project.get_tools_path(), "MAYA", "SCRIPTS"),
            'AWAY': project.get_away_path(),
            'REFS': project.get_refs_path(),
            'PROD': project.get_prod_path(),
            'MayaProjects': project.get_maya_project_path(),
        }

    def run(self, button):
        if button != self.OK:
            return
        for directory in self._get_folders().values():
            try:
                os.makedirs(directory)
            except OSError:
                pass
        self.create_linux_script()

    def project_mount_path(self):
        admin = self._admin.reversion
        return os.path.join(os.path.dirname(admin.get_repo_path(True)), 'rvs_mount.sh')

    def system_mount_path(self):
        project = self.root().project()
        return os.path.join(os.path.dirname(project.store.get()), 'SYSTEM',
                            'MountProject', project.name() + '.sh')

    def system_mount_content(self):
        project = self.root().project()
        script_path = self.project_mount_path()
        return """screen -d -m -S %(name)s
screen -S %(name)s -X stuff "su -l rvs_user `echo -ne '\\015'`"
screen -S %(name)s -X stuff "source %(project_mount_script)s `echo -ne '\\015'`"
        """ % {'name': project.name(), 'project_mount_script': map_linux_path(script_path)}

    def create_linux_script(self):
        admin = self._admin.reversion
        script_content = admin.get_mount_command()
        script_path = self.project_mount_path()

        import io
        try:
            os.makedirs(os.path.dirname(script_path))
        except OSError:
            pass
        with io.open(script_path, 'w', newline='\n') as fh:
            fh.write(script_content)
        self.message.set('Script saved:\n%s' % (script_path,))

        script_content = self.system_mount_content()
        script_path = self.system_mount_path()

        import io
        try:
            os.makedirs(os.path.dirname(script_path))
        except OSError:
            pass
        with io.open(script_path, 'w', newline='\n') as fh:
            fh.write(script_content)
        self.message.set('Script saved:\n%s' % (script_path,))


class ChooseImageAction(flow.Action):

    _value = flow.Parent()
    _project = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        from qtpy import QtWidgets
        picture = self._value.get()
        filename = QtWidgets.QFileDialog.getOpenFileName(None, "Open Image", picture,
                                                         "Image Files (*.png *.jpg *.bmp)")
        if filename[0]:
            self._value.set(filename[0])


class ThumbnailValue(flow.values.StringValue, flow.values.SessionValue):
    '''
    A Value with a preset action that generate a thumbnail resource
    identifier from a bunch of choices.
    '''
    choose_image = flow.Child(ChooseImageAction).ui(label="Choose File...")


class SessionProjectStatusChoiceValue(ProjectStatusChoiceValue):

    def __init__(self, parent, name):
        super(SessionProjectStatusChoiceValue, self).__init__(parent, name)
        self._value = None

    def set_default_value(self, value):
        super(SessionProjectStatusChoiceValue, self).set_default_value(value)
        self._value = value

    def set(self, value):
        self._value = value
        self._mng._on_value_changed()
        self.notify()

    def get(self):
        return self._value


class HomeSettings(SmksObject):
    color = flow.SessionParam('').watched()
    thumbnail = flow.Param('', ThumbnailValue).watched()
    status = flow.Param('WIP', SessionProjectStatusChoiceValue).watched()

    def __init__(self, parent, name):
        super(HomeSettings, self).__init__(parent, name)
        flow_cmds = self.root().session().cmds.Flow
        project_name = self.root().project().name()

        try:
            project = flow_cmds.get_project(project_name)
        except AttributeError:
            pass
        else:
            self.status.set_default_value(project['status'])
            self.thumbnail.set_default_value(project['settings'].get('thumbnail', ''))
            self.color.set_default_value(project['settings'].get('color', ''))

    def child_value_changed(self, child_value):
        flow_cmds = self.root().session().cmds.Flow
        project_name = self.root().project().name()
        if child_value is self.status:
            flow_cmds.update_project_info(project_name, dict(status=self.status.get()))
        elif child_value is self.thumbnail:
            flow_cmds.update_project_info(project_name, dict(settings=dict(thumbnail=self.thumbnail.get())))
        elif child_value is self.color:
            flow_cmds.update_project_info(project_name, dict(settings=dict(color=self.color.get())))


class VersioningSystemChoice(flow.values.ChoiceValue):

    REVERSION, VERSA = 'Reversion/Fuse', 'Versa'

    CHOICES = [REVERSION, VERSA]

    DEFAULT = REVERSION


class VersioningSettings(SmksObject):

    system = flow.Param(VersioningSystemChoice.DEFAULT, VersioningSystemChoice)

class ProdTrackerClientChoice(flow.values.ChoiceValue):
    AQUARIUM, KITSU = 'Aquarium', 'Kitsu'
    CHOICES = [AQUARIUM, KITSU]
    DEFAULT = KITSU

class ProdTrackerStatusChoiceOption(flow.values.ChoiceValue):

    CHOICES = set()

    def __init__(self, parent, name):
        super().__init__(parent, name)
        prod_tracker = self.root().project().production_tracker_client()
        prod_tracker._update_status()
        for i, status in prod_tracker._status_by_name.items():
            self.CHOICES.add(status['short_name'])

class ProdTrackerSettings(SmksObject):

    system = flow.Param(ProdTrackerClientChoice.DEFAULT, ProdTrackerClientChoice)
    aquarium = flow.Child(AquariumClient)  # type: AquariumClient
    kitsu = flow.Child(KitsuClient)  # type: KitsuClient

    layout_task_name = flow.Param("")
    anim_task_name = flow.Param("")
    lighting_task_name = flow.Param("")
    anim_blocking_task_name = flow.Param("")
    anim_spline_task_name = flow.Param("")
    anim_polish_task_name = flow.Param("")
    compositing_task_name = flow.Param("")


class Admin(SmksObject):

    ICON = 'settings'

    project = flow.Parent()

    home_settings = flow.Child(HomeSettings)  # type: HomeSettings
    initialize_project = flow.Child(InitializeProject)  # type: InitializeProject
    reversion = flow.Child(ReversionAdmin)  # type: ReversionAdmin
    organ = flow.Child(OrganActions)  # type: OrganActions
    conversion_presets = flow.Child(ConversionPresets)  # type: ConversionPresets
    versioning_system = flow.Child(VersioningSettings)  # type: VersioningSettings
    production_tracker = flow.Child(ProdTrackerSettings)  # type: ProdTrackerSettings


    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.PROD)
