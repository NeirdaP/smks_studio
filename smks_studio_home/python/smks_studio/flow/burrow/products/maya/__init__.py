# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction

from smks_studio.flow.supa_nexus.dpa.file.product import Product

from smks_studio.flow.common.file.maya import MayaScene, MayaBinaryScene
from smks_studio.flow.common.jobs.local_job import MayaLocalJob


class MakeMayaProductJob(MayaLocalJob):

    _product = flow.Parent(2)

    do_publish = flow.BoolParam()
    do_validate = flow.BoolParam()
    publish_message = flow.Param()

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        worker.set_log_filename(self.get_log_filename())
        product_file = self._product.file.path()

        STEPS = 4

        worker.set_progress(0, STEPS, 'Initializing Scene.')
        maya_utils.open_scene(product_file, self._product.get_maya_settings(), worker.message)

        self._product.build(self, worker)

        worker.set_progress(3, STEPS, 'Publishing Scene.')
        maya_utils.save_scene(product_file, worker.message)

        message = "Synchronize Casting"
        self._product.file.do_publish(message, True)
        self._product.file.touch()


class SynchroCastingJob(MayaLocalJob):
    _product = flow.Parent(2)

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        worker.set_log_filename(self.get_log_filename())
        product_file = self._product.file.path()

        STEPS = 4

        worker.set_progress(1, STEPS, 'Initializing Scene.')
        maya_utils.open_scene(product_file, self._product.get_maya_settings(), worker.message)
        worker.set_progress(2, STEPS, 'Synchro Casting.')
        self._product.synchronize_casting_from_scene()
        worker.set_progress(4, STEPS, 'End Synchro Casting.')


class SynchroCastingJobs(SingleRunningJobs):
    _product = flow.Parent()

    def mapped_type(cls):
        return SynchroCastingJob


class SynchroCastingAction(RunJobAction):
    ICON = 'reset'

    _product = flow.Parent()

    DEFAULT_MESSAGE = 'Remake Kabaret Casting'
    OK = "Go For it Bro !"

    def _get_jobs(self, button):
        return self._product.synchro_casting_jobs

    def _configure_job(self, job, button):
        return


class MayaProduct(Product):

    FAMILY = "Maya"

    with flow.group("Synchro Casting"):
        synchro_casting_jobs = flow.Child(SynchroCastingJobs)
        synchro_casting = flow.Child(SynchroCastingAction)

    def pre_make_product(self):
        self.file.trash_local()

    def _injection_provider(self, slot_name, default_type):
        return MayaScene

    def get_make_product_job_type(self):
        return MakeMayaProductJob

    def _process_scene(self, job, worker):
        pass

    def _apply_hooks(self, job, worker):
        for hook in self.root().project().common_resources.hook_scripts.get_hooks(self):
            hook.apply(self)

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_assets_module
        
        super(MayaProduct, self).build(job, worker)

        source = self.main_source.get()
        product_file = self.file.path()

        STEPS = 4

        worker.set_progress(0, STEPS, 'Initializing Scene.')
        if source:
            maya_assets_module.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)
        else:
            maya_assets_module.open_new_scene(product_file, self.get_maya_settings(), worker.message)

        worker.set_progress(1, STEPS, 'Apply Hooks.')
        self._apply_hooks(job, worker)

        worker.set_progress(2, STEPS, 'Processing Scene.')
        self._process_scene(job, worker)

        worker.set_progress(3, STEPS, 'Publishing Scene.')
        maya_assets_module.save_scene(product_file, worker.message)
        if job.do_publish.get():
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product"
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()

    def synchronize_casting_from_scene(self):
        import maya.cmds as cmds
        from smks_studio.flow.burrow.project.asset.actors import MayaActor
        from smks_studio.flow.common.dcc_scripts.maya import utils
        main_asset = self._asset
        references = utils.ls(rf=True)

        existing = set(main_asset.casting.mapped_names())
        logger = logging.getLogger("kabaret.smks_studio.blender")

        added = []
        removed = []

        for ref in references:
            print("Process %s" % ref)

            try:
                namespace = cmds.referenceQuery(ref, namespace=True)
            except RuntimeError:
                continue
            if namespace.startswith(':'):
                namespace = namespace[1:]
            namespace = namespace.split(':')[0]
            sub_asset, id = namespace.rsplit('_id', 1)
            try:
                id = int(id)
            except ValueError:
                continue
            print("Find %s %s" % (sub_asset, id))
            casted = main_asset.casting.find(sub_asset, id)
            if not casted:
                try:
                    sub_asset = self.root().project().assets.get_mapped(sub_asset)
                except Exception as e:
                    print(e)
                else:
                    print("Not Found, add %s" % sub_asset)
                    casted = main_asset.casting.add(sub_asset, id,
                                                    origin="Synchro Casting of %s" % self.file.path_basename())
                    added.append(casted)

            if casted:
                path = utils.reference_path(ref)
                print("Found %s:%s" % (casted.reference_id.get(), path))
                input = self._task.inputs.get_input_from_asset(casted.asset.get(), casted.cast_id.get())
                if not input:
                    input = self._task.inputs.add_input_from_asset(casted.asset.get(), casted.cast_id.get())
                input.actor.set_from_path(path)
                print("\tActor %s:%s" % (input.name(), input.actor.get()))
                new_ref_name = "%sRN" % casted.reference_id.get()
                if ref != new_ref_name:
                    utils.unload_reference(ref)
                    try:
                        cmds.rename(ref, new_ref_name)
                    except RuntimeError:
                        pass
                    else:
                        ref = new_ref_name
                    utils.load_reference(ref)
                if casted.name() in existing:
                    existing.remove(casted.name())

        for name in existing:
            try:
                input = self._task.inputs.get_mapped(name)
                if not isinstance(input.actor.get_actor(), MayaActor):
                    continue
            except Exception as e:
                print(e)
                continue
            print("Remove %s" % name)
            removed.append(name)
            main_asset.casting.remove(name)

        if removed:
            main_asset.casting.notify_modification(removed, 'remove')
        if added:
            main_asset.casting.notify_modification(added, 'add')

        self._task.inputs.update_from_casting()

        logger.info("Synchronize Ended")
        print("\nSynchronize Ended\n\n")


class MayaBinaryProduct(MayaProduct):

    def _injection_provider(self, slot_name, default_type):
        return MayaBinaryScene
