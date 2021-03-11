# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import logging

from kabaret import flow

from smks_studio.flow.supa_nexus.dpa.file.work_file import Work

from smks_studio.flow.common.file.maya import MayaScene, MayaBinaryScene
from smks_studio.flow.common.jobs.local_job import MayaLocalJob
from smks_studio.flow.common.jobs.worker.worker import FakeWorker


class BuildMayaWorkJob(MayaLocalJob):

    _work = flow.Parent(2)

    update = flow.BoolParam()
    do_publish = flow.BoolParam()
    do_validate = flow.BoolParam()
    publish_message = flow.Param()

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        self._work.build(self, worker)


class FakeMayaWorker(FakeWorker):

    def warning(self, message):
        from qtpy import QtWidgets
        QtWidgets.QMessageBox.warning(None, "Update Warning", message)


class MayaWork(Work):

    def _injection_provider(self, slot_name, default_type):
        return MayaScene

    def get_build_work_job_type(self):
        return BuildMayaWorkJob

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
                    print("\tRenaming Reference %s to %s" % (ref, new_ref_name))
                    utils.unload_reference(ref)
                    cmds.lockNode(ref, l=False)
                    try:
                        ref = cmds.rename(ref, new_ref_name)
                    except RuntimeError as e:
                        print(e)
                    cmds.lockNode(ref, l=True)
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

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput, VersionableInput
        from smks_studio.flow.supa_nexus.dpa.file.product import Product
        from smks_studio.flow.burrow.products.images import TexturesFolderProduct
        from smks_studio.flow.burrow.products.scene_description import SceneDescriptionJson
        from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput

        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import shading

        input_path = input.get_direct_read_path()

        ext = os.path.splitext(input_path)[1]
        version = None
        namespace = input.namespace.get()
        reference = ''
        enabled = input.enabled.get()

        if isinstance(input, AssetActorInput):
            input = input.actor.get_actor()
        elif isinstance(input, ProductRefInput):
            version = input.version.get()
            input = input.product.get()

        if isinstance(input, Product) or isinstance(input, VersionableInput):
            if ext in ('.ma', '.mb', '.abc'):
                if os.path.abspath(input_path) != os.path.abspath(main_source_path):
                    maya_utils.add_reference(input_path, namespace=namespace, loaded=enabled,
                                             messager=worker.message)
                    reference = input_path
            elif enabled:
                if isinstance(input, SceneDescriptionJson):
                    input.read_and_apply(MayaSceneDescription, sd_version=version)
                elif isinstance(input, TexturesFolderProduct):
                    shading.repath_texture(input_path, worker.message)
                    reference = input_path

        elif enabled and ext in ('.mb', '.ma', '.fbx', '.abc') and input_path != main_source_path:
            # for files not handled by smks_studio (which is not versioned)
            try:
                maya_utils.import_file(input_path, preserve_references=False, messager=worker.message)
            except Exception as e:
                worker.message(str(e))
        if reference:
            try:
                self.file.dependencies.list.add_item_from(input_path, input.file)
            except AttributeError:
                self.file.dependencies.list.add_item_from(input_path, input)

    def pre_configure_scene(self, worker, is_update):
        pass

    def post_configure_scene(self, worker, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.remove_smooth_preview()

    def update(self, **kwargs):
        try:
            import maya.cmds
        except ImportError:
            super(MayaWork, self).update(**kwargs)
        else:
            source = self.main_source.get()
            source_path = ''
            if source:
                source_path = source.get_direct_read_path()

            worker = FakeMayaWorker()

            self.file.dependencies.clear()
            for i, input in enumerate(self._task.inputs.mapped_items()):
                self._ingest_input(worker, source_path, input, True)
            self.file.dependencies.lock.set(True)
            self.post_configure_scene(worker, True)

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        super(MayaWork, self).build(job, worker)

        is_update = job.update.get()
        source = self.main_source.get()
        source_path = ''

        if source:
            source_path = source.get_direct_read_path()
        work_file = self.file.working_path()

        max = 2 + len(self._task.inputs.mapped_names())

        worker.set_progress(0, max, 'Initializing Scene.')
        
        if is_update:
            maya_utils.open_scene(work_file, self.get_maya_settings(), worker.message)
        else:
            maya_utils.open_new_scene(work_file, self.get_maya_settings(), worker.message)
            self.pre_configure_scene(job, worker)
            if source_path and os.path.isfile(source_path):
                try:
                    maya_utils.import_file(source.path(), preserve_references=True, messager=worker.message)
                except Exception as e:
                    worker.message(str(e))

        self.file.dependencies.clear()
        for i, input in enumerate(self._task.inputs.mapped_items()):
            worker.set_progress(1+i, max, 'Ingest input %s' % input)
            self._ingest_input(worker, source_path, input, is_update)
        self.file.dependencies.lock.set(True)

        self.post_configure_scene(worker, is_update)

        maya_utils.save_scene(work_file, worker.message)
        if job.do_publish.get():
            worker.set_progress(2, 2, 'Publishing Scene.')
            message = job.publish_message.get() or ("Update Work" if is_update else "Build Work")
            self.file.do_publish(message, job.do_validate.get())

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()


class MayaBinaryWork(MayaWork):

    def _injection_provider(self, slot_name, default_type):
        return MayaBinaryScene
