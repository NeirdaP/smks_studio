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
from smks_studio.flow.common.action.video import ConversionParameters

from smks_studio.flow.common.file.reversion_file import ReversionSystem
from smks_studio.flow.common.file.versa_file import VersaSystem

from smks_studio.flow.common.prod_trackers.aquarium import AquariumClient
from smks_studio.flow.common.prod_trackers.kitsu import KitsuClient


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
            'TOOLS': project.get_tools_path(),
            'NUKE_TOOLS': os.path.join(project.get_tools_path(), "NUKE", "SCRIPTS"),
            'MAYA_TOOLS': os.path.join(project.get_tools_path(), "MAYA", "SCRIPTS"),
            'AWAY': project.get_away_path(),
            'REFS': project.get_refs_path(),
            'PROD': project.get_prod_path(),
            'MayaProjects': project.get_environment('Maya').maya_project_path.get()
        }

    def init_common_resources(self):
        """
        init all common resources, using the BASE_RESOURCES from SUPALIB
        """
        project = self.root().project()
        lookdev_render_set = project.common_resources.lookdev_render_set
        aov_library = project.common_resources.aov_library
        render_settings = project.common_resources.render_settings
        lookdev_render_set_character = project.common_resources.lookdev_render_set_character
        surfacing_base_file = project.common_resources.surfacing_base_file

        for resource in [lookdev_render_set, aov_library, render_settings, lookdev_render_set_character,
                         surfacing_base_file]:
            resource.init_resource.run('')

    def run(self, button):
        if button != self.OK:
            return
        for directory in self._get_folders().values():
            try:
                os.makedirs(directory)
            except OSError:
                pass

        self.init_common_resources()

        self.message.set('Project initialization completed')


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

    DEFAULT = VERSA


class VersioningSettings(SmksObject):

    system = flow.Param(VersioningSystemChoice.DEFAULT, VersioningSystemChoice)
    reversion_system = flow.Child(ReversionSystem)  # type: ReversionSystem
    versa_system = flow.Child(VersaSystem)  # type: VersaSystem


class ProdTrackerClientChoice(flow.values.ChoiceValue):
    AQUARIUM, KITSU = 'Aquarium', 'Kitsu'
    CHOICES = [KITSU, AQUARIUM]
    DEFAULT = KITSU

class ProdTrackerStatusChoiceOption(flow.values.ChoiceValue):

    CHOICES = set()
    DEFAULT = ""

    def __init__(self, parent, name):
        super(ProdTrackerStatusChoiceOption, self).__init__(parent, name)
        prod_tracker = self.root().project().production_tracker_client()
        prod_tracker._update_status()
        for i, status in prod_tracker._status_by_name.items():
            self.CHOICES.add(status['short_name'])

    def default(self):
        if self.CHOICES:
            return list(self.CHOICES)[0]
        else:
            return ""

    def get(self):
        value = super(ProdTrackerStatusChoiceOption, self).get()
        if not value:
            return self.default()
        return value


class ProdTrackerSettings(SmksObject):

    system = flow.Param(VersioningSystemChoice.DEFAULT, ProdTrackerClientChoice)
    aquarium = flow.Child(AquariumClient)  # type: AquariumClient
    kitsu = flow.Child(KitsuClient)  # type: KitsuClient

    auto_send_blender_blast_to_prod_tracker = flow.BoolParam(True).ui(tooltip="This option permit to automaticaly send "
                                                                              "Blender blast to the production tracker"
                                                                              "during its validation ")

    layout_task_name = flow.Param("Layout")
    anim_task_name = flow.Param("Animation")
    lighting_task_name = flow.Param("Lighting")
    anim_blocking_task_name = flow.Param("Blocking")
    anim_spline_task_name = flow.Param("Spline")
    anim_polish_task_name = flow.Param("Polish anim")
    compositing_task_name = flow.Param("Compositing")
    confo_anim_task_name = flow.Param("Confo anim")
    lookdev_task_name = flow.Param("Lookdev")
    confo_layout_task_name = flow.Param("Layout")


class ServerSettings(SmksObject):

    write_server_path = flow.Param("//Servervdb/VBS")
    read_server_path = flow.Param("//windfs.supamonks.local/Racine-DFS/Dossier-VDB")

    def get_write_server_path(self):
        return os.path.normpath(self.write_server_path.get())

    def get_read_server_path(self):
        return os.path.normpath(self.read_server_path.get())


class Admin(SmksObject):

    ICON = 'settings'

    project = flow.Parent()

    home_settings = flow.Child(HomeSettings)  # type: HomeSettings
    initialize_project = flow.Child(InitializeProject)  # type: InitializeProject
    versioning_system = flow.Child(VersioningSettings)  # type: VersioningSettings
    server_settings = flow.Child(ServerSettings)  # type: ServerSettings
    production_tracker = flow.Child(ProdTrackerSettings)  # type: ProdTrackerSettings

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.PROD)
