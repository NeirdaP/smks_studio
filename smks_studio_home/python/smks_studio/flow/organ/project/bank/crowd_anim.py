"""
Crowd anim module
"""
import os

from kabaret import flow
from smks_kabaret.flow import SmksMap, SmksAction
from smks_studio.flow.organ.project.bank.asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.jobs.local_job import RunJobAction, SingleRunningJobs, MayaLocalJob
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.file.golaem import GolaemMotion
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.organ.project.bank.crowd_setup import OpenGolaemCharAction, SaveGlmCharAction
from smks_kabaret.flow import SmksDynamicMap


class InitializeCrowdAction(RunJobAction):
    ICON = 'init-file'

    _scene = flow.Parent()

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Crowd scene exists.\nConfirm initialization ?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Crowd')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._scene.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass


class InitializeCrowdAnimAction(RunJobAction):
    ICON = 'init-file'
    _scene = flow.Parent()

    CANCEL, OK, OK_FORCE = 'Cancel', 'Initialize', 'Reset'
    RESET = OK_FORCE

    def get_buttons(self):
        if os.path.exists(self._scene.path()):
            self.message.set('Crowd Anim scene exists.\nConfirm initialization ?')
            return [self.CANCEL, self.OK_FORCE]
        self.message.set('Initialize Crowd Anim')
        return [self.CANCEL, self.OK]

    def _get_jobs(self, button):
        return self._scene.init_jobs

    def needs_dialog(self):
        return True

    def _configure_job(self, job, button):
        pass


class InitCrowdAnimJob(MayaLocalJob):
    _task = flow.Parent(3)
    _scene = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._scene.get_environment_namespace()

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        self._scene.add_to_versioning()

        crowd_anim_scene = self._scene.filename.get()
        for_crowd_scene = self.get_for_crowd_scene()

        maya_settings = self.get_maya_settings()

        NB_STEPS = 2

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing Crowd Anim Scene.')
        utils.open_new_scene(crowd_anim_scene, maya_settings)
        utils.add_reference(for_crowd_scene, namespace=":")

        worker.set_progress(2, NB_STEPS, 'Save & Publish.')
        utils.save_scene(crowd_anim_scene, worker.message)
        self._task.scene.do_publish("Init With For Crowd", False)

        self._task.scene.touch()
        self._task.touch()

    def get_for_crowd_scene(self):
        return self._task.asset.for_crowd.for_crowd_scene.get_valid_filename().replace('\\', '/')

    def get_maya_settings(self):
        return self._task.get_settings().get_maya_settings_dict()


class InitCrowdAnimJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitCrowdAnimJob


class CrowdAnimMayaScene(MayaTaskScene):
    initialize = flow.Child(InitializeCrowdAnimAction)
    init_jobs = flow.Child(InitCrowdAnimJobs).ui(hidden=True)

    def file_type(self):
        return "Crowd Anim"


class ExportMotionAction(flow.Action):
    ICON = "anim"

    _context = flow.Parent()
    CANCEL, OK = "Cancel", "Export"

    def needs_dialog(self):

        return True

    def get_buttons(self):
        if os.path.exists(self.get_motion_file().path().replace("\\", "/")):
            self.message.set("Golaem Motion File (GMO) already exists.\nExport anyway?")
            return [self.CANCEL, self.OK]

        else:
            self.message.set("Export Motion File")
            return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        if button == self.OK:
            motion_file = self.get_motion_file()
            motion_file.export_file()
            motion_file.do_publish("Updated", True)

    def get_motion_file(self):
        return self._context.task.golaem_motion


class ExportMotionActionShortcut(ActionMirror):
    ICON = "anim"

    _crowd_anim = flow.Parent()

    def __init__(self, parent, name):
        super(ExportMotionActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._crowd_anim.golaem_motion.initialize)


class OpenMotionAction(SmksAction):

    _crowd_anim = flow.Parent(2)

    def run(self, button):
        import maya.cmds as cmds
        cmds.glmCharacterMaker(f=self._crowd_anim.golaem_motion.path().replace('\\', '/'))


class SaveMotionAction(SmksAction):
    _context = flow.Parent()
    _crowd_anim = flow.Parent(2)

    def run(self, button):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        cmds.glmExportMotion(
            outputFile=self._crowd_anim.golaem_motion.path().replace("\\", "/"),
            fromCharacterMaker=True
        )
        left_leg_anim = None
        right_leg_anim = None
        cml = golaem.get_character_maker_locator()

        for attr in cmds.listAttr(cml, ud=True):
            plug = "{}.{}".format(cml, attr)

            if cmds.attributeName(plug, nice=True) == "LeftLeg Footprints":
                anim = cmds.listConnections(plug)
                if anim:
                    left_leg_anim = anim[0]

            if cmds.attributeName(plug, nice=True) == "RightLeg Footprints":
                anim = cmds.listConnections(plug)
                if anim:
                    right_leg_anim = anim[0]

        cmds.glmExportMotion(outputFile=self._crowd_anim.golaem_motion.path().replace("\\", "/"),
                             fromInputMotionFile=self._crowd_anim.golaem_motion.path().replace("\\", "/"),
                             footprintsOnChannel=["LeftLeg", "RightLeg"],
                             footprintsAnimCurve=[left_leg_anim,
                                                  right_leg_anim
                                                  ])

        self._crowd_anim.golaem_motion.do_publish("Updated", True)


class CrowdAnimMayaContext(MayaContext):
    task = flow.Parent().ui(hidden=True)
    asset = flow.Parent(3).ui(hidden=True)

    #export_motion = flow.Child(ExportMotionAction)
    open_motion = flow.Child(OpenMotionAction)
    save_motion = flow.Child(SaveMotionAction)
    open_gcha = flow.Child(OpenGolaemCharAction)
    save_gcha = flow.Child(SaveGlmCharAction)



class InitializeCrowdAnimShortcut(ActionMirror):
    ICON = "maya"
    _crowd = flow.Parent()

    def __init__(self, parent, name):
        super(InitializeCrowdAnimShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._crowd.scene.initialize)


class OpenSceneActionShortcut(ActionMirror):
    ICON = "maya"

    _crowd = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._crowd.scene.maya_edit)


class AddAnimAction(SmksAction):
    ICON = 'add'
    _map = flow.Parent()
    animation_name = flow.SessionParam("")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.animation_name.set("%s%03d" % (self._map.mapped_type().__name__, len(self._map) + 1))
        return super(AddAnimAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        self._map.add(self.animation_name.get())
        self._map.touch()


class CrowdAnim(SmksMap, FolderMixin):

    ICON = "anim"

    asset = flow.Parent().ui(hidden=True)
    bank = flow.Parent(3).ui(hidden=True)
    add_animation = flow.Child(AddAnimAction)

    @classmethod
    def mapped_type(cls):
        return CrowdAnimTask

    def columns(self):
        return ["Name", "Type", "Summary"]

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Type"] = item.file_type()
        row["Summary"] = item.summary()

    def get_settings(self):
        return self.bank.settings


class CrowdAnimTask(AssetTask):

    ICON = "anim"

    asset = flow.Parent(2).ui(hidden=True)
    scene = flow.Child(CrowdAnimMayaScene)
    open_scene_shortcut = flow.Child(OpenSceneActionShortcut).ui(label="Open Scene", hidden=True)
    golaem_motion = flow.Child(GolaemMotion)
    init_shortcut = flow.Child(InitializeCrowdAnimShortcut).ui(hidden=True)
    #export_motion = flow.Child(ExportMotionActionShortcut).ui(hidden=True, label="Export Motion", icon="anim")
    tools = flow.Child(CrowdAnimMayaContext).ui(hidden=True)


    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.ANIM]

    def summary(self):
        return self.scene.summary()
    """
    def on_validate(self, rvs_file):

        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())
        else:
            init_job = self.asset.for_crowd.for_crowd_scene.init_jobs.create_job()
            init_job.submit()

        return super(CrowdAnim, self).on_validate(rvs_file)
    """
    def get_context_node(self):
        return self.tools

    def file_type(self):
        return "Crowd Anim"




