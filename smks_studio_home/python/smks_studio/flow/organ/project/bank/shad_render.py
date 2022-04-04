"""
Shad Render (Surfacing/Texturing) Module
"""

# lib imports
import os

import kabaret.flow as flow

from smks_kabaret.flow import indexed_relation

from smks_studio.flow.common.jobs.local_job import MayaLocalJob, RunJobAction, SingleRunningJobs

from .asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.event_log import EventLog
from smks_studio.flow.common.file.versioning import PublishFilesAction
from smks_studio.flow.common.browsing.browser import Browser
from smks_studio.flow.common.file.vrak import VrakStage, VSLFile
from ...objectslib import cases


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
        if os.path.exists(stage.path()):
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
        from smks_studio.flow.common.dcc_scripts.maya import utils as assets_module

        if not force:
            if os.path.exists(self._shad_render.stage.path()):
                self._shad_render.log.add_entry('Initialize', 'Stage Init Aborted: vrak stage exists!')
                return

        vsl_path = self._shad_render.vsl.filename.get()
        asset_type = self._shad_render.asset.asset_type_name()
        asset_name = self._shad_render.asset.name()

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

        assets_module.init_file(filename, file_content=content, messager=messager)
        self._shad_render.stage.add_to_versioning()

    def do_init_vsl(self, force):
        from smks_studio.flow.common.dcc_scripts.maya import utils as assets_module

        if not force:
            if os.path.exists(self._shad_render.vsl.path()):
                self._shad_render.log.add_entry('Initialize', 'VSL Init Aborted: vsl exists!')
                return
        
        filename = self._shad_render.vsl.filename.get()
        content = '# empty VLS file...'
        messager = lambda t: self.message.set(t)

        assets_module.init_file(filename, file_content=content, messager=messager)
        self._shad_render.vsl.add_to_versioning()

    def do_init_from_setup(self):
        self.run(self.INIT_EMTPY_TXT)


class PublishSurfacing(PublishFilesAction):

    _shader_render = flow.Parent()

    def files(self):
        return self._shader_render.vsl, self._shader_render.stage

    def get_buttons(self):
        self.message.set("Publish VSL+Vrak of %s" % self._shader_render.asset.name())
        return [self.CANCEL, self.OK]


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

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import lighting

        log_file = self.get_log_filename()
        worker.set_log_filename(log_file)

        nb_steps = 3
        step = 1

        scene = self._shading_scene
        scene_path = scene.path()
        maya_settings = self.get_maya_settings()

        worker.set_progress(step, nb_steps, 'Initializing scene.')
        lighting.init_lighting_scene(
            maya_settings, scene_path,
            0, 10, [], [],
            worker.message
        )
        utils.save_scene(scene_path, worker.message)

        step += 1
        worker.set_progress(step, nb_steps, 'Publishing Scene.')
        scene.do_publish('Initialized', True)

        step += 1
        worker.set_progress(step, nb_steps, 'Initializing ended.')
        self._shading_scene.touch()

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
    initialize = flow.Child(InitializeShadingAction)  # type: InitializeShadingAction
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
    stage = flow.Child(VrakTaskStage)  # type: VrakTaskStage
    vsl = flow.Child(VSLFile)  # type: VSLFile
    shading_scene = flow.Child(ShadingMayaTaskScene)  # type: ShadingMayaTaskScene

    maps = flow.Child(ShadMapsFolder)  # type: ShadMapsFolder
    log = flow.Child(EventLog).ui(hidden=True)

    goto_work_case = flow.Child(GotoWorkCaseAction)  # type: GotoWorkCaseAction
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

    def get_environment_namespace(self):
        return "Lighting"

    def summary(self):
        return self.stage.summary()
