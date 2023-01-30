"""
Admin module
"""

# lib imports
import logging
import os

# kabaret.flow imports

import kabaret.flow as flow
from kabaret import flow
from kabaret.app.actors.flow.generic_home_flow import ProjectStatusChoiceValue

from smks_kabaret.flow import SmksObject, SmksAction

# smks_studio.flow.organ imports
from smks_studio.flow.common.action.edit_action import TextEditorsAction
from smks_studio.flow.common.file.file import File

from smks_studio.flow.common.file.reversion_file import ReversionSystem
from smks_studio.flow.common.file.versa_file import VersaSystem

from smks_studio.flow.common.dispatcher.muster import Muster
from smks_studio.flow.common.dispatcher.deadline import Deadline

from smks_studio.flow.common.prod_trackers.aquarium import AquariumClient
from smks_studio.flow.common.prod_trackers.kitsu import KitsuClient
from smks_studio.flow.common.task.status import SupaTaskStatuses


class ProjectMonkeyPatch(File):

    _admin = flow.Parent()

    edit = flow.Child(TextEditorsAction)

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
        from smks_kabaret.flow.user import UserType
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
        shading_render_set = project.common_resources.shading_render_set
        aov_library = project.common_resources.aov_library
        render_settings = project.common_resources.render_settings
        shading_render_set_character = project.common_resources.shading_render_set_character
        texturing_base_file = project.common_resources.texturing_base_file

        for resource in [shading_render_set, aov_library, render_settings, shading_render_set_character,
                         texturing_base_file]:
            resource.init_resource.run('')

    def run(self, button):
        import threading

        if button != self.OK:
            return

        # self.init_common_resources()
        threading.Thread(target=self.root().project().init_folders).start()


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


class SendToProdTrackerValue(flow.values.BoolValue):
    """
    This will be hidden if prod tracker is not enabled
    """
    def _fill_ui(self, ui):
        prod_tracker_enabled = self.root().project().admin.production_tracker.is_enabled()
        if ui["hidden"] is None:
            ui["hidden"] = not prod_tracker_enabled
        if prod_tracker_enabled:
            prod_tracker = self.root().project().production_tracker_client()
            ui["icon"] = prod_tracker.ICON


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

    ICON = "history"

    system = flow.Param(VersioningSystemChoice.DEFAULT, VersioningSystemChoice)
    reversion_system = flow.Child(ReversionSystem)
    versa_system = flow.Child(VersaSystem)


class ProdTrackerClientChoice(flow.values.ChoiceValue):
    NONE, AQUARIUM, KITSU = "None", "Aquarium", "Kitsu"
    CHOICES = [KITSU, AQUARIUM, NONE]
    DEFAULT = KITSU


class ProdTrackerSettings(SmksObject):

    system = flow.Param(ProdTrackerClientChoice.DEFAULT, ProdTrackerClientChoice)
    aquarium = flow.Child(AquariumClient)
    kitsu = flow.Child(KitsuClient)

    auto_send_blender_blast_to_prod_tracker = flow.BoolParam(True).ui(tooltip="This option permit to automaticaly send "
                                                                              "Blender blast to the production tracker"
                                                                              "during its validation ")

    sequence_name = flow.Param("_SEQ")
    layout_task_name = flow.Param("Layout")
    fx_task_name = flow.Param("FX 3D")
    lighting_task_name = flow.Param("Lighting")
    lighting_render_task_name = flow.Param("Render Lighting")
    anim_blocking_task_name = flow.Param("Blocking")
    anim_spline_task_name = flow.Param("Spline")
    anim_polish_task_name = flow.Param("Polish anim")
    anim_clean_task_name = flow.Param("Clean anim")
    anim_cam_task_name = flow.Param("Polish Cam")
    compositing_task_name = flow.Param("Compositing")
    compositing_render_task_name = flow.Param("Render Compositing")
    shading_task_name = flow.Param("Shading")
    rig_task_name = flow.Param("Rig")
    modeling_task_name = flow.Param("Modeling")
    groom_asset_task_name = flow.Param("Groom Asset")
    groom_shot_task_name = flow.Param("Groom Shot")
    texturing_task_name = flow.Param("Texturing")
    animatic_task_name = flow.Param("Animatic")

    def __init__(self, parent, name):
        super(ProdTrackerSettings, self).__init__(parent, name)
        self.statuses = dict()

        production_tracker_client = self.root().project().production_tracker_client()

        if production_tracker_client is not None:
            prod_tracker_statuses = production_tracker_client.get_statuses_by_short_name()
            for status_name, status_dict in prod_tracker_statuses.items():
                self.statuses[status_name] = status_dict["color"]

    def is_enabled(self):
        return self.system.get() != self.system.NONE

    def _fill_ui(self, ui):
        super(ProdTrackerSettings, self)._fill_ui(ui)
        ui["ICON"] = self.kitsu.ICON

    def get_kabaret_task_name_from_prod_tracker_task_name(self, task_name):
        """
        :param task_name: name of prod tracker task
        :return: Kabaret's task name
        :rtype: str
        """
        from smks_studio.flow.burrow.project.shot.anim.layout import LayoutTask
        from smks_studio.flow.burrow.project.shot.anim import AnimTask
        from smks_studio.flow.burrow.project.shot.fx import FXTask
        from smks_studio.flow.burrow.project.shot.lighting import BlenderLightingTask
        from smks_studio.flow.burrow.project.shot.comp import CompTask
        from smks_studio.flow.burrow.project.shot.groom import GroomShotTask
        from smks_studio.flow.burrow.project.asset.shading import BlenderShadingTask
        from smks_studio.flow.burrow.project.asset.rig import RigTask
        from smks_studio.flow.burrow.project.asset.mod import ModTask
        from smks_studio.flow.burrow.project.asset.texturing import TexturingTask
        from smks_studio.flow.burrow.project.asset.groom import GroomAssetTask

        task_dict = {
            self.layout_task_name.get(): LayoutTask.TYPENAME,
            self.fx_task_name.get(): FXTask.TYPENAME,
            self.lighting_task_name.get(): BlenderLightingTask.TYPENAME,
            self.lighting_render_task_name.get(): BlenderLightingTask.TYPENAME,
            self.anim_polish_task_name.get(): AnimTask.TYPENAME,
            self.anim_spline_task_name.get(): AnimTask.TYPENAME,
            self.anim_polish_task_name.get(): AnimTask.TYPENAME,
            self.anim_clean_task_name.get(): AnimTask.TYPENAME,
            self.anim_cam_task_name.get(): AnimTask.TYPENAME,
            self.compositing_task_name.get(): CompTask.TYPENAME,
            self.compositing_render_task_name.get(): CompTask.TYPENAME,
            self.shading_task_name.get(): BlenderShadingTask.TYPENAME,
            self.rig_task_name.get(): RigTask.TYPENAME,
            self.modeling_task_name.get(): ModTask.TYPENAME,
            self.texturing_task_name.get(): TexturingTask.TYPENAME,
            self.groom_asset_task_name.get(): GroomAssetTask.TYPENAME,
            self.groom_shot_task_name.get(): GroomShotTask.TYPENAME
        }

        return task_dict.get(task_name)


class DispatcherChoice(flow.values.ChoiceValue):
    MUSTER, DEADLINE = "Muster", "Deadline"
    CHOICES = [MUSTER, DEADLINE]
    DEFAULT = DEADLINE


class DispatcherSettings(SmksObject):

    ICON = "dependency"

    system = flow.Param(DispatcherChoice.DEFAULT, DispatcherChoice)
    muster = flow.Child(Muster)
    deadline = flow.Child(Deadline)


class ServerSettings(SmksObject):

    ICON = "local_mode"

    write_server_path = flow.Param("//Servervdb/VBS")
    read_server_path = flow.Param("//windfs.supamonks.local/Racine-DFS/Dossier-VDB")

    def get_write_server_path(self):
        return os.path.normpath(self.write_server_path.get())

    def get_read_server_path(self):
        return os.path.normpath(self.read_server_path.get())


class AssetTypes(SmksObject):

    camera = flow.Param("Camera")
    character = flow.Param("Characters")
    library = flow.Param("Library")
    matte_painting = flow.Param("Matte Painting")
    prop = flow.Param("Props_set")
    set = flow.Param("Set")


class Admin(SmksObject):

    ICON = 'settings'

    project = flow.Parent()

    home_settings = flow.Child(HomeSettings)
    initialize_project = flow.Child(InitializeProject)
    versioning_system = flow.Child(VersioningSettings)
    server_settings = flow.Child(ServerSettings)
    production_tracker = flow.Child(ProdTrackerSettings)
    dispatcher = flow.Child(DispatcherSettings)
    task_statuses = flow.Child(SupaTaskStatuses)
    asset_types = flow.Child(AssetTypes)

    def _fill_ui(self, ui):
        from smks_kabaret.flow.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.PROD)


class ConnectToProdTrackerAction(SmksAction):
    _parent = flow.Parent()

    def run(self, button):
        if button == self.CANCEL:
            return
        self._parent.connect_to_prod_tracker()
        self._parent.touch()

    def _fill_ui(self, ui):

        prod_tracker = self.root().project().production_tracker_client()

        ui["hidden"] = True
        ui["icon"] = prod_tracker.ICON

        if self._parent.is_connected():
            ui["label"] = "Update"
        else:
            ui["label"] = "Connect"

    def allow_context(self, context):
        return self.root().project().admin.production_tracker.is_enabled()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if self._parent.is_connected():
            self.message.set("Update this with prod tracker info? \n"
                             "(Will force all tasks to be updated")

            self.OK = "Update"
        else:
            self.message.set("Are you sure you want to connect this task to prod tracker? \n"
                             "(Will add it to project settings if found)")
            self.OK = "Connect"

        return [self.CANCEL, self.OK]


class ConnectTaskToProdTrackerAction(ConnectToProdTrackerAction):
    """
    Override of ConnectToProdTrackerAction to make it hidden if parent is not already connected
    """
    _entity = flow.Parent(3)

    def _fill_ui(self, ui):

        prod_tracker = self.root().project().production_tracker_client()

        ui["hidden"] = True
        ui["label"] = "Update"
        ui["icon"] = prod_tracker.ICON

    def allow_context(self, context):
        prod_tracker_enabled = self.root().project().admin.production_tracker.is_enabled()
        return prod_tracker_enabled and self._entity.is_connected()
