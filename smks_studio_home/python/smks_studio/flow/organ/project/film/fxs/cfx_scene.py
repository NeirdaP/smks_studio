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
        for_cfx_scene_path = self._group.cfx_task.for_cfx.path()
        log_path = os.path.normpath(
            for_cfx_scene_path + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import bake

        for_cfx_scene = self._group.cfx_task.for_cfx
        scene_path = for_cfx_scene.path()

        anim_archive_read_path = self.get_anim_archive_read_path()
        filter_attr_name = 'smks_asset_namespace'
        filter_attr_values = self.get_anim_filter_values()

        maya_settings = self.get_maya_settings()


        NB_STEPS = 10
        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing For-CFX Scene.')

        worker.message('Init For-CFX Scene %s' % scene_path)

        worker.set_progress(2, NB_STEPS, 'Opening New Scene.')
        utils.open_new_scene(scene_path, maya_settings, worker.message)

        worker.set_progress(3, NB_STEPS, 'Import Anim Bake.')
        bake.import_alembic_cache(anim_archive_read_path, None, "_ASSETS_", worker.message)

        worker.set_progress(5, NB_STEPS, 'Filtering Assets.')
        utils.filter_shape_by_attr(filter_attr_name, filter_attr_values, delete_others=True,
                                  messager=worker.message)

        worker.set_progress(8, NB_STEPS, 'Save.')
        utils.save_scene()
        for_cfx_scene.do_publish('(Re)Init from Anim Archive', True)

        if self.also_init_cfx.get():
            job = self._group.cfx_task.init_cfx.jobs.create_job()
            job.run_job(worker)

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

    submit = flow.Child(SubmitInitForCFXSceneAction)  # type: SubmitInitForCFXSceneAction
    jobs = flow.Child(InitForCFXSceneJobs).ui(sort_by="Date", sort_order="desc", expanded=True)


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
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import cfx
        from smks_studio.flow.common.dcc_scripts.maya import substitution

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
        utils.open_new_scene(cfx_scene.path(), maya_settings, worker.message)
        worker.set_progress(2, nb_steps, 'Init New Scene.')

        worker.message('Init CFX Scene %s' % (cfx_scene,))

        vs_system = self.root().project().versioning_system()
        path = vs_system.get_direct_read_path(for_cfx_scene)
        if not os.path.exists(path):
            raise Exception('A VALID For-Cfx scene does not exists, cannot create Cfx scene (%r)' % (for_cfx_scene,))

        worker.set_progress(5, nb_steps, 'Open For CFX.')
        utils.add_reference(path, namespace=FOR_CFX_NAMESPACE, messager=worker.message)
        utils.set_range(first, last, worker.message)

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
                        ref_index, ref_namespace, for_anim = item.get_anim_casting_info()
                    namespace = CFX_SETUP_PREFIX + ref_namespace
                    new_nodes = cmds.listRelatives(utils.ensure_is_casted(
                        bank_name, asset_type, asset_name, ref_index,
                        namespace, path, namespaced_group=True, messager=worker.message
                    ), allDescendents=True) or []
                    # assets_module.reload_reference(path)

                    nodes_to_export = set(utils.list_set_content(namespace+':'+SKIP_AUTO_BS_SET) or [])
                    utils.set_smks_attribute(new_nodes, '', worker.message)
                    utils.set_smks_attribute(list(set(new_nodes) - nodes_to_export), ref_namespace,
                                                     worker.message)
                    substitution.process_replacement_by_attr('', namespace+':mod',
                                                              False, visited, True, False, 'SmksCFX',
                                                              messager=worker.message)
                    utils.set_smks_attribute(list(nodes_to_export), ref_namespace, worker.message)

        cfx.init_nucleus_initial_states(first, worker.message)

        worker.set_progress(nb_steps-1, nb_steps, 'Saving CFX.')
        utils.save_scene(messager=worker.message)
        cfx_scene.do_publish('Initialize CFX', False)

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
    
    submit = flow.Child(SubmitInitCFXSceneAction)  # type: SubmitInitCFXSceneAction
    jobs = flow.Child(InitCFXSceneJobs).ui(sort_by="Date", sort_order="desc", expanded=True)


class ForCFXScene(MayaScene):
    _task = flow.Parent()

    def get_environment_namespace(self):
        return self._task.get_environment_namespace()


class CFXScene(MayaScene):

    _task = flow.Parent()

    def get_environment_namespace(self):
        return self._task.get_environment_namespace()
