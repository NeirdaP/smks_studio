"""
Actor Module (Historically Shad Anim)
"""

# lib imports

import os
import sys
import logging

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

# kabaret.flow.objects imports

from smks_studio.flow.common.action.maya_client_actions import MayaContext

# smks_studio.flow.organ imports
from smks_studio.flow.common.file.file import Folder

from .asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.file.alembic import AlembicArchive
from smks_studio.flow.common.file.rumba import RumbaNode
from smks_studio.flow.common.event_log import EventLog
from smks_studio.utils.flow_utils import OnValidateOptions, ActionMirror
from smks_studio.flow.common.file.versioning import PublishAll
from smks_studio.flow.common.jobs.local_job import GoToLastJobAction, MayaLocalJob,\
                                                    SingleRunningJobs, RunJobAction


class InitShadAnimJob(MayaLocalJob):

    _shad_anim = flow.Parent(3)
    _task_group = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._shad_anim.scene.get_environment_namespace()

    def run_job(self, worker):
        # do what you want to get the value of parameters:
        setup_scene = self.get_setup_scene()
        shad_anim_scene = self._task_group.shad_anim.scene
        shad_scene_path = shad_anim_scene.path()
        bksn_set_name = self.get_bksn_set_name()

        maya_settings = self.get_maya_settings()
        
        # turn the function to execute to python code
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim

        NB_STEPS = 3

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing Shad Anim.')

        shad_anim_scene.add_to_versioning()
        rigging_anim.init_shad_anim(
            maya_settings, setup_scene, bksn_set_name, shad_scene_path, worker.message
        )
        shad_anim_scene.do_publish("Initialize", True)

    def get_setup_scene(self):
        return self._task_group.shad_anim.asset.setup.scene.get_valid_filename()

    def get_bksn_set_name(self):
        return self._task_group.shad_anim.asset.asset_config.bksn_set_name.get()

    def get_maya_settings(self):
        return self._task_group.shad_anim.get_settings().get_maya_settings_dict()

    def on_validated_shad_anim(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._task_group.shad_anim.scene.trigger_on_validate()

        
class SubmitInitializeAction(RunJobAction):
    
    def __init__(self, *args, **kwargs):
        super(SubmitInitializeAction, self).__init__(*args, **kwargs)

    def _configure_job(self, job, button):
        pass

    def do_init_from_setup(self):
        self._parent.shad_anim.log.add_entry('Initialize', 'Setup was updated and requested an Initialization.')
        self.run('any button')


class InitializeJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return InitShadAnimJob

    def _update_stats(self, message):
        message.set('No Statistic for shad anim init :/')


class InitializeGroup(SmksObject):

    ICON = 'job'

    shad_anim = flow.Parent()
    
    submit = flow.Child(SubmitInitializeAction)
    jobs = flow.Child(InitializeJobs).ui(sort_by="Date", sort_order="desc", expanded=True)


class BuildActorJob(MayaLocalJob):

    validate = flow.Param(False).ui(editor='bool')
    _task_group = flow.Parent(3)

    def get_environment_namespace(self):
        return "Maya", self._task_group.env_namespace()

    def run_job(self, worker):
        setup_scene = self.get_setup_scene()
        for_anim_scene = self.get_for_anim_scene()
        rumba_node = self.get_rumba_node()
        bksn_set_name = self.get_bksn_set_name()
        static_cache, static_cache_write_path = self.get_static_cache_paths()
        all_render_cache_path = self.get_all_render_cache_path()
        bksn_static_set_name = self.get_bksn_static_set_name()
        after_reap_script = self.get_after_reap_script()
        also_validate = self.validate.get()

        maya_settings = self.get_maya_settings()

        worker.set_log_filename(self.get_log_filename())
        self._task_group.build_actor(worker, maya_settings, setup_scene,
                                                   bksn_set_name, for_anim_scene,
                                                   rumba_node, bksn_static_set_name,
                                                    static_cache_write_path,
                                                   after_reap_script, also_validate, all_render_cache_path)
        self._task_group.for_anim_scene.touch()
        self._task_group.touch()

    def get_for_anim_scene(self):
        return self._task_group.for_anim_scene.filename.get()

    def get_rumba_node(self):
        return self._task_group.rumba_node.filename.get()

    def get_bksn_set_name(self):
        return self._task_group.asset.asset_config.bksn_set_name.get()

    def get_setup_scene(self):
        return self._task_group.asset.setup.scene.get_valid_filename().replace('\\', '/')

    def get_all_render_cache_path(self):
        return self._task_group.all_render_cache.filename.get()

    def get_static_cache_paths(self):
        return (
            self._task_group.static_cache.filename.get(),
            self._task_group.static_cache.filename.get()
        )

    def get_bksn_static_set_name(self):
        """
        :return: The name of the selection set which should contain static asset (which doesn't change in shot)
        """
        try:
            return self._task_group.asset.asset_config.bksn_static_set_name.get()
        except RuntimeError:
            logging.getLogger('kabaret.smks_studio.organ').warn('No BKSN Static set in %r' % self.oid())
            return None

    def get_after_reap_script(self):
        script = self._task_group.asset.bank.get_for_anim_script()
        if script and os.path.isfile(script):
            try:
                with open(script):
                    return script
            except Exception as e:
                logging.getLogger('kabaret.smks_studio.organ').warning("Error: %r\nCan't read %r" % (str(e), script))
        else:
            logging.getLogger('kabaret.smks_studio.organ').info("No hook executed")
        return ''
    
    def on_validated_for_anim(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._task_group.for_anim_scene.trigger_on_validate()

    def set_use_static_cache(self, b):
        self._task_group.use_static_cache.set(bool(b))

    def get_maya_settings(self):
        return self._task_group.get_settings().get_maya_settings_dict()


class SubmitBuildActorAction(RunJobAction):

    _shad_anim = flow.Parent(2)
    validate = flow.SessionParam(None).ui(editor='bool')

    def __init__(self, parent, name):
        super(SubmitBuildActorAction, self).__init__(parent, name)

        auto_validate = self._shad_anim.get_settings().global_settings.auto_validate_actor.get()
        self.validate.set_default_value(auto_validate)
        self.validate.set(auto_validate)
    
    def action_brief(self):
        return "Build all files necessary for the animation, especially the forAnim maya scene"

    def _configure_job(self, job, button):
        for_anim_script = self._shad_anim.asset.bank.get_for_anim_script()
        if for_anim_script:
            if not os.path.isfile(for_anim_script):
                logging.getLogger('kabaret.smks_studio.for_anim')\
                    .warning("%r is not a valid Hook.\n"
                             "Please refer to your lead." % for_anim_script)
        job.validate.set(self.validate.get())

    def run(self, button):
        self._get_jobs(button).unlock(5)
        super(SubmitBuildActorAction, self).run(button)
        self._shad_anim.touch()

    def submit_from_shad_anim(self):
        self.run('any button')

    def submit_from_setup(self):
        self.run('any button')


class BuildActorJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return BuildActorJob


class BuildActorGroup(SmksObject):

    ICON = 'job'

    shad_anim = flow.Parent()

    submit = flow.Child(SubmitBuildActorAction)
    jobs = flow.Child(BuildActorJobs).ui(sort_by="Date", sort_order="desc", expanded=True)


class OnValidateParams(OnValidateOptions):

    ICON = 'rvs_valid'

    build_actor = flow.Param(True).ui(editable=False)


class ForAnimScene(MayaTaskScene):

    def path_basename(self):
        """ Overridden to use 'for_anim' instead of task name 'shad_anim'. """
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        task_name = 'for_anim'
        asset_name = self._asset_task.asset.name()
        return asset_name+'_'+task_name+ext 


class ForAnimRumbaNode(RumbaNode):

    ICON = 'rumba'

    _asset_task = flow.Parent()
    _to_bake = flow.Param([])

    def path_extension(self):
        return 'rumbanode'

    def path_basename(self):
        """ Overridden to use 'for_anim' instead of task name 'shad_anim'. """
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        task_name = 'for_anim'
        asset_name = self._asset_task.asset.name()
        return asset_name+'_'+task_name+ext


def supa_check_shad_anim(message, status, bksn_set_name):
    import smks_studio.flow.common.dcc_scripts.maya.utils as maya_module

    log_lines = []
    log = lambda txt, l=log_lines: (l.append(txt) or 1) and message.set('\n'.join(l))
    set_step = lambda txt: (log('### '+txt) or 1) and status.set('WIP: '+txt)
    set_failed = lambda why: (log('#> Oops, Failed:\n'+str(why)) or 1) and status.set('RTK: '+str(why))
    set_success = lambda: (log('#> Success!') or 1) and status.set('DONE with success')

    set_step('Importing modules')
    try:
        import maya.cmds #@UnresolvedImport
    except:
        set_failed('Cannot run outside Maya :/')
        return

    try:
        import smks_studio.flow.common.dcc_scripts.maya
    except:
        set_failed('Cannot import smks_studio.flow.common.dcc_scripts.maya module')
        return

    errors = []

    set_step('Checking Root Name')
    log('This is just not implemented yet...')

    set_step('Checking BKSN set')
    try:
        maya_module.assert_selection_set_exists('Setup:'+bksn_set_name, log)
    except Exception:
        errors.append('Missing or Bad BKSN selection set.')

    if errors:
        set_failed('\n'+'\n'.join(errors))
    else:
        set_success()
            
            
class CheckSceneClientAction(flow.Action):

    _shad_anim = flow.Parent(2)

    status = flow.Param('_').ui(editable=False)
    
    def get_buttons(self):
        self.message.set('Click the GO button to start the check.')
        return ['GO', 'Close']
    
    def run(self, button):
        if button == 'Close':
            return self.get_result(close=True)
        
        if button == 'GO':
            self.status.set('WIP')
            supa_check_shad_anim(self.message, self.status, self.get_bksn_set_name())
            return self.get_result(close=False)
    
    def get_bksn_set_name(self):
        return self._shad_anim.asset.asset_config.bksn_set_name.get()


class MayaContextTools(MayaContext):

    ICON = 'maya_tools'
    check_scene = flow.Child(CheckSceneClientAction)


class ActorStaticCache(AlembicArchive):
    """
    Alembic of the BKSN Static par of the asset
    """
    _actor_parent = flow.Parent()

    def path_basename(self):
        return self._actor_parent.asset.name() + '-Static_Cache.abc'

    def _fill_ui(self, ui):
        ui['hidden'] = not os.path.exists(self.path()) and not self.is_versioned() \
                       or not self._actor_parent.use_static_cache.get()

class ActorAllRenderCache(AlembicArchive):
    """
    Alembic of all the asset
    """
    _actor_parent = flow.Parent()

    def path_basename(self):
        return self._actor_parent.asset.name() + '-All_Render_Cache.abc'

    def _fill_ui(self, ui):
        ui['hidden'] = not os.path.exists(self.path()) and not self.is_versioned() \
                       or not self._actor_parent.use_static_cache.get()


class ActorStaticVrayScene(Folder):

    _actor_parent = flow.Parent()

    def path_basename(self):
        return self._actor_parent.asset.name() + '-Static_Vray_Scene'

    def _fill_ui(self, ui):
        ui['hidden'] = not os.path.exists(self.path()) and not self.is_versioned() \
                       or not self._actor_parent.use_static_cache.get()

class OpenSceneAction(ActionMirror):
    ICON = "maya"

    _shad_anim_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self.set_mirrored_action(self._shad_anim_parent.for_anim_scene.maya_edit)


class SubmitShortcut(ActionMirror):
    ICON = 'init-file'

    _task = flow.Parent()

    def __init__(self, parent, name):
        super(SubmitShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.build_actor_group.submit)


class GoToLastUpdateJobAction(GoToLastJobAction):

    _shad_anim = flow.Parent()

    def jobs_list(self):
        return [self._shad_anim.build_actor_group.jobs]


class ShadAnim(AssetTask):

    ICON = 'actor'
    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/assets"

    build_actor_action = flow.Child(SubmitShortcut).ui(hidden=True, label="Build Actor")
    open_for_anim = flow.Child(OpenSceneAction).ui(default=True)

    tools = flow.Child(MayaContextTools).ui(hidden=True)
    
    for_anim_scene = flow.Child(ForAnimScene)
    rumba_node = flow.Child(ForAnimRumbaNode).ui(hidden=True)
    static_cache = flow.Child(ActorStaticCache)
    static_vray_scene = flow.Child(ActorStaticVrayScene)
    all_render_cache = flow.Child(ActorAllRenderCache)

    publish = flow.Child(PublishAll)

    with flow.group("Pipe Stuff"):
        on_validate_options = flow.Child(OnValidateParams).ui(hidden=True)
        use_static_cache = flow.Param(False).ui(editable=False, hidden=True, editor='bool')
        build_actor_group = flow.Child(BuildActorGroup)
        log = flow.Child(EventLog).ui(hidden=True)
        last_job = flow.Child(GoToLastUpdateJobAction).ui(hidden=True)

    def env_namespace(self):
        return "Anim"

    def _execute_script_lines(self, script_lines, locals, globals):
        exec(''.join(script_lines), locals, globals)

    def execute_hook(self, worker, hook_path):
        worker.message("Executing Hook %s" % hook_path)
        _globals = globals()
        _globals["__path__"] = dir(hook_path)

        hook_script = []
        with open(hook_path) as fp:
            line = fp.readline()
            while line:
                hook_script.append(line)
                line = fp.readline()

        try:
            self._execute_script_lines(hook_script, {"flow_shad_anim": self}, _globals)
        except Exception as e:
            import traceback
            traceback.print_exc()
            ex_type, ex, tb = sys.exc_info()
            exception_line_no = traceback.extract_tb(tb)[-1][1] - 1
            raise RuntimeError("Error when executing hook {}:\n\"{}\" -> {}".format(
                hook_path, hook_script[exception_line_no][:-1], e,
            ))

    def make_for_anim(self, worker, bksn_set_name, for_anim_scene, after_reap_script):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import shading

        got_bake_stuff = True

        utils.reap_references(worker.message)

        if after_reap_script:
            self.execute_hook(worker, after_reap_script)
        else:
            worker.message("/!\\ No HOOK /!\\ ")

        try:
            utils.assert_selection_set_exists(bksn_set_name, worker.message)
        except Exception as e:
            worker.message(str(e))
            got_bake_stuff = False

        worker.message("Ensure VRay selection attributes exist")
        shading.bake_vray_selection(worker.message)

        utils.unlock_all(worker.message)
        utils.save_scene(for_anim_scene, worker.message)
        return got_bake_stuff

    def make_static_bake(self, worker, bksn_set_name, bksn_static_set_name, static_cache_write_path):
        from smks_studio.flow.common.dcc_scripts.maya import bake

        try:
            bake.bake_static_cache(bksn_static_set_name, bksn_set_name,
                                   static_cache_write_path, worker.message)
        except Exception as e:
            worker.message(str(e))
            return False
        return True

    def make_all_render_bake(self, worker, bksn_set_name, bksn_static_set_name, all_render_cache_path):
        """ Try to bake all stuff that are in BKSN and BKSN STATIC to an Alembic file
        :param worker:
        :param bksn_set_name:
        :param bksn_static_set_name:
        :param all_render_cache_path: path of the alembic
        :return:
        """
        from smks_studio.flow.common.dcc_scripts.maya import bake

        try:
            bake.bake_all_bksn(bksn_static_set_name, bksn_set_name,
                               all_render_cache_path, worker.message)
        except Exception as e:
            worker.message(str(e))
            return False
        return True


    def make_rumba_node(self, worker, rumba_node_file):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        try:
            import mtorba.exporter
        except ImportError as e:
            worker.message("Cannot Update Rumba node, Skipped ! " + str(e))
        else:
            worker.message("Update Rumba node")
            utils.ensure_file_exists(rumba_node_file, False, '', worker.message)
            try:
                mtorba.exporter.export(rumba_node_file)
            except Exception as e:
                import traceback
                worker.message("Error when creating Rumba node: \n%s" % traceback.format_exc())

    def export_vrscene(self, bksn_static_set_name, bksn_set_name, asset_name, worker):
        from smks_studio.flow.common.dcc_scripts.maya.bake import import_gpu_cache
        from smks_studio.flow.common.dcc_scripts.maya.utils import add_objects_to_set
        from smks_studio.flow.common.dcc_scripts.maya.utils import set_vray_selection_attributes
        from smks_studio.flow.common.dcc_scripts.maya.lighting import ensure_vray_loaded
        from smks_studio.flow.common.dcc_scripts.maya.utils import list_set_content
        from smks_studio.flow.common.dcc_scripts.maya.utils import get_shapes
        from maya import cmds

        self.static_vray_scene.add_to_versioning()
        self.static_vray_scene.create_new_version(version=None, also_validate=True)
        static_vray_scene_path = self.static_vray_scene.get_valid_dirname() + "/" + asset_name + ".vrscene"

        cmds.undoInfo(state=True)  # Undo queue can be disable
        # Start cleaning all meshes that were in Static BKSN
        cmds.undoInfo(openChunk=True)

        # Load V-Ray
        ensure_vray_loaded(worker.message, force=True)

        # Set the settings to get only the vrscenes
        cmds.setAttr("defaultRenderGlobals.currentRenderer", "vray", type="string")
        cmds.createNode('VRaySettingsNode', name='vraySettings')  # Need to be create by hands
        cmds.setAttr("vraySettings.vrscene_on", 1)
        cmds.setAttr("vraySettings.vrscene_render_on", 0)
        cmds.setAttr("vraySettings.misc_separateFiles", 1)
        cmds.setAttr("vraySettings.dontSaveImage", 1)
        cmds.setAttr("vraySettings.vrscene_filename", static_vray_scene_path, type="string")

        set_vray_selection_attributes(cmds.ls("|*"), self.asset.get_vray_user_attributes_str(), worker.message)

        static_shapes = get_shapes(list_set_content(bksn_static_set_name))
        normal_shapes = get_shapes(list_set_content(bksn_set_name))

        deletable_list = set()  # Object that can be delete
        for obj in cmds.ls(shapes=True):
            deletable_list.add(str(obj))

        cmds.delete(deletable_list - (static_shapes - normal_shapes))

        cmds.vrend(batch=True, vrsceneOnly=static_vray_scene_path, camera='persp')

        cmds.undoInfo(closeChunk=True)

        cmds.undo()



    def build_actor(self, worker, maya_settings, setup_scene,
                        bksn_set_name, for_anim_scene, rumba_node,
                        bksn_static_set_name, static_cache_write_path,
                        after_reap_script, also_validate, all_render_cache_path):

        from third_party.smks_core.utils.maya.animation import remove_all_anim_curves
        from smks_studio.flow.common.dcc_scripts.maya import utils as assets_module

        from smks_studio.flow.common.dcc_scripts.maya.bake import import_gpu_cache
        from smks_studio.flow.common.dcc_scripts.maya.utils import add_objects_to_set
        from smks_studio.flow.common.dcc_scripts.maya.utils import list_set_content
        from smks_studio.flow.common.dcc_scripts.maya.utils import get_shapes
        from maya import cmds

        NB_STEPS = 11

        asset_name = self.asset.name()

        worker.set_progress(1, NB_STEPS, 'Open Setup')

        self.for_anim_scene.add_to_versioning()

        # assets_module.open_scene(setup_scene, maya_settings, worker.message)
        # assets_module.save_scene(for_anim_scene, worker.message)

        worker.set_progress(3, NB_STEPS, 'Update For Anim')
        has_bake_stuff = self.make_for_anim(worker, bksn_set_name, for_anim_scene, after_reap_script)

        worker.set_progress(4, NB_STEPS, 'Update Static Bake')
        has_static_stuff = self.make_static_bake(worker, bksn_set_name, bksn_static_set_name, static_cache_write_path)

        if has_static_stuff or has_bake_stuff:
            worker.set_progress(5, NB_STEPS, 'Update All Render Bake')
            self.all_render_cache.add_to_versioning()
            self.make_all_render_bake(worker, bksn_set_name, bksn_static_set_name, all_render_cache_path)
            self.all_render_cache.do_publish('Publishing All Render Bake', also_validate)

        if not has_bake_stuff and not has_static_stuff:
            if self.for_anim_scene.is_versioned():
                self.for_anim_scene.trash_work.run(self.for_anim_scene.trash_work.OK)
            if self.static_cache.is_versioned():
                self.static_cache.trash_work.run(self.static_cache.trash_work.OK)
            raise RuntimeError("This asset is not valid ! Please check BKSN or other shit stuffs !")
        if not has_static_stuff:
            self.use_static_cache.set(False)

        worker.set_progress(7, NB_STEPS, 'Make Rumba Node')
        self.make_rumba_node(worker, rumba_node)

        if self.use_static_cache.get():
            worker.set_progress(8, NB_STEPS, 'Export Static Vrscene')
            self.export_vrscene(bksn_static_set_name, bksn_set_name, asset_name, worker)

            worker.set_progress(9, NB_STEPS, 'Clean STATIC_BKSN and import Alembic Static Cache as GPU cache ')
            static_shapes = get_shapes(list_set_content(bksn_static_set_name), worker.message)
            normal_shapes = get_shapes(list_set_content(bksn_set_name), worker.message)

            static_shapes = list(static_shapes - normal_shapes)

            for shape in static_shapes:
                if cmds.objExists(shape):
                    obj = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
                    cmds.delete(obj)

            gpu_Cache = import_gpu_cache(static_cache_write_path, asset_name + "_gpuCache")
            add_objects_to_set(gpu_Cache, bksn_static_set_name)
            assets_module.save_scene(for_anim_scene, worker.message)

        if not self.asset.is_animated():
            # If there are some keys in a controller, it can't be animated later in the animation scene
            worker.set_progress(10, NB_STEPS, 'Clean forgotten anim key')
            remove_all_anim_curves()
            assets_module.save_scene(for_anim_scene, worker.message)

        # This must be called to trigger next jobs in the pipeline:
        worker.set_progress(NB_STEPS-1, NB_STEPS, 'Triggering Validation Pipeline.')
        self.for_anim_scene.do_publish('Updated from Anim', also_validate)
        if has_static_stuff:
            self.static_cache.do_publish('(Re)Baked', also_validate)
            worker.action.set_use_static_cache(True)
        else:
            if self.static_cache.is_versioned():
                self.static_cache.trash_work.run(self.static_cache.trash_work.OK)


    def get_context_node(self):
        return self.tools
            
    def on_validate(self, rvs_file):
        if rvs_file == self.for_anim_scene:
            self.log.add_entry('Validate For Anim Scene', 'Well done Jolly Jumper !')

    def summary(self):
        summary = self.for_anim_scene.summary()
        jobs_summary = self.build_actor_group.jobs.summary()
        if jobs_summary:
            summary += "<br/>\n\t" + jobs_summary
        return summary

    def get_work_file(self):
        return self.for_anim_scene

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.SETUP]
