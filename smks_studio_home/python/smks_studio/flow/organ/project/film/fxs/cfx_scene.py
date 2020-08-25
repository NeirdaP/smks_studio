# lib imports

import os

from smks_kabaret.flow import SmksObject

import kabaret.flow as flow
from smks_studio.flow.common.file.maya import MayaScene
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, Jobs, RunJobAction

FOR_CFX_NAMESPACE = 'ForCFX'
CFX_SETUP_PREFIX = 'cfx_setup_'
SKIP_AUTO_BS_SET = 'SKIP_AUTO_BS'


class InitForCFXSceneJob(MayaLocalJob):
    _group = flow.Parent(2)
    _task = flow.Parent(3)

    also_init_cfx = flow.Param(False).ui(editor='bool', editable=False)

    def get_environment_namespace(self):
        return "Maya", self._task.cfx.get_environment_namespace()

    def get_log_filename(self):
        for_cfx_scene_path = self.get_for_cfx_scene()
        log_path = os.path.normpath(
            for_cfx_scene_path + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def run_job(self, worker):
        from smks_studio.flow.organ.organ_procs.assets import maya
        from smks_studio.flow.organ.organ_procs import utils

        for_cfx_scene = self.get_for_cfx_scene()
        anim_archive_read_path = self.get_anim_archive_read_path()
        filter_attr_name = 'smks_asset_namespace'
        filter_attr_values = self.get_anim_filter_values()

        maya_settings = self.get_maya_settings()


        NB_STEPS = 10
        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing For-CFX Scene.')

        worker.message('Init For-CFX Scene %s' % (for_cfx_scene,))

        ok, why = utils.can_write(for_cfx_scene, True, worker.message)
        if not ok:
            raise Exception('Cannot save cooked scene: %s' % (why,))

        worker.set_progress(2, NB_STEPS, 'Opening New Scene.')
        maya.open_new_scene(for_cfx_scene, maya_settings, worker.message)

        worker.set_progress(3, NB_STEPS, 'Import Anim Bake.')
        maya.import_alembic_cache(anim_archive_read_path, None, "_ASSETS_", worker.message)

        worker.set_progress(5, NB_STEPS, 'Filtering Assets.')
        maya.filter_shape_by_attr(filter_attr_name, filter_attr_values, delete_others=True,
                                  messager=worker.message)

        worker.set_progress(8, NB_STEPS, 'Save.')
        maya.save_scene(worker.message)
        utils.publish_file(for_cfx_scene, '(Re)Init from Anim Archive', True, worker.message)

        # This must be called to trigger next jobs in the pipeline:
        worker.set_progress(NB_STEPS, NB_STEPS, 'Triggering Validation Pipeline.')
        worker.action.on_validated_for_cfx_scene()

        if self.also_init_cfx.get():
            job = self._group.cfx_task.init_cfx.jobs.create_job()
            job.run_job(worker)

    def get_for_cfx_scene(self):
        return self._group.cfx_task.for_cfx.filename.get()

    def get_anim_archive_read_path(self):
        vs_system = self.root().project().versioning_system()
        return vs_system.get_direct_read_path(self._group.cfx_task.get_shot().bake.archive)

    def get_anim_filter_values(self):
        filters = []
        for item in self._group.cfx_task.casting.mapped_items():
            if item.get_usable():
                filters.append(item.namespace.get())
        return filters

    def get_maya_settings(self):
        return self._group.cfx_task.get_maya_settings_dict()

    def on_validated_for_cfx_scene(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._group.cfx_task.for_cfx.trigger_on_validate()
        self._group.cfx_task.for_cfx.touch()
        self._group.cfx_task.touch()


class SubmitInitForCFXSceneAction(RunJobAction):
    also_init_cfx = flow.Param(False).ui(editor='bool')

    def get_buttons(self):
        if os.path.exists(self._parent.cfx_task.cfx.path()):
            self.message.set('Overwrite For-Cfx Scene ?')
        else:
            self.message.set('Confirm For-Cfx Scene creation ?')
        return super(SubmitInitForCFXSceneAction, self).get_buttons()

    def _configure_job(self, job, button):
        job.also_init_cfx.set(self.also_init_cfx.get())
        self.also_init_cfx.set(False)

    def run_without_confirm(self, also_init_cfx=False):
        self.also_init_cfx.set(also_init_cfx)
        self.run(self.OK)
        return self._parent.jobs.last_job()


class InitForCFXSceneJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return InitForCFXSceneJob

    def _update_stats(self, message):
        message.set('No Statistic for For-CFX scene init :/')


class InitForCFXSceneGroup(SmksObject):
    ICON = 'job'

    cfx_task = flow.Parent()

    submit = flow.Child(SubmitInitForCFXSceneAction)
    jobs = flow.Child(InitForCFXSceneJobs).ui(sort_by="Date", sort_order="desc")


class InitCFXSceneJob(MayaLocalJob):
    _group = flow.Parent(2)
    _task = flow.Parent(3)

    def get_environment_namespace(self):
        return "Maya", self._task.cfx.get_environment_namespace()
    
    def get_log_filename(self):
        cfx_scene_path = self.get_cfx_scene()
        # leading '.' avoid versioning
        log_path = os.path.normpath(cfx_scene_path+'/../.log_files/.'+self.name()+'.log')
        return log_path

    def run_job(self, worker):
        import maya.cmds as cmds
        from smks_studio.flow.organ.organ_procs import utils
        from smks_studio.flow.organ.organ_procs import assets as assets_module
        from smks_studio.flow.organ.organ_procs.assets import maya as maya_module

        for_cfx_scene = self._group.cfx_task.for_cfx
        cfx_scene = self._group.cfx_task.cfx
        first, last = self._group.cfx_task.get_shot().get_range_with_preroll()

        log_file = self.get_log_filename()
        worker.set_log_filename(log_file)

        maya_settings = self.get_maya_settings()
        casting = self._group.cfx_task.casting.mapped_items()

        nb_steps = 10 + len(casting)

        worker.set_progress(1, nb_steps, 'Initializing CFX Scene.')
        worker.set_progress(2, nb_steps, 'Init New Scene.')
        assets_module.open_new_scene(cfx_scene.path(), maya_settings, worker.message)
        worker.set_progress(2, nb_steps, 'Init New Scene.')

        worker.message('Init CFX Scene %s' % (cfx_scene,))

        vs_system = self.root().project().versioning_system()
        path = vs_system.get_direct_read_path(for_cfx_scene)
        if not os.path.exists(path):
            raise Exception('A VALID For-Cfx scene does not exists, cannot create Cfx scene (%r)' % (for_cfx_scene,))

        worker.set_progress(5, nb_steps, 'Open For CFX.')
        maya_module.add_reference(path, FOR_CFX_NAMESPACE, worker.message)
        maya_module.set_range(first, last, worker.message)

        visited = set()
        step = 7
        worker.set_progress(7, nb_steps, 'Populate CFX Setup.')
        for item in casting:
            step = step + 1
            if item.enabled.get():
                worker.set_progress(step, nb_steps, 'Add %s CFX Setup.' % item.name())
                path = item.asset.get().fx_setup.cfx_setup.scene.get_valid_filename()
                if os.path.isfile(path):
                    bank_name, asset_type, asset_name, \
                        ref_index, ref_namespace, for_anim = item.get_anim_casting_infos()
                    namespace = CFX_SETUP_PREFIX + ref_namespace
                    new_nodes = cmds.listRelatives(assets_module.ensure_is_casted(
                        bank_name, asset_type, asset_name, ref_index,
                        namespace, path, messager=worker.message, namespaced_group=True
                    ), allDescendents=True) or []
                    # assets_module.reload_reference(path)

                    nodes_to_export = set(assets_module.list_set_content(namespace+':'+SKIP_AUTO_BS_SET) or [])
                    assets_module.set_smks_attribute(new_nodes, '', worker.message)
                    assets_module.set_smks_attribute(list(set(new_nodes) - nodes_to_export), ref_namespace,
                                                     worker.message)
                    assets_module.process_replacement_by_attr('', namespace+':mod',
                                                              False, visited, True, False,
                                                              worker.message, 'SmksCFX')
                    assets_module.set_smks_attribute(list(nodes_to_export), ref_namespace, worker.message)

        assets_module.init_nucleus_initial_states(first, worker.message)

        worker.set_progress(nb_steps-1, nb_steps, 'Saving CFX.')
        assets_module.save_maya_scene(messager=worker.message)
        utils.publish_file(cfx_scene.path(), 'Initialize CFX', False, worker.message)

        worker.set_progress(nb_steps, nb_steps, 'End.')

        self._task.active.set(True)
        self._task.touch()
        cfx_scene.touch()

    def get_cfx_scene(self):
        return self._group.cfx_task.cfx.filename.get()
    
    def get_montage_range(self):
        first, last = self._group.cfx_task.get_shot().get_scene_range()
        return first, last

    def get_maya_settings(self):
        return self._group.cfx_task.get_maya_settings_dict()

    def on_validated_cfx_scene(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._group.cfx_task.cfx.trigger_on_validate()
        self._group.cfx_task.cfx.touch()
        self._group.cfx_task.touch()


class SubmitInitCFXSceneAction(RunJobAction):
    OK = 'Submit'
    FORCE = 'Yes, Throw my work away...'
    
    def get_buttons(self):
        if os.path.exists(self._parent.cfx_task.cfx.path()):
            self.message.set('WARNING: A Cfx Scene exists ! Overwrite ?')
            return [self.CANCEL, self.FORCE]
        else:
            self.message.set('Confirm Cfx Scene creation ?')
            return [self.CANCEL, self.OK]
    
    def _configure_job(self, job, button):
        pass
    
    def run(self, button):
        if button is self.CANCEL:
            return
        super(SubmitInitCFXSceneAction, self).run(button)
            
    def run_after_for_cfx_validation(self):
        self.run('Yes')


class InitCFXSceneJobs(Jobs):

    @classmethod
    def mapped_type(cls):
        return InitCFXSceneJob

    def _update_stats(self, message):
        message.set('No Statistic for cfx scene init :/')


class InitCFXSCeneGroup(SmksObject):

    ICON = 'job'

    cfx_task = flow.Parent()
    
    submit = flow.Child(SubmitInitCFXSceneAction)
    jobs = flow.Child(InitCFXSceneJobs).ui(sort_by="Date", sort_order="desc")


class ForCFXScene(MayaScene):
    _task = flow.Parent()

    def get_environment_namespace(self):
        return self._task.env_namespace()


class CFXScene(MayaScene):

    _task = flow.Parent()

    def get_environment_namespace(self):
        return self._task.env_namespace()
