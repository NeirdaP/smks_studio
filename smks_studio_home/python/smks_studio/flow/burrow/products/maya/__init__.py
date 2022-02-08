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


def local_to_server_refpath(input, force=False, messager=None):
    """Clean Maya Actors that have a bad path.
    It will take all Kabaret inputs and compare it with the scene. If one reference path is not accessible,
    it will then update the actor type in Kabaret depending on the one set in the Maya scene and replace the path
    with the one in Kabaret.
    """
    from maya import cmds
    from smks_studio.utils.file import make_smart_path
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
    # Clean maya actors
    namespace = input.namespace.get()
    refnode = namespace + 'RN'
    if not cmds.objExists(refnode):
        return '{}: does not exist in maya - check casting'.format(namespace)
    ref_filepath = cmds.referenceQuery(refnode, filename=True, withoutCopyNumber=True)
    if not force and os.path.exists(os.path.expandvars(ref_filepath)):
        return
    input.actor.set_from_path(ref_filepath)  # Set the correct actor type from reference filepath
    input_path = input.get_direct_read_path()
    input_path = make_smart_path(input_path)
    ext = os.path.splitext(input_path)[-1]
    if not input_path or not os.path.exists(os.path.expandvars(input_path)) or ext not in ('.ma', '.mb', '.abc'):
        # Ensure reference filepath is correct
        raise RuntimeError('The input path of %s is not correct: %r' % (namespace, input_path))
    maya_utils.change_reference(refnode, input_path, messager)
    maya_utils.load_reference(refnode, messager)


class MakeMayaProductJob(MayaLocalJob):

    _product = flow.Parent(2)

    do_publish = flow.BoolParam()
    do_validate = flow.BoolParam()
    publish_message = flow.Param()

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())

        self._product.build(self, worker)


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
        super(MayaProduct, self).pre_make_product()
        self.file.trash_local()

    def _injection_provider(self, slot_name, default_type):
        return MayaScene

    def get_make_product_job_type(self, for_source):
        return MakeMayaProductJob

    def _process_scene(self, job, worker):
        pass

    def _publish_from_job(self, worker, job, default_message=None):
        if job.do_publish.get():
            worker.message("Publish")
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                main_source = self.main_source.get()
                message = default_message or "Initialize Product From {}:{}".format(
                    main_source, main_source.get_valid_versions()
                )
            self.file.do_publish(message, job.do_validate.get())
            self.touch()

    def save_and_publish(self, worker, job, default_message=None):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        maya_utils.save_scene(str(self.file_path()), worker.message)
        self._publish_from_job(worker, job, default_message)


    def force_switch_actor(self, input, actor_type, condition,  messager=None):
        from maya import cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.utils.file import make_smart_path

        # Clean maya actors
        namespace = input.namespace.get()
        refnode = namespace + 'RN'
        if not cmds.objExists(refnode):
            return '{}: does not exist in maya - check casting'.format(namespace)

        if condition(namespace):
            input.actor.set(actor_type.type_name())
            path = make_smart_path(input.get_direct_read_path())
            maya_utils.change_reference(refnode, path)
            messager("%s : switch actor to %s" % (namespace, actor_type.type_name()))

    def fix_actors_paths(self, job, worker):
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.burrow.project.asset.actors import MayaActor, MayaAnimActor

        def matching_switch(namespace):
            from maya import cmds

            if namespace.split("_id")[0] in ("Mars_Day", "Nebulous_Cloudy", "Island_dusk", "Space"):
                return True
            # elif cmds.objExists(namespace+"RN"):
            #     all_edits = cmds.referenceQuery(namespace+"RN", editNodes=True, failedEdits=True)
            #     if any(edit.endswith("%s:c_rigAdd" % namespace) for edit in all_edits):
            #         return True
            return False

        max_inputs = len(self._task.inputs)
        for i, input in enumerate(self._task.inputs.mapped_items()):
            if isinstance(input, AssetActorInput) and input.enabled.get():
                if not isinstance(input.actor.get_actor(), MayaActor):
                    continue
                namespace = input.namespace.get()
                worker.set_progress(i, max_inputs, "Check actor %s" % namespace)

                r = self.force_switch_actor(input, MayaAnimActor, matching_switch, messager=worker.message)
                if not r:
                    r = local_to_server_refpath(input, force=True, messager=worker.message)
                if r:
                    worker.warning(r)

    def build(self, job, worker):
        """
        One of the main methods, it is used in the initialisation process/job to build the file.
        Use worker to notify the progression of your build
        It's run in a mayapy process so you can use maya.cmds
        :param LocalJob job: the Job object describing and running the initialisation process
        :param worker.WorkerSession worker: Kabaret session which host the job
        """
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
            try:
                sub_asset, id = namespace.rsplit('_id', 1)
                id = int(id)
            except ValueError:
                logger.warning("Cannot find asset for %s" % namespace)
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
                    added.append(dict(asset=sub_asset, cast_id=id))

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
