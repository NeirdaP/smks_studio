"""
Shad Render (Surfacing/Texturing) Module
"""

# lib imports
import os

import kabaret.flow as flow

from smks_kabaret.flow import indexed_relation

from reversion3.client import LockError

import smks_studio.flow.organ.organ_procs.assets as assets_module
from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, Jobs, RunJobAction, SingleRunningJobs

from .asset_task import AssetTask, MayaTaskScene
from ...event_log import EventLog
from ...file.reversion_file import PublishSceneAction
from ...file.browsing.browser import Browser
from ...file.vrak import VrakStage, VSLFile
from ...objectslib import cases
from ...utils.flow_utils import ActionMirror, PublishAll


class GotoWorkCaseAction(cases.GotoWorkCaseAction):

    ICON = 'maya_shad'

    CASE_CATEGORY = 'SHD'

    _shading = flow.Parent()
    
    def _get_asset(self):
        return self._shading.asset

    def _get_log(self):
        return self._shading.log

    def run(self, button):
        self._shading.maps.ensure_folder_exists()
        return super(GotoWorkCaseAction, self).run(button)


class GotoUseCaseAction(cases.GotoUseCaseAction):
    
    CASE_CATEGORY = 'SHD'
    
    _shading = flow.Parent()
    
    def _get_asset(self):
        return self._shading.asset

    def _get_log(self):
        return self._shading.log

    def run(self, button):
        self._shading.maps.ensure_folder_exists()
        return super(GotoUseCaseAction, self).run(button)


class InitializeShadRenderAction(flow.Action):
    ICON = 'init-file'
    _shad_render = flow.Parent()

    init_vsl = flow.BoolParam(True)

    INIT_EMTPY_TXT = 'Initialize empty Stage'
    RESET_EMPTY_TXT = 'Reset to empty Stage'
    CANCEL = 'Cancel'

    def get_buttons(self):
        self.message.set('')
        stage = self._shad_render.stage
        if stage.exists.get():
            self.message.set('Vrak Stage exists.\nConfirm re-initialization?')
            return [self.CANCEL, self.RESET_EMPTY_TXT]
        else:
            self.message.set('Vrak Stage does not exists.')
            return [self.CANCEL, self.INIT_EMTPY_TXT]

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self.CANCEL:
            return
        if self.init_vsl:
            self.do_init_vsl(button == self.RESET_EMPTY_TXT)
        try:
            self.init_stage(force=button == self.RESET_EMPTY_TXT)
        except Exception as err:
            self.message.set('Error: %s' % (err,))
            return self.get_result(close=False)
        return self.get_result(goto=self._shad_render.oid())
    
    def get_default_vrak_content(self):
        asset = self._shad_render.asset
        oid = asset.oid()

        asset_type = asset.asset_type_name() 
        asset_name = asset.name()
        eid = 'ASSETS/%s/%s/SHADING' % (asset_type, asset_name)
        
        content = []
        content += ['#']
        content += ['# Default Vrak From Shad Render']
        content += ['#']
        content += ['set(%r, kabaret_oid=%r)' % (eid, oid)]
        content += ['']
        
        return '\n'.join(content)
    
    def init_stage(self, force):
        from smks_studio.flow.organ.organ_procs import utils as utils
        if not force:
            if self._shad_render.stage.exists.get():
                self._shad_render.log.add_entry('Initialize', 'Stage Init Aborted: vrak stage exists!')
                return

        vsl_path = self._shad_render.vsl.filename.get()
        asset_type = self._shad_render.asset.asset_type_name()
        asset_name = self._shad_render.asset.name()

        publish_message = 'Shad Render Init to default Vrak Stage.'
        filename = self._shad_render.stage.filename.get()
        content = self.get_default_vrak_content()

        if self._shad_render.asset.is_renderable():
            content += '\n' + """
set_kind(' %(vsl_load_eid)s', 'VSL_Load')
set(%(vsl_load_eid)r, vsl_path=%(vsl_path)r)\n\n
    """ % dict(
                vsl_path=vsl_path,
                vsl_load_eid='ASSETS/%s/%s/SHADING/VSL_Load' % (asset_type, asset_name),
                asset_name=asset_name,
            )
        messager = lambda t: self.message.set(t)
        assets_module.init_file(filename, publish_message, file_content=content, messager=messager)
        utils.ensure_reversionned(filename, messager)
        self._shad_render.log.add_entry('Initialize', 'Initialized with empty vrak stage.')

        # This must be called because smks_studio.organ has validated the scene outside the flow:
        self._shad_render.stage.trigger_on_validate()

    def do_init_vsl(self, force):
        from smks_studio.flow.organ.organ_procs import utils as utils
        if not force:
            if self._shad_render.vsl.exists.get():
                self._shad_render.log.add_entry('Initialize', 'VSL Init Aborted: vsl exists!')
                return
        
        publish_message = 'Shad Render Init to default VSL.'
        filename = self._shad_render.vsl.filename.get()
        content = '# empty VLS file...'
        messager = lambda t: self.message.set(t)
        assets_module.init_file(filename, publish_message, file_content=content, messager=messager)
        utils.ensure_reversionned(filename, messager)
        self._shad_render.log.add_entry('Initialize', 'Initialized with empty VSL.')

        # This must be called because smks_studio.organ has validated the scene outside the flow:
        self._shad_render.vsl.trigger_on_validate()

    def do_init_from_setup(self):
        self.run(self.INIT_EMTPY_TXT)


class PublishSurfacing(PublishSceneAction):

    _shader_render = flow.Parent()

    def _file_object(self):
        return self._shader_render.stage

    def get_buttons(self):
        self.message.set("Publish VSL+Vrak of %s" % self._shader_render.asset.name())
        return [self._CANCEL_BUTTON, self._PUBLISH_BUTTON]

    def run(self, button):
        if button != self._PUBLISH_BUTTON:
            return super(PublishSurfacing, self).run(button)

        publish_message = self.publish_message.get()
        if not publish_message:
            self.message.set('Please Enter a Publish Message!')
            return self.get_result(close=False)

        also_validate = self.validate.get()
        file_objects = self._shader_render.vsl, self._shader_render.stage
        error = []
        for file_object in file_objects:
            try:
                file_object.do_publish(publish_message, also_validate)
            except LockError:
                pass
            except Exception as err:
                error.append('ERROR: ' + str(err))
            else:

                if also_validate:
                    file_object.trigger_on_validate()
                file_object.locked_by.touch()
                file_object.touch()
        if error:
            self.message.set('\n'.join(error))
            return self.get_result(close=False)


class InitializeShadingAction(RunJobAction):

    ICON = 'init-file'

    _shading_scene = flow.Parent()

    def __init__(self, *args, **kwargs):
        super(InitializeShadingAction, self).__init__(*args, **kwargs)

    def get_buttons(self):
        return ['Confirm']

    def _configure_job(self, job, button):
        pass


class InitShadingSceneJob(MayaLocalJob):
    _shading_scene = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._shading_scene.get_environment_namespace()

    def _build_script(self):
        return "worker.job.run_job(worker)"

    def run_job(self, worker):
        from smks_studio.flow.organ.organ_procs import assets as assets_module
        from smks_studio.flow.organ.organ_procs import utils as utils

        log_file = self.get_log_filename()
        worker.set_log_filename(log_file)

        nb_steps = 3
        step = 1

        scene_path = self.get_scene()
        maya_settings = self.get_maya_settings()

        worker.set_progress(step, nb_steps, 'Initializing Lighting scene.')
        assets_module.init_lighting_scene(
            maya_settings, scene_path,
            0, 10, [], [],
            worker.message
        )
        assets_module.save_maya_scene(scene_path, worker.message)

        step += 1
        worker.set_progress(step, nb_steps, 'Publishing Lighting Scene.')
        utils.publish_file(scene_path, 'Initialized', True, worker.message)

        step += 1
        worker.set_progress(step, nb_steps, 'Initializing ended.')
        self._shading_scene.touch()

    def get_scene(self):
        return self._shading_scene.filename.get()

    def get_vrak_stage(self):
        return self._shading_scene._asset_task.stage.filename.get()

    def get_maya_settings(self):
        return self._shading_scene._asset_task.get_settings().get_maya_settings_dict()


class InitializeJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitShadingSceneJob

    def _update_stats(self, message):
        message.set('No Statistic for Lighting init :/')


class ShadingMayaTaskScene(MayaTaskScene):

    ICON = 'maya_shad'

    active = indexed_relation(flow.BoolParam(False), 0).ui(label="Import It in Lighting")
    initialize = flow.Child(InitializeShadingAction)
    jobs = flow.Child(InitializeJobs).ui(hidden=True)


class ShadMapsFolder(Browser):
    
    _task = flow.Parent()
    
    def get_root_path(self):
        return self._task.path()+'/'+self.name() 
 
    def exists(self):
        return os.path.exists(self.get_root_path())
    
    def ensure_folder_exists(self):
        if not self.exists():
            os.makedirs(self.get_root_path())


class VrakTaskStage(VrakStage):
    
    _asset_task = flow.Parent()
    
    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        task_name = self._asset_task.name()
        asset_name = self._asset_task.asset.name()
        return asset_name+'_'+task_name+ext 


class ShadRender(AssetTask):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/surfacing"
    ICON = 'shad'

    initialize = flow.Child(InitializeShadRenderAction).ui(label="Initialize All").ui(hidden=True)
    stage = flow.Child(VrakTaskStage)
    vsl = flow.Child(VSLFile)
    shading_scene = flow.Child(ShadingMayaTaskScene)
    # publish_surfacing = flow.Child(PublishSurfacing).ui(label="Publish Stage+VSL")
    
    maps = flow.Child(ShadMapsFolder)
    log = flow.Child(EventLog).ui(hidden=True)

    goto_work_case = flow.Child(GotoWorkCaseAction)
    goto_use_case = flow.Child(GotoUseCaseAction).ui(hidden=True)

    def get_work_file(self):
        return self.stage

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.SHADING]

    def unit_test(self):
        import logging

        logger = logging.getLogger('kabaret.organ.mod.test')

        logger.debug("Initialization")
        self.initialize.run(InitializeShadRenderAction.RESET_EMPTY_TXT)

        logger.debug("Building")
        result = self.goto_work_case.run(self.goto_work_case.OK)
        logger.debug(self.goto_work_case.message.get())
        self.root().session().cmds.Flow.call(result["goto"]+'/lighting', 'unit_test', [], {})

    def env_namespace(self):
        return "Lighting"

    def summary(self):
        return self.stage.summary()
