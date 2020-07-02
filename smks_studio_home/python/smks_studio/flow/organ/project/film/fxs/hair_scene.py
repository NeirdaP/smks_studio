# lib imports

import os

from smks_kabaret.flow import SmksObject, SmksAction

import kabaret.flow as flow
from .fx_task import MayaFXScene
from smks_studio.flow.organ.jobs.local_job import MayaLocalJob, Jobs, RunJobAction
from ....action.maya_client_actions import MayaContext, SupaSaveClientAction


HAIR_SETUP_PREFIX = 'hair_setup_'


class InitHairSceneJob(MayaLocalJob):
    _hair = flow.Parent(3)
    _jobs = flow.Parent()

    version = flow.Param().ui(editable=False)

    def get_environment_namespace(self):
        return "Maya", self._hair.scene.get_environment_namespace()

    def get_hair_scene_filename(self):
        scene = self._jobs.hair_task.scene
        filename = scene.filename.get()
        return filename

    def get_cooked_scene(self, assert_exists=False):
        scene = self._jobs.hair_task.shot.bake.scene
        filename = scene.get_valid_filename().replace('\\', '/')
        if assert_exists:
            if not os.path.exists(filename):
                raise Exception('The VALID for Anim Scene does not exists! (%s)' % (filename,))
        return filename

    def get_log_filename(self):
        scene_filename = self.get_hair_scene_filename()
        log_path = os.path.normpath(
            scene_filename + '/../.log_files/.' + self.name() + '.log')  # use leading '.' to avoid versioning
        return log_path

    def run_job(self, worker):
        import smks_studio.flow.organ.organ_procs.assets as assets_module
        import smks_studio.flow.organ.organ_procs.assets.maya as maya_module
        from smks_studio.flow.organ.organ_procs import utils

        hair_scene = self.get_hair_scene_filename()
        cooked_scene = self.get_cooked_scene(assert_exists=True)

        maya_settings = self._hair.get_maya_settings()
        casting = self._hair.casting.mapped_items()

        NB_STEPS = 10

        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(1, NB_STEPS, 'Initializing Hair Scene.')

        messager = worker.message
        messager('====> cook_hair_scene %r' % hair_scene)

        asset_hair_ns = 'Hair'

        maya_module.open_new_scene(hair_scene, maya_settings.as_dict(), messager)
        maya_module.ensure_yeti_loaded(worker.message)

        first, last = self._hair.get_shot().get_range_with_preroll()

        maya_module.set_range(first, last, messager)
        worker.set_progress(2, NB_STEPS, 'Adding Anim Bake.')
        maya_module.add_reference(cooked_scene, 'AnimBake', messager)

        worker.set_progress(4, NB_STEPS, 'Cooking.')

        visited = set()
        for item in casting:
            if item.enabled.get():
                path = item.asset.get().fx_setup.hair.scene.get_valid_filename()
                if os.path.isfile(path):
                    bank_name, asset_type, asset_name, \
                        ref_index, ref_namespace, for_anim = item.get_anim_casting_infos()
                    namespace = HAIR_SETUP_PREFIX + ref_namespace

                    new_nodes = assets_module.ensure_is_casted(
                        bank_name, asset_type, asset_name, ref_index,
                        namespace, path, namespaced_group=True
                    )
                    assets_module.set_smks_attribute(new_nodes, ref_namespace)
                    assets_module.process_replacement_by_attr(ref_namespace, namespace,
                                                              False, visited, True, True,
                                                              worker.message, 'SmksHair')

        worker.set_progress(8, NB_STEPS, 'Saving.')
        maya_module.save_scene(messager)
        utils.publish_file(hair_scene, message='Initialized.', also_validate=False, messager=messager)
        self._hair.scene.touch()
        self._hair.touch()

    def get_maya_settings(self):
        return self._jobs.hair_task.get_settings().get_maya_settings_dict()

    def on_validated_hair_scene(self):
        # When a file is published/validated outside the flow, the on_validate is not
        # called. We do it ourselves:
        self._jobs.hair_task.scene.trigger_on_validate()


class InitHairSceneJobs(Jobs):
    hair_task = flow.Parent(2)

    @classmethod
    def mapped_type(cls):
        return InitHairSceneJob

    def columns(self):
        return ['Date', 'User', 'Status', 'Progress', 'Version', 'Message']

    def rows(self):
        rows = super(InitHairSceneJobs, self).rows()  # use super to have correct ordering
        ret = []
        for oid, infos in rows:
            ret.append((oid, infos))
            name = oid.rsplit('/', 1)[-1]  # UGGLY!!!! we should not assume that!
            job = self.get_mapped(name)
            infos['Version'] = job.version.get()
        return ret


class SubmitInitHairSceneAction(RunJobAction):

    def get_scene(self):
        return self._parent.hair_task.scene

    def _configure_job(self, job, button):
        pass

    def _get_jobs(self, button):
        return self._parent.jobs

    def get_buttons(self):
        if self.get_scene().exists.get():
            self.message.set('The Scene already exist !!!')
            return ['Overwrite and throw that work away.']
        else:
            self.message.set('This will initialize the hair scene.')
            return ['Let\'s do it !']


class InitHairSceneGroup(SmksObject):
    ICON = 'job'

    hair_task = flow.Parent()

    submit = flow.Child(SubmitInitHairSceneAction)
    jobs = flow.Child(InitHairSceneJobs).ui(sort_by="Date", sort_order="desc")


class HairScene(MayaFXScene):
    pass


class HairSceneTools(MayaContext):
    pass
