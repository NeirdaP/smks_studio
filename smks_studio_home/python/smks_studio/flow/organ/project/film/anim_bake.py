"""
Anim Bake Module: Alembic + Cook
"""

import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

# smks_studio.flow.organ imports
from .shot_task import ShotTask, MayaShotTaskScene
from smks_studio.flow.common.event_log import EventLog
from smks_studio.flow.common.file.alembic import AlembicArchive

from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, \
    RunJobAction, PythonLocalJob, GoToLastJobAction

from smks_studio.utils.flow_utils import ActionMirror, OnValidateOptions


EXTRA_ANIM_SET_NAME = "EXTRA_ANIM"


class AnimCacheArchive(AlembicArchive):

    _bake = flow.Parent()

    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''

        task_name = self._bake.name()

        shot = self._bake.shot
        seq = shot.sequence
        film = seq.film

        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()

        return film_name+'_'+seq_name+'_'+shot_name+'-'+task_name+ext


class AnimMayaExtraAnim(MayaShotTaskScene):
    _bake = flow.Parent()

    def get_shot(self):
        return self._bake.shot

    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''

        return self.shot_basename() + "-ExtraAnim" + ext


class BakeJob(MayaLocalJob):
    _shot = flow.Parent(4)
    _anim_bake = flow.Parent(3)
    _bake_group = flow.Parent(2)

    also_validate = flow.BoolParam(False)

    def __init__(self, parent, name):
        super(BakeJob, self).__init__(parent, name)
        self._pulled = False
        self._original_local_mode = None

    def get_environment_namespace(self):
        return "Maya", self._shot.anim.scene.get_environment_namespace()

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import bake
        from smks_studio.flow.common.dcc_scripts.maya import shading
        from smks_studio.flow.common.file.file import LocalModeValue

        worker.set_log_filename(self.get_log_filename())
        NB_STEPS = 100

        anim_scene = self._bake_group.bake_task.shot.anim.scene

        self._pulled = False
        anim_scene_path = anim_scene.get_direct_read_path()
        worker.set_progress(1, NB_STEPS, 'Pulling Anim.')
        is_local = anim_scene.is_local()
        self._original_local_mode = anim_scene.force_local.get()

        if not is_local:
            try:
                anim_scene_path = anim_scene.pull_valid()
            except RuntimeError:  # more recent
                pass
            else:
                self._pulled = True
                anim_scene.force_local.set(LocalModeValue.REMOTE)
        else:
            # TODO: use local but ensure if it's the VALID version (To Dig)
            pass

        worker.set_progress(3, NB_STEPS, 'Prepare Bake.')
        alembic = self._bake_group.bake_task.archive
        alembic.add_to_versioning()
        alembic.pull_empty()
        alembic_write_path = alembic.local_path()

        extra_anim_scene = self._bake_group.bake_task.extra_anim

        settings = self._bake_group.bake_task.get_settings()
        maya_settings = settings.get_maya_settings_dict()

        first, last = self.get_bake_range()
        samples = self._bake_group.bake_task.bake_samples.get() or settings.global_settings.bake_samples.get()

        do_validate = self._anim_bake.is_workcase() or \
                      self.also_validate.get() or not os.path.exists(alembic.path())

        def progress_visitor(percent_progress):
            worker.set_progress(10 + percent_progress * 0.75, NB_STEPS, 'Alembic Baking...')

        worker.set_progress(5, NB_STEPS, 'Opening Anim.')
        utils.open_scene(anim_scene_path, maya_settings, worker.message)

        worker.set_progress(10, NB_STEPS, 'Storing Namespace.')

        attributes = dict()

        for item in self._shot.get_casting():
            asset = item.asset.get()
            attributes[item.namespace.get()] = asset.get_vray_user_attributes_str()

        utils.store_smks_attributes(attributes, worker.message)

        shading.bake_vray_selection(worker.message)

        bksn_shapes = set()
        for pattern in ["*:*_BKSN", "ADDITIONAL_BKSN"]:
            bksn_shapes.update(utils.get_shapes(utils.list_set_content(pattern)))

        extra_anim = utils.ls(EXTRA_ANIM_SET_NAME, sets=True, l=True)
        if extra_anim:
            worker.message("Found EXTRA_ANIM set, exporting extra anim")
            extra_anim_objects = utils.list_set_content(extra_anim)
            bksn_shapes.difference_update(utils.get_shapes(extra_anim_objects))
            extra_anim_scene.add_to_versioning()
            utils.export_scene(extra_anim_scene.path(), objects=extra_anim_objects, messager=worker.message)

        objects = list(bksn_shapes)
        bake.export_alembic_cache(
            os.path.abspath(alembic_write_path).replace('\\', '/'),
            objects=objects,
            start=first, end=last,
            messager=worker.message, samples=samples, progress_visitor=progress_visitor
        )

        worker.set_progress(90, NB_STEPS, 'Pushing to Server + Publish.')

        alembic.push_to_remote(remove_local=True)

        alembic.do_publish('(Re)Baked', do_validate)
        alembic.touch()
        if extra_anim:
            extra_anim_scene.do_publish("Export Extra", do_validate)
            extra_anim_scene.touch()
        self._bake_group.bake_task.touch()

    def final(self):
        if self._pulled:
            # if file has been pulled, restore old state
            anim_scene = self._bake_group.bake_task.shot.anim.scene
            if self._original_local_mode is not None:
                anim_scene.force_local.set(self._original_local_mode)
            anim_scene.trash_local()
        super(BakeJob, self).final()

    def get_maya_settings(self):
        return self._bake_group.bake_task.get_maya_settings_dict()

    def on_validated_alembic_cache(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._bake_group.bake_task.archive.trigger_on_validate()

    def get_bake_range(self):
        return self._bake_group.bake_task.get_range_with_preroll()


class SubmitBakeAction(RunJobAction):

    _anim_bake = flow.Parent(2)

    also_validate = flow.BoolParam(False)

    def __init__(self, *args, **kwargs):
        super(SubmitBakeAction, self).__init__(*args, **kwargs)
        if self._anim_bake.get_settings().global_settings.auto_validate_bake.get():
            self.also_validate.set_default_value(True)
            self.also_validate.set(True)

    def _configure_job(self, job, button):
        job.also_validate.set(self.also_validate.get())

    def submit_from_anim_validation(self):
        self.run('any button')

    def get_buttons(self):
        if not self._anim_bake.archive.can_edit():
            self.message.set("<font color='#F05656'>You cannot bake, someone else is already baking !</font>")
            return [self.CANCEL]
        return super(SubmitBakeAction, self).get_buttons()


class BakeJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return BakeJob

    def _update_stats(self, message):
        message.set('No Statistics for BakeJobs :/')


class BakeGroup(SmksObject):

    ICON = 'job'

    bake_task = flow.Parent()

    submit = flow.Child(SubmitBakeAction)  # type: SubmitBakeAction
    jobs = flow.Child(BakeJobs).ui(sort_by="Date", sort_order="desc", expanded=True)


class OnValidateArchiveParams(OnValidateOptions):

    ICON = 'rvs_valid'

    cook = flow.Param(True).ui(editor='bool')


class CookJob(MayaLocalJob):

    _shot = flow.Parent(4)
    _anim_bake = flow.Parent(3)
    _cook_group = flow.Parent(2)

    def get_environment_namespace(self):
        return "Maya", self._shot.lighting.scene.get_environment_namespace()

    def get_environment_dict(self):
        env_dict = super(CookJob, self).get_environment_dict()
        settings = self._shot.get_settings().as_dict()
        env_dict["OCIO"] = str(settings.get("ocio_config_file", '')).replace('\\', '/')
        return env_dict

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import substitution
        from smks_studio.flow.common.dcc_scripts.maya.bake import import_gpu_cache
        from maya import cmds

        inputs, replacements_namespaces = self.get_inputs_and_replacements()
        cooked_scene = self._cook_group.bake_task.scene
        scene_path = cooked_scene.path()

        maya_settings = self.get_maya_settings()
        vs_system = self.root().project().versioning_system()

        # turn the function to execute to python code

        NB_STEPS = 10

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Init Scene.')
        utils.open_new_scene(scene_path, maya_settings, worker.message)

        if not os.path.isfile(scene_path):
            cooked_scene.add_to_versioning()
            utils.save_scene()

        worker.set_progress(2, NB_STEPS, 'Loading alembic archives.')

        utils.ensure_alembic_loaded(worker.message)
        for input in inputs:
            path = input["path"]
            namespace = input.get('namespace')
            bank = input.get('bank')
            type = input.get('type')
            asset_name = input.get('asset_name')
            ref_index = input.get('ref_index')

            print(namespace)
            if namespace and namespace.endswith("_STATIC"):
                group_name = "|".join(['_ASSETS_', bank, type.title(), asset_name, asset_name + "_id" + str(ref_index) + '_gpu_cache'])
                import_gpu_cache(path, asset_name + "_gpuCache", parent=group_name)

            elif input.get('as_reference', False):
                new_nodes = utils.add_reference(path, namespace=namespace, messager=worker.message)
            else:
                new_nodes = utils.import_file(path, namespace=namespace, messager=worker.message)
            self._anim_bake.on_cook_input_added(path, namespace)

        visited = set()
        worker.set_progress(4, NB_STEPS, 'Process replacement.')
        for to_replace_namespace, replacer_namespace in replacements_namespaces:
            substitution.process_replacement_by_attr(to_replace_namespace, replacer_namespace,
                                             False, visited, False, True,
                                             messager=worker.message, handle_lo_to_hi=True)

        worker.set_progress(6, NB_STEPS, 'Saving.')
        utils.save_scene()
        cooked_scene.do_publish('(Re)Cooked', True)

    def get_alembic_read_path(self):
        # We must ensure it exists and is reversionned first!
        archive = self._cook_group.bake_task.archive
        return archive.get_direct_read_path()

    def get_inputs_and_replacements(self):
        from .anim import RumbaAnim

        inputs = []
        replacements = []
        inputs.append({'path': self.get_alembic_read_path(), 'position': (0,0,0), 'namespace': None})
        if isinstance(self._shot.anim, RumbaAnim):
            anim = self._shot.anim
            if os.path.isfile(anim.rumba_inputs.decors.get_direct_read_path()):
                inputs.append(
                    {'path': anim.rumba_inputs.decors.get_direct_read_path(), 'position': (0, 0, 0), 'namespace': None})
            if os.path.isfile(anim.rumba_inputs.cam.get_direct_read_path()):
                inputs.append(
                    {'path': anim.rumba_inputs.cam.get_direct_read_path(), 'position': (0, 0, 0), 'namespace': None})

        for item in self._shot.get_casting():
            asset = item.asset.get()
            if asset.shad_anim.use_static_cache.get():
                inputs.append(
                    {'path': asset.shad_anim.static_cache.get_direct_read_path(),
                     'position': (0, 0, 0), 'namespace': item.namespace.get() + '_STATIC',
                     'bank': asset.bank.name(),
                     'type': asset.asset_type_name(),
                     'asset_name': asset.name(),
                     'ref_index': item.cast_id.get()
                     })

        try:
            cloth_fxs = self._cook_group.bake_task.shot.fx.cloth_fx.cloth_fx_map
        except AttributeError:
            pass
        else:
            for cloth_fx in cloth_fxs.mapped_items():  # no more valid
                if cloth_fx.active.get():
                    namespaced_cfx = 'CFX_' + cloth_fx.name()
                    if os.path.isfile(cloth_fx.cfx_export.get_direct_read_path()):
                        inputs.append(
                            {'path': cloth_fx.cfx_export.get_direct_read_path(), 'position': (0, 0, 0),
                             'namespace': namespaced_cfx}
                        )
                        replacements.append(('', namespaced_cfx))

        extra_anim = self._cook_group.bake_task.extra_anim.get_direct_read_path()
        if extra_anim and os.path.isfile(extra_anim):
            inputs.append({'path': extra_anim, 'namespace': None, 'position': (0, 0, 0)})

        print("INPUTS", inputs)

        return inputs, replacements

    def get_namespace_to_alembic_override_cache(self):
        '''
        Returns a dict of namespace -> alembic file containing shapes that should replace the ones in the
        anim alembic.
        '''
        casting = self._cook_group.bake_task.shot.casting
        return casting.get_namespaced_anim_override_caches()

    def get_namespace_to_alembic_static_cache(self):
        '''
        Returns a dict of namespace -> alembic file containing the static cache of each asset
        in the casting having one.
        '''
        casting = self._cook_group.bake_task.shot.casting
        return casting.get_namespaced_static_caches()

    def get_cooked_scene(self):
        return self._cook_group.bake_task.scene.filename.get()

    def get_maya_settings(self):
        return self._cook_group.bake_task.get_maya_settings_dict()

    def on_validated_cooked(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._cook_group.bake_task.scene.trigger_on_validate()


class SubmitCookAction(RunJobAction):

    ICON = 'cook'

    def action_brief(self):
        return "Collect all lighting input (Anim, CFX, Shading...) for cooking one maya scene"

    def _configure_job(self, job, button):
        return

    def submit_from_archive_validation(self):
        jobs = self._get_jobs('')
        jobs.unlock(5)
        self.run('')


class CookJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return CookJob

    def _update_stats(self, message):
        message.set('No Statistics for CookJobs :/')


class CookGroup(SmksObject):

    ICON = 'job'

    bake_task = flow.Parent()

    submit = flow.Child(SubmitCookAction)  # type: SubmitCookAction
    jobs = flow.Child(CookJobs).ui(sort_by="Date", sort_order="desc", expanded=True)


class OnValidateCookParams(OnValidateOptions):

    ICON = 'rvs_valid'

    ensure_lighting_exists = flow.Param(True).ui(editor='bool')


class OpenSceneAction(ActionMirror):

    ICON = "maya"
    SHOW_IN_PARENT_INLINE = True

    _anim_bake_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self.set_mirrored_action(self._anim_bake_parent.scene.maya_edit)


class OpenCacheAction(ActionMirror):

    ICON = "alembic"
    SHOW_IN_PARENT_INLINE = True

    _anim_bake_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenCacheAction, self).__init__(parent, name)
        self.set_mirrored_action(self._anim_bake_parent.archive.maya)


class SubmitBakeActionMirror(SubmitBakeAction):
    _anim_bake = flow.Parent()

    ICON = "alembic"

    also_validate = flow.BoolParam(False)

    def _get_jobs(self, button):
        return self._parent.update_archive.jobs


class SubmitCookActionMirror(ActionMirror):

    ICON = 'cook'

    _anim_bake = flow.Parent()

    def __init__(self, parent, name):
        super(SubmitCookActionMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._anim_bake.update_scene.submit)


class GoToLastAnimBakeJobAction(GoToLastJobAction):

    _anim_bake = flow.Parent()

    def jobs_list(self):
        return [self._anim_bake.update_archive.jobs, self._anim_bake.update_scene.jobs]


class OnValidateRumbaInputsParams(OnValidateOptions):

    ICON = 'rvs_valid'

    ensure_rumba_scene = flow.Param(True).ui(editor='bool')


class RumbaInput(AlembicArchive):
    _exported = flow.Param([])


class RumbaInputs(ShotTask):
    ICON = 'alembic'
    root_namespace = flow.Param("_ASSETS_")

    cam = flow.Child(RumbaInput)  # type: RumbaInput
    actors = flow.Child(RumbaInput)  # type: RumbaInput
    decors = flow.Child(RumbaInput)  # type: RumbaInput

    with flow.group("Pipe Stuff"):
        on_validate_options = flow.Child(OnValidateRumbaInputsParams)  # type: OnValidateRumbaInputsParams

    def on_validate(self, rvs_file):
        if rvs_file == self.actors:
            if self.on_validate_options.ensure_rumba_scene.get():
                pass
                # self.shot.lighting.initialize.submit_from_bake_scene_validation()

    def summary(self):
        summary = self.cam.summary(prefix="Camera\t") + self.actors.summary(prefix="Actors\t")
        # jobs_summary = self.update_archive.jobs.summary()
        # if jobs_summary:
        #     summary += "<br/>\n\t" + jobs_summary
        # jobs_summary = self.update_scene.jobs.summary()
        # if jobs_summary:
        #     summary += "<br/>\n\t" + jobs_summary
        return summary

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.ANIM]


class AnimBake(ShotTask):

    HELP_LINK = "https://sites.google.com/supamonks.com/kabaret/organ/films/plans"
    ICON = 'alembic'

    open_archive = flow.Child(OpenCacheAction)  # type: OpenCacheAction

    update_archive_action = flow.Child(SubmitBakeActionMirror).ui(label="Update Bake")
    update_cook_action = flow.Child(SubmitCookActionMirror).ui(label="Cook")

    archive = flow.Child(AnimCacheArchive)  # type: AnimCacheArchive
    extra_anim = flow.Child(AnimMayaExtraAnim)  # type: AnimMayaExtraAnim
    scene = flow.Child(MayaShotTaskScene).ui(label='Cooked')

    with flow.group("Pipe Stuff"):
        root_namespace = flow.Param("_ASSETS_").ui(hidden=True)

        update_archive = flow.Child(BakeGroup)
        update_scene = flow.Child(CookGroup)

        bake_samples = flow.Param(None)
        on_validate_archive_options = flow.Child(OnValidateArchiveParams).ui(hidden=True)
        on_validate_cook_options = flow.Child(OnValidateCookParams)
        log = flow.Child(EventLog).ui(hidden=True)
        last_job = flow.Child(GoToLastAnimBakeJobAction)

    def on_validate(self, rvs_file):
        if rvs_file == self.archive:
            if self.on_validate_archive_options.cook.get():
                self.log.add_entry('Validate Archive', 'Submitting Cook job.')
                self.update_cook()
            else:
                self.log.add_entry('Validate Archive', 'Configured to not initialize lighting...')
        if rvs_file == self.scene:
            if self.on_validate_cook_options.ensure_lighting_exists.get() and \
                    not os.path.exists(self.shot.lighting.scene.path()):
                self.log.add_entry('Validate Archive', 'Ensuring Lighting scene exists.')
                self.shot.lighting.initialize.submit_from_bake_scene_validation()
            else:
                self.log.add_entry('Validate Archive', 'Configured to not initialize lighting...')

    def on_cook_input_added(self, path, namespace):
        """Called during cooked when an input (alembic or other) is added"""

    def update_cook(self):
        self.update_scene.submit.submit_from_archive_validation()

    def get_context_node(self):
        return self

    def summary(self):
        from smks_studio.flow.common.file import file_modification_date
        if file_modification_date(self.scene.path()) > file_modification_date(self.archive.path()):
            summary = self.scene.summary()
        else:
            summary = self.archive.summary()
        jobs_summary = self.update_archive.jobs.summary()
        if jobs_summary:
            summary += "<br/>\n\t" + jobs_summary
        jobs_summary = self.update_scene.jobs.summary()
        if jobs_summary:
            summary += "<br/>\n\t" + jobs_summary
        return summary

    def get_work_file(self):
        return self.archive

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.ANIM, UserDepartments.LIGHTING]


class SubmitRumbaArchiveActionMirror(SubmitBakeActionMirror):

    def _get_jobs(self, button):
        return self._parent.update_archive_from_rumba.jobs


class RumbaBakeJob(PythonLocalJob):
    _bake = flow.Parent(3)
    _shot = flow.Parent(4)

    block = flow.Param(False)  # Step Mode
    also_validate = flow.BoolParam(False)

    def get_environment_namespace(self):
        return "Maya", self._shot.anim.scene.get_environment_namespace()

    def get_log_filename(self):
        scene_filename = self._bake.archive.filename.get()
        log_path = os.path.normpath(
            scene_filename + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def run_job(self, worker):
        import subprocess
        import smks_studio
        import json

        from smks_studio.flow.organ.organ_procs.rumba import export_alembic
        worker.set_log_filename(self.get_log_filename())

        anim_scene = self.get_anim_scene()
        archive_path = self.get_alembic_write_path()
        first, last = self.get_anim_first_last()

        rumba = self._shot.anim.rumba_scene.rumba_edit
        env = rumba.get_environment_dict('')
        self._shot.anim.rumba_scene.add_to_versioning()
        env["PYTHONPATH"] = ';'.join([os.path.dirname(export_alembic.__file__), os.path.dirname(smks_studio.__file__)])
        settings = {'block': self.block.get()}
        command = [rumba._get_executable(''), "-l", "trace", '--no-gui', '--script',
                   os.path.join(os.path.dirname(export_alembic.__file__), 'worker.py'),
                   '--', 'export_alembic', '-%s-' % archive_path, str(first), str(last), json.dumps(settings),
                   '--', anim_scene]
        worker.message("Execute %s" % ' '.join(command))
        subprocess.check_call(command, env=env, stdout=worker._stdout, stderr=worker._stdout)
        self._bake.archive.do_publish('Export Rumba', self.also_validate.get())

    def get_anim_scene(self):
        return self._shot.anim.rumba_scene.get_valid_filename()

    def get_alembic_path(self):
        return self._bake.archive.filename.get()

    def get_alembic_write_path(self):
        archive = self._bake.archive
        archive.add_to_versioning()
        # WARNING: THE SERVER CAN'T HANDLE TOO QUICK close/open :( so:
        return archive.get_direct_write_path()

    def get_maya_settings(self):
        return self._bake.get_maya_settings_dict()

    def get_anim_first_last(self):
        return self._shot.montage.first.get(), self._shot.montage.last.get()


class RumbaBakeJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return RumbaBakeJob


class SubmitRumbaBakeJob(SubmitBakeAction):
    block = flow.Param(False).ui(editor="bool")  # Step Mode

    def _configure_job(self, job, button):
        job.block.set(self.block.get())


class RumbaBakeGroup(SmksObject):

    ICON = 'job'

    bake_task = flow.Parent()

    submit = flow.Child(SubmitBakeAction)
    jobs = flow.Child(RumbaBakeJobs).ui(sort_by="Date", sort_order="desc", expanded=True)


class GoToLastRumbaJobAction(GoToLastJobAction):

    _parent = flow.Parent()

    def allow_context(self, context):
        return len(self._parent.update_archive_from_rumba.jobs.mapped_names())

    def needs_dialog(self):
        return False

    def run(self, button):
        jobs = self._parent.update_archive_from_rumba.jobs
        return self.get_result(goto=jobs.get_mapped(jobs.mapped_names()[-1]).oid())


class RumbaBake(AnimBake):
    update_archive_from_rumba = flow.Child(RumbaBakeGroup).ui(hidden=True)
    update_archive_action = flow.Child(SubmitRumbaArchiveActionMirror).ui(hidden=True, label="Update Archive from Rumba")
    last_job = flow.Child(GoToLastRumbaJobAction)
