# lib imports

import os
import logging

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

# kabaret.flow.objects imports

from ...action.maya_client_actions import MayaContext, OpenLibraryBrowserAction,\
    MayaToolActionScript, SupaSaveClientAction

# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from ...file.alembic import AlembicArchive
from ...file.rumba import RumbaNode
from ...event_log import EventLog
from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction
from ...utils.python import get_call_script
from ...utils.flow_utils import OnValidateOptions, ActionMirror, PublishAll


def init_shad_anim(worker, log_filename, maya_settings, setup_scene, bksn_set_name, shad_anim_scene):
    import smks_studio.flow.organ.organ_procs.assets as assets_module

    NB_STEPS = 3
    
    worker.set_log_filename(log_filename)
    worker.set_progress(1, NB_STEPS, 'Initializing Shad Anim.')
    assets_module.init_shad_anim(
        maya_settings, setup_scene, bksn_set_name, shad_anim_scene, worker.message
    )

    # This must be called to trigger next jobs in the pipeline:
    worker.set_progress(2, NB_STEPS, 'Triggering Validation Pipeline.')
    worker.action.on_validated_shad_anim()


class InitShadAnimJob(MayaLocalJob):

    _shad_anim = flow.Parent(3)
    _task_group = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._shad_anim.scene.get_environment_namespace()

    def _build_script(self):
        # do what you want to get the value of parameters:
        setup_scene = self.get_setup_scene()
        shad_anim_scene = self.get_shad_anim_scene()
        bksn_set_name = self.get_bksn_set_name()

        maya_settings = self.get_maya_settings()
        
        # turn the function to execute to python code
        def_script, call_script = get_call_script(
            init_shad_anim, 
            litteral_args='worker',
            log_filename=self.get_log_filename(),
            maya_settings=maya_settings,
            setup_scene=setup_scene,
            bksn_set_name=bksn_set_name,
            shad_anim_scene=shad_anim_scene,
        )
        return def_script+'\n'+call_script
    
    def get_setup_scene(self):
        return self._task_group.shad_anim.asset.setup.scene.get_valid_filename()

    def get_bksn_set_name(self):
        return self._task_group.shad_anim.asset.asset_config.bksn_set_name.get()

    def get_shad_anim_scene(self):
        return self._task_group.shad_anim.scene.filename.get()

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
    jobs = flow.Child(InitializeJobs).ui(sort_by="Date", sort_order="desc")


class UpdateForAnimJob(MayaLocalJob):

    validate = flow.Param(False).ui(editor='bool')
    _task_group = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._task_group.shad_anim.asset.setup.scene.get_environment_namespace()

    def run_job(self, worker):
        setup_scene = self.get_setup_scene()
        for_anim_scene = self.get_for_anim_scene()
        rumba_node = self.get_rumba_node()
        bksn_set_name = self.get_bksn_set_name()
        static_cache, static_cache_write_path = self.get_static_cache_paths()
        bksn_static_set_name = self.get_bksn_static_set_name()
        after_reap_script = self.get_after_reap_script()
        also_validate = self.validate.get()

        project = self.root().project()
        maya_settings = self.get_maya_settings()

        worker.set_log_filename(self.get_log_filename())
        self._task_group.shad_anim.make_for_anim(worker, maya_settings, setup_scene,
                                                   bksn_set_name, for_anim_scene,
                                                   rumba_node, bksn_static_set_name,
                                                   static_cache, static_cache_write_path,
                                                   after_reap_script, also_validate)

    def get_shad_anim_scene(self):
        return self._task_group.shad_anim.scene.filename.get()

    def get_for_anim_scene(self):
        return self._task_group.shad_anim.for_anim_scene.filename.get()

    def get_rumba_node(self):
        return self._task_group.shad_anim.rumba_node.filename.get()

    def get_bksn_set_name(self):
        return self._task_group.shad_anim.asset.asset_config.bksn_set_name.get()

    def get_setup_scene(self):
        return self._task_group.shad_anim.asset.setup.scene.get_valid_filename().replace('\\', '/')

    def get_static_cache_paths(self):
        return (
            self._task_group.shad_anim.static_cache.filename.get(),
            self._task_group.shad_anim.static_cache.filename.get()
        )

    def get_bksn_static_set_name(self):
        """
        :return: The name of the selection set which should contain static asset (which doesn't change in shot)
        """
        try:
            return self._task_group.shad_anim.asset.asset_config.bksn_static_set_name.get()
        except RuntimeError:
            logging.getLogger('kabaret.smks_studio.organ').warn('No BKSN Static set in %r' % self.oid())
            return None

    def get_after_reap_script(self):
        script = self._task_group.shad_anim.asset.bank.get_for_anim_script()
        if script:
            try:
                with open(script):
                    return script
            except Exception as e:
                logging.getLogger('kabaret.smks_studio.organ').warning("Error: %r\nCan't read %r" % (str(e), script))
        return ''
    
    def on_validated_for_anim(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._task_group.shad_anim.for_anim_scene.trigger_on_validate()

    def set_use_static_cache(self, b):
        self._task_group.shad_anim.use_static_cache.set(bool(b))

    def get_maya_settings(self):
        return self._task_group.shad_anim.get_settings().get_maya_settings_dict()


class SubmitUpdateForAnimAction(RunJobAction):

    _shad_anim = flow.Parent(2)
    validate = flow.Param(False).ui(editor='bool')
    
    def __init__(self, *args, **kwargs):
        super(SubmitUpdateForAnimAction, self).__init__(*args, **kwargs)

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
        super(SubmitUpdateForAnimAction, self).run(button)
        self._shad_anim.touch()

    def submit_from_shad_anim(self):
        self.run('any button')

    def submit_from_setup(self):
        self.run('any button')


class UpdateForAnimJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return UpdateForAnimJob
    
    def _update_stats(self, message):
        message.set('No Statistics for UpdateForAnim :/')


class UpdateForAnimGroup(SmksObject):

    ICON = 'job'

    shad_anim = flow.Parent()

    submit = flow.Child(SubmitUpdateForAnimAction)
    jobs = flow.Child(UpdateForAnimJobs).ui(sort_by="Date", sort_order="desc")


class OnValidateParams(OnValidateOptions):

    ICON = 'rvs_valid'

    update_for_anim = flow.Param(True).ui(editable=False)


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
    import smks_studio.flow.organ.organ_procs.assets.maya as maya_module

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
        import smks_studio.flow.organ.organ_procs.assets.maya
    except:
        set_failed('Cannot import smks_studio.flow.organ.organ_procs.maya module')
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
            
            
class CheckSceneClientAction(MayaToolActionScript):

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

    _actor_parent = flow.Parent()

    def path_basename(self):
        return self._actor_parent.asset.name() + '-Static_Cache.abc'

    def _fill_ui(self, ui):
        ui['hidden'] = not self.exists.get() and not self.is_reversionned.get() \
                       or not self._actor_parent.use_static_cache.get()


class OpenSceneAction(ActionMirror):
    ICON = "maya"
    SHOW_IN_PARENT_INLINE = True

    _shad_anim_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self._mirrored = self._shad_anim_parent.for_anim_scene.maya_edit


class OpenArchiveAction(ActionMirror):
    ICON = "alembic"
    SHOW_IN_PARENT_INLINE = True

    _shad_anim_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenArchiveAction, self).__init__(parent, name)
        self._mirrored = self._shad_anim_parent.static_cache.alembitch

    def allow_context(self, context):
        return super(OpenArchiveAction, self).allow_context(context) and self._shad_anim_parent.use_static_cache.get()


class SubmitShortcut(ActionMirror):
    ICON = 'init-file'

    _task = flow.Parent()

    def __init__(self, parent, name):
        super(SubmitShortcut, self).__init__(parent, name)
        self._mirrored = self._task.update_for_anim.submit


class GoToLastJobAction(flow.Action):

    _shad_anim = flow.Parent()

    def allow_context(self, context):
        return len(self._shad_anim.update_for_anim.jobs.mapped_names())

    def needs_dialog(self):
        return False

    def run(self, button):
        jobs = self._shad_anim.update_for_anim.jobs
        return self.get_result(goto=jobs.get_mapped(jobs.mapped_names()[-1]).oid())


class ShadAnim(AssetTask):

    ICON = 'actor'
    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/assets"

    build_actor = flow.Child(SubmitShortcut).ui(hidden=True)
    open_for_anim = flow.Child(OpenSceneAction).ui(default=True)
    open_cache = flow.Child(OpenArchiveAction)

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    on_validate_options = flow.Child(OnValidateParams).ui(hidden=True)
    
    for_anim_scene = flow.Child(ForAnimScene)
    rumba_node = flow.Child(ForAnimRumbaNode).ui(hidden=True)
    static_cache = flow.Child(ActorStaticCache)
    use_static_cache = flow.Param(False).ui(editable=False, hidden=True, editor='bool')
    publish = flow.Child(PublishAll).ui(hidden=True)

    update_for_anim = flow.Child(UpdateForAnimGroup)
    last_job = flow.Child(GoToLastJobAction).ui(hidden=True)

    log = flow.Child(EventLog).ui(hidden=True)

    def env_namespace(self):
        return "Anim"

    def build_for_anim_scene(self, worker, bksn_set_name, for_anim_scene, after_reap_script):
        from smks_studio.flow.organ.organ_procs.assets import maya
        import smks_studio.flow.organ.organ_procs.assets as assets_module
        import smks_studio.flow.organ.organ_procs.utils as utils

        got_bake_stuff = True

        assets_module.reap_references(worker.message)
        if after_reap_script:
            utils.exec_hook(after_reap_script, {'flow_shad_anim': self})
        else:
            worker.message("/!\\ No HOOK /!\\ ")

        try:
            maya.assert_selection_set_exists(bksn_set_name, worker.message)
        except Exception as e:
            worker.message(str(e))
            got_bake_stuff = False

        maya.unlock_all(worker.message)
        maya.save_scene_as(for_anim_scene, worker.message)
        return got_bake_stuff

    def make_static_bake(self, worker, bksn_set_name, bksn_static_set_name, static_cache_write_path):
        from smks_studio.flow.organ.organ_procs.assets import maya

        try:
            maya.bake_static_cache(bksn_static_set_name, bksn_set_name,
                                   static_cache_write_path, worker.message)
        except Exception as e:
            worker.message(str(e))
            return False
        return True

    def make_rumba_node(self, worker, rumba_node_file):
        from smks_studio.flow.organ.organ_procs import assets

        try:
            import mtorba.exporter
        except ImportError as e:
            worker.message("Cannot Update Rumba node, Skipped ! " + str(e))
        else:
            worker.message("Update Rumba node")
            assets.ensure_file_exists(rumba_node_file, False, '', worker.message)
            try:
                mtorba.exporter.export(rumba_node_file)
            except Exception as e:
                import traceback
                worker.message("Error when creating Rumba node: \n%s" % traceback.format_exc())

    def make_for_anim(self, worker, maya_settings, setup_scene,
                        bksn_set_name, for_anim_scene, rumba_node,
                        bksn_static_set_name,  static_cache, static_cache_write_path,
                        after_reap_script, also_validate):
        import smks_studio.flow.organ.organ_procs.assets as assets_module
        from smks_studio.flow.organ.organ_procs import utils

        NB_STEPS = 10

        worker.set_progress(1, NB_STEPS, 'Open Setup')

        assets_module.open_scene(setup_scene, maya_settings, worker.message)
        assets_module.save_maya_scene(for_anim_scene, worker.message)

        worker.set_progress(3, NB_STEPS, 'Update For Anim')
        has_bake_stuff = self.build_for_anim_scene(worker, bksn_set_name, for_anim_scene, after_reap_script)
        worker.set_progress(5, NB_STEPS, 'Update Static Bake')
        has_static_stuff = self.make_static_bake(worker, bksn_set_name, bksn_static_set_name, static_cache_write_path)

        if not has_bake_stuff and not has_static_stuff:
            utils.trash_file(for_anim_scene, worker.message)
            utils.trash_file(static_cache, worker.message)
            raise RuntimeError("This asset is not valid ! Please check BKSN or other shit stuffs !")

        worker.set_progress(7, NB_STEPS, 'Make Rumba Node')
        self.make_rumba_node(worker, rumba_node)

        # This must be called to trigger next jobs in the pipeline:
        worker.set_progress(NB_STEPS-1, NB_STEPS, 'Triggering Validation Pipeline.')
        utils.publish_file(for_anim_scene, 'Updated from Anim', also_validate, worker.message)
        if has_static_stuff:
            utils.publish_file(static_cache, '(Re)Baked', also_validate, worker.message)
            worker.action.set_use_static_cache(True)
        else:
            utils.trash_file(static_cache, worker.message)
        utils.publish_file(rumba_node, 'Updated from Anim', also_validate, worker.message)
        worker.action.on_validated_for_anim()
    
    def get_maya_context(self):
        return self.tools
            
    def on_validate(self, rvs_file):
        if rvs_file == self.scene:
            if self.on_validate_options.update_for_anim.get():
                self.log.add_entry('Validate Scene', 'Updating For Anim scene.')
                self.update_for_anim.submit.submit_from_shad_anim()
            else:
                self.log.add_entry('Validate Scene', 'Configured to not update For Anim scene...')
        
        elif rvs_file == self.for_anim_scene:
            self.log.add_entry('Validate For Anim Scene', 'Well done Jolly Jumper !')

    def summary(self):
        summary = self.for_anim_scene.summary()
        jobs_summary = self.update_for_anim.jobs.summary()
        if jobs_summary:
            summary += "<br/>\n\t" + jobs_summary
        return summary

    def get_work_file(self):
        return self.for_anim_scene

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.SETUP]
