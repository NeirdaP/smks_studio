# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import datetime
import logging
import os
import tempfile

from kabaret import flow

from smks_studio.flow.common.action.maya import MayaEdit
from smks_studio.flow.common.action.maya_client_actions import MayaContext, UseCurrentSceneAsWorkAction
from smks_studio.flow.common.file.maya import MayaScene, MayaBinaryScene
from smks_studio.flow.common.file.versioning import VersionHistoryEntry, Versionable
from smks_studio.flow.common.jobs.local_job import SingleRunningJobs, MayaLocalJob, RunJobAction
from smks_studio.flow.common.jobs.worker.worker import FakeWorker
from smks_studio.flow.supa_nexus.dpa.file.work_file import Work


def repath_broken_textures(job, messager=None):
    import tempfile
    import shutil
    from smks_studio.utils.file import is_image
    from smks_studio.flow.burrow.products.images import TexturesFolder

    from smks_studio.flow.burrow.project.asset.actors import repair_texture_path
    from smks_studio.utils.file import compute_smart_path
    import maya.cmds as cmds

    errors = []
    processed = []
    file_nodes = cmds.ls(type='file')

    asset_textures = dict()

    for node in file_nodes:
        image_path = cmds.getAttr(node + '.fileTextureName')
        asset = image_path.replace('\\', '/').split('/Texturing/')[0].split('/')[-1]
        new_path = ''
        if asset:
            basename = os.path.basename(image_path)
            try:
                asset = job.root().project().assets.get_mapped(asset)
            except Exception:
                pass
            else:
                try:
                    texturing = asset.get_task("Texturing")
                except flow.MappedNameError:
                    pass
                else:
                    for output in texturing.outputs.mapped_items():
                        if output.folder.can_publish()[0]:
                            path = output.folder.path()
                            copy_dir = os.path.join(tempfile.gettempdir(), os.path.basename(path))
                            if os.path.isdir(copy_dir):
                                shutil.rmtree(copy_dir)
                            shutil.copytree(path, copy_dir,
                                            ignore=lambda dir, files:
                                            [f for f in files if
                                             not is_image(f) and not os.path.isdir(os.path.join(dir, f))])

                            output.file.do_publish("Auto Publish", True)
                            shutil.rmtree(path)
                            shutil.copytree(copy_dir, path,
                                            ignore=lambda dir, files:
                                            [f for f in files if
                                             not is_image(f) and not os.path.isdir(os.path.join(dir, f))])
                        else:
                            textures_path = output.get_direct_read_path(TexturesFolder.LOW_DIR)
                            if not os.path.isdir(textures_path) or not os.listdir(textures_path):
                                output.generate_multi_resolutions(asynchronous=False, optimize_images=True)

                            if asset.name() not in asset_textures:
                                asset_textures[asset.name()] = dict()

                                for texture in os.listdir(textures_path):
                                    base = texture.rsplit('.', 1)[0]
                                    asset_textures[asset.name()][base] = os.path.join(textures_path, texture)

                            base = basename.rsplit('.', 1)[0]
                            if base in asset_textures[asset.name()]:
                                new_path = asset_textures[asset.name()][base]

        if not new_path:
            new_path = repair_texture_path(image_path, low=True)
        else:
            new_path = repair_texture_path(new_path, low=True)

        if new_path != image_path:
            if os.path.isfile(compute_smart_path(new_path)):
                messager('\tChange path %s to %s' % (os.path.basename(image_path), new_path))
                cmds.setAttr(node + '.fileTextureName', new_path, type='string')
            else:
                messager('\tFailed to change path: cannot find valid path for %s (new_path=%s)'
                         % (os.path.basename(image_path), new_path))
                errors.append(os.path.basename(image_path))
    return processed, errors


class BuildMayaWorkJob(MayaLocalJob):
    _work = flow.Parent(2)

    update = flow.BoolParam()
    do_publish = flow.BoolParam()
    do_validate = flow.BoolParam()
    publish_message = flow.Param()

    def get_environment_namespace(self):
        try:
            return "Maya", self._work.get_environment_namespace()
        except Exception as e:
            logging.getLogger("kabaret.smks_studio.job").debug(str(e))
            return "Maya"

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        self._work.build(self, worker)

    def title(self):
        return "Make {} Job".format(self._work.type_name())


class FakeMayaWorker(FakeWorker):

    def warning(self, message):
        from qtpy import QtWidgets
        QtWidgets.QMessageBox.warning(None, "Update Warning", message)


class RepathTexturesJob(MayaLocalJob):
    _asset = flow.Parent(7)
    _task = flow.Parent(5)
    _work = flow.Parent(3)
    _group = flow.Parent(2)

    def get_blender_exe(self):
        return self._work.file.blender_edit._get_executable('')

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        worker.set_log_filename(self.get_log_filename())

        main_source = self._work.file
        utils.open_scene(main_source.working_path())
        processed, errors = repath_broken_textures(self, messager=worker.message)

        if errors:
            for error in errors:
                worker.warning('\tFailed to change path: cannot find valid path for %s' % error)

        message = "SMKS Repath (%s images processed)" % len(processed)
        utils.save_scene()
        main_source.do_publish(publish_message=message, also_validate=True)
        self._group.done.set(True)


class SubmitRepathTexturesJob(RunJobAction):

    def _configure_job(self, job, button):
        pass


class RepathTexturesJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return RepathTexturesJob


class SubmitRepathJob(RunJobAction):

    def _configure_job(self, job, button):
        pass


class RepathTexturesGroup(flow.Object):
    done = flow.BoolParam()
    jobs = flow.Child(RepathTexturesJobs).ui(expanded=True)
    submit = flow.Child(SubmitRepathJob)


class TaskUseCurrentSceneAsWorkAction(UseCurrentSceneAsWorkAction):
    """
    override the old revision with the current scene
    """

    _revision = flow.Parent(2)

    def get_work_scene(self):
        return self._revision._file


class MayaContextForRevision(MayaContext):
    """
    Override of Maya Context for old scene revisions, it allows to get back a revision
    """

    _revision = flow.Parent()

    supa_save = flow.Child(flow.Action).ui(hidden=True)
    revision_date = flow.Computed().ui(editor="label", label="")
    use_this_version_as_work = flow.Child(TaskUseCurrentSceneAsWorkAction)

    def get_edited_object(self):
        return self._revision._file

    def compute_child_value(self, child_value):
        import time
        version_date = time.localtime(self._revision.timestamp.get())
        if child_value is self.revision_date:
            self.revision_date.set(
                "<h4>This version is dated<h4>"
                "<h3>%s</h3>"
                "<h4>%s</h4>" % (time.strftime("%a, %d %b %Y", version_date), time.strftime("%H:%M:%S", version_date))
            )
        else:
            super(MayaContextForRevision, self).compute_child_value(child_value)


class ShotMayaVersionHistoryEntry(VersionHistoryEntry):
    _file = flow.Parent(3)
    _maya_context = flow.Child(MayaContextForRevision)

    def get_context_node(self):
        return self._maya_context


class EmptyMayaEdit(MayaEdit):

    _work = flow.Parent(2)

    @classmethod
    def default_maya_content(cls, scene_filename):
        file_content = \
            "//Maya ASCII 2015 scene" \
            "//Name: %s" \
            "//Last modified: %s" \
            "//Codeset: 1252" \
            "requires maya \"2015\";"
        return file_content % (scene_filename, datetime.datetime.now().isoformat().replace('T', ' '))

    @classmethod
    def ensure_file_exists(cls, path):
        if os.path.exists(path):
            return False

        try:
            os.makedirs(os.path.dirname(path))
        except OSError:
            pass

        default_file_content = cls.default_maya_content(path)
        with open(path, 'w') as fh:
            fh.write(default_file_content)

    def _get_edited_path(self, button):
        if self._work.get_task().inputs.mapped_names():
            empty_file = os.path.join(tempfile.gettempdir(), "untitled.ma")
            self.ensure_file_exists(empty_file)
            return empty_file
        return super(EmptyMayaEdit, self)._get_edited_path(button)


class _MayaWorkScene(MayaScene):

    maya_edit = flow.Child(EmptyMayaEdit).ui(label='Open in Maya')

    def version_entry_type(self):
        return ShotMayaVersionHistoryEntry


class MayaWork(Work):
    _maya_context = flow.Child(MayaContext)

    def get_environment_namespace(self):
        return self._task.get_environment_namespace()

    @classmethod
    def get_main_output_set_name_from_asset(cls, asset_name):
        from smks_studio.flow.burrow.project.asset.mod import MayaModAlembic
        return "{}{}".format(asset_name, MayaModAlembic.SET_SUFFIX)

    def get_main_output_set_name(self):
        return self.get_main_output_set_name_from_asset(self._task.get_entity().name())

    def _injection_provider(self, slot_name, default_type):
        if default_type == Versionable:
            return _MayaWorkScene
        return super(MayaWork, self)._injection_provider(slot_name, default_type)

    def on_maya_load(self):
        """
        Override this function to add start behavior when opening Maya
        """
        self._apply_open_hooks(work=self)

    def on_maya_save(self):
        """
        Override this function to add start behavior when opening Maya
        """
        self._apply_save_hooks(work=self)

    def get_context_node(self):
        return self._maya_context

    def get_build_work_job_type(self):
        return BuildMayaWorkJob

    def update_sets_inputs_casting_from_scene(self):
        from collections import defaultdict
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.burrow.project.set.set_dress import SetActorInput

        sets = defaultdict(list)
        inputs = self.get_task().inputs

        references = utils.ls(rf=True)
        for ref in references:
            try:
                namespace = utils.cmds.referenceQuery(ref, namespace=True)
            except RuntimeError:
                continue
            if namespace.startswith(':'):
                namespace = namespace[1:]
            if ":" not in namespace:
                continue
            set_namespace, asset_namespace = namespace.split(":")
            sets[set_namespace] += [asset_namespace]

        for set_name, asset_names in sets.items():
            if not inputs.has_mapped_name(set_name):
                continue
            set_input = inputs.get_mapped(set_name)
            if not isinstance(set_input, SetActorInput):
                continue
            set_casting = set_input.actors.mapped_items()
            casted_names = [i.name() for i in set_casting]
            casting_diff = set(casted_names) - set(asset_names)
            if not casting_diff:
                continue
            for diff in casting_diff:
                set_input.actors.remove(diff)

    def update_actors_types_from_scene(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.burrow.project.set.set_dress import SetActorInput
        references = utils.ls(rf=True)
        for ref in references:
            try:
                path = utils.reference_path(ref)
            except RuntimeError:
                continue
            try:
                namespace = utils.cmds.referenceQuery(ref, namespace=True)
            except RuntimeError:
                continue
            if namespace.startswith(':'):
                namespace = namespace[1:]
            inputs = self.get_task().inputs
            if ":" in namespace:
                set_namespace, asset_namespace = namespace.split(":")
                if not inputs.has_mapped_name(set_namespace):
                    continue
                set_input = inputs.get_mapped(set_namespace)
                if not isinstance(set_input, SetActorInput):
                    continue
                if not set_input.actors.has_mapped_name(asset_namespace):
                    continue
                actor_ipt = set_input.actors.get_mapped(asset_namespace)
                actor_ipt.actor.set_from_path(path)
            else:
                if not inputs.has_mapped_name(namespace):
                    continue
                actor_input = inputs.get_mapped(namespace)
                actor_input.actor.set_from_path(path)

    def synchronize_casting_from_scene(self):
        import maya.cmds as cmds
        from smks_studio.flow.burrow.project.asset.actors import MayaActor
        from smks_studio.flow.common.dcc_scripts.maya import utils
        main_asset = self._asset
        references = utils.ls(rf=True)

        existing = set(main_asset.casting.mapped_names())
        logger = logging.getLogger("kabaret.smks_studio.maya")

        added = []
        removed = []

        for ref in references:
            print("Process %s" % ref)

            try:
                namespace = cmds.referenceQuery(ref, namespace=True)
            except RuntimeError:
                continue
            if not cmds.referenceQuery(ref, isLoaded=True):
                continue

            if namespace.startswith(':'):
                namespace = namespace[1:]
            namespace = namespace.split(':')[0]
            if namespace.startswith('CM_'):
                continue
            try:
                sub_asset, id = namespace.rsplit('_id', 1)
            except ValueError:
                logger.warning("The namespace {} is not managed by the pipe".format(namespace))
                continue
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
                    cmds.lockNode(ref, l=False)
                    try:
                        ref = cmds.rename(ref, new_ref_name)
                    except RuntimeError as e:
                        print(e)
                    cmds.lockNode(ref, l=True)
                    utils.unload_reference(ref)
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

    def make_parent_object_from_asset_input(self, ipt):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.asset import CameraAsset
        asset = ipt.asset.get()
        group = ("ASSETS", asset.ASSET_SHORT_TYPE, asset.name())
        if isinstance(asset, CameraAsset):
            group = group[:-1]
        return maya_utils.make_transforms("|".join(group))

    def make_parent_object_from_input(self, ipt):

        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetInput
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput

        if isinstance(ipt, AssetInput):
            return self.make_parent_object_from_asset_input(ipt)

        elif isinstance(ipt, ProductRefInput):
            return self.make_parent_object_from_product_input(ipt)

    def make_parent_object_from_product_input(self, ipt):

        from smks_studio.flow.burrow.products.maya.baked import MayaSetActorAnimBaked, MayaSetActorGPUBaked, \
            AssetRef, MayaActorAnimBaked, MayaActorGPUBaked
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.asset import CameraAsset
        from smks_studio.flow.burrow.work_files.maya.lighting import MayaPreLightingWork
        product = ipt.product.get()
        if isinstance(product, MayaActorAnimBaked):
            if isinstance(product, (MayaSetActorAnimBaked, MayaSetActorGPUBaked)):
                set_baked = product._parent
                set_asset = product._parent.asset_from.get()
                group = (
                "ASSETS", set_asset.ASSET_SHORT_TYPE, set_asset.name(), "{}_grp".format(set_baked.namespace.get()))
            elif isinstance(product, AssetRef):
                return self.make_parent_object_from_asset_input(product.ref.get())
            else:
                asset = product.asset_from.get()
                group = ("ASSETS", asset.ASSET_SHORT_TYPE, asset.name())

                if isinstance(asset, CameraAsset):
                    group = group[:-1]
        elif isinstance(product, MayaPreLightingWork):
            return
        else:
            group = ("ASSETS", product.get_asset().ASSET_SHORT_TYPE)
        return maya_utils.make_transforms("|".join(group))

    def ingest_variation_input(self, variation_input):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        asset = variation_input.asset.get()
        path = variation_input.get_direct_read_path()
        parent_object = self.make_parent_object_from_input(variation_input)

        # Check if namespace already exists, if so, remove all of it's objects, and remove the namespace
        # This can happen in the case of an update inputs, since it's not a reference but a direct import, we have to
        # remove the previous import
        namespace = variation_input.namespace.get()
        if maya_utils.cmds.namespace(exists=namespace):
            references_under_namespace = maya_utils.cmds.ls("{}:*".format(namespace), type="reference", recursive=True)
            for ref in references_under_namespace:
                maya_utils.remove_reference(ref)
            objects_under_namespace = maya_utils.cmds.ls("{}:*".format(namespace))

            if objects_under_namespace:
                for obj in objects_under_namespace:
                    maya_utils.cmds.lockNode(obj, lock=False)
                maya_utils.cmds.delete(objects_under_namespace)
            # In case non-deletable objects exist in this namespace, move remaining objects of this namespace
            # to the root namespace
            maya_utils.cmds.namespace(moveNamespace=[namespace, ":"], force=True)

            maya_utils.cmds.namespace(removeNamespace=namespace)

        maya_utils.import_file(path, namespace=namespace, parent=parent_object)

        # Rename sets if related to casted asset
        old_selection_sets = maya_utils.cmds.ls("{}*".format(asset.name()), type="objectSet")
        for selection_set in old_selection_sets:
            new_name = selection_set.replace(asset.name(), self.get_task().get_entity().name())
            maya_utils.cmds.rename(selection_set, new_name)

        # Remove asset references in scene not found in casting of compound input

        item_content = set(variation_input.casting.mapped_names())
        asset_content = set(variation_input.asset.get().casting.mapped_names())
        ref_to_remove = asset_content.difference(item_content)

        for ref in list(ref_to_remove):
            ref_node = "{}:{}RN".format(variation_input.namespace.get(), ref)
            try:
                maya_utils.remove_reference(ref_node)
            except RuntimeError as e:
                logging.getLogger("kabaret.smks_studio").debug(
                    "Error when trying to delete reference {}: {}".format(ref_node, e)
                )

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput, VersionableInput
        from smks_studio.flow.supa_nexus.dpa.file.product import Product
        from smks_studio.flow.burrow.products.images import TexturesFolderProduct
        from smks_studio.flow.burrow.products.scene_description import SceneDescriptionJson
        from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.burrow.project.casting.variation_input import VariationInput

        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import shading
        from maya import cmds

        input_path = input.get_direct_read_path()

        ext = os.path.splitext(input_path)[1]
        version = None
        namespace = input.namespace.get()
        if not namespace:
            namespace = input.name()
        reference = ''
        enabled = input.enabled.get()
        parent = self.make_parent_object_from_input(input)

        if isinstance(input, VariationInput):
            self.ingest_variation_input(input)
            return

        elif isinstance(input, AssetActorInput):
            input = input.actor.get_actor()

        elif isinstance(input, ProductRefInput):
            version = input.version.get()
            input = input.product.get()

        if isinstance(input, Product) or isinstance(input, VersionableInput):
            if ext in ('.ma', '.mb', '.abc', '.fbx'):
                if os.path.abspath(input_path) != os.path.abspath(main_source_path):
                    if ext == '.fbx':
                        cmds.loadPlugin('fbxmaya.mll')

                    new_nodes = maya_utils.ensure_reference(
                        input_path,
                        namespace=namespace,
                        loaded=enabled,
                        messager=worker.message,
                        parent=parent
                    )
                    new_objects = cmds.ls(new_nodes)
                    if ext in ('.abc', '.fbx'):
                        maya_utils.apply_pipeline_scale(new_objects, ext,
                                                        input.export_origin.get(),
                                                        input.scale_info.get())

                    reference = input_path
            elif enabled:
                if isinstance(input, SceneDescriptionJson):
                    input.read_and_apply(MayaSceneDescription, sd_version=version)
                elif isinstance(input, TexturesFolderProduct):
                    shading.repath_texture(input_path, worker.message)
                    reference = input_path

        elif enabled and ext in ('.mb', '.ma', '.fbx', '.abc') and input_path != main_source_path:
            # For files not handled by smks_studio (which is not versioned)
            try:
                maya_utils.import_file(input_path, preserve_references=False, messager=worker.message)
            except Exception as e:
                worker.message(str(e))
        if reference:
            try:
                self.file.dependencies.list.add_item_from(input_path, input.file)
            except AttributeError:
                self.file.dependencies.list.add_item_from(input_path, input)

    def pre_configure_scene(self, job, worker):
        """
        Pre configure scene is called inside the building job, (we are in the dcc)
        It is called at the very beginning of the scene opening, just after opening the scene
        """
        pass

    def post_configure_scene(self, worker, is_update):
        """
        Post configure scene is called inside the building job, (we are in the dcc)
        It is called at the very end, just before saving the scene
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.remove_smooth_preview()
        utils.remove_foster_parents()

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
        """
        Method called in mayapy to create the scene and save it
        :param job: MayaLocalJob object to get job parameters
        :param worker: Kabaret session to make logging (use worker.show_message or worker.show_warning)
        :return:
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.utils.file import file_size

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
                    maya_utils.import_file(source_path, preserve_references=True, messager=worker.message)
                except Exception as e:
                    worker.message(str(e))

        self.file.dependencies.clear()
        errors = []
        warnings = []
        for i, input in enumerate(self._task.inputs.mapped_items()):
            worker.set_progress(1 + i, max, 'Ingest input {}'.format(input.name()))
            path = input.get_direct_read_path()
            try:
                self._ingest_input(worker, source_path, input, is_update)
            except Exception as e:
                import traceback
                traceback.print_exc()
                if not path or not os.path.exists(path) or file_size(path) < 100:
                    warnings.append(
                        (input.name(), "The input {} is invalid".format(os.path.basename(path)))
                    )
                    continue
                errors.append((input.name(), e, traceback.format_exc()))
        if warnings:
            warning = "\n".join(
                "Warning when handling {}: {}".format(name, str(w)) for (name, w) in warnings
            )
            worker.warning(warning)
        if errors:
            error = "\n".join(
                "Error when handling {}: {}".format(name, str(e)) for (name, e, _) in errors
            )
            raise RuntimeError(error)

        self.file.dependencies.lock.set(True)

        self.post_configure_scene(worker, is_update)

        # Apply hooks at the end
        worker.set_progress(90, 100, "Apply Init Hook")
        self._apply_init_hooks(work=self)

        worker.set_progress(95, 100, "Saving")
        maya_utils.save_scene(work_file, worker.message)
        if job.do_publish.get():
            worker.set_progress(2, 2, 'Publishing Scene.')
            message = job.publish_message.get() or ("Update Work" if is_update else "Build Work")
            self.file.do_publish(message, job.do_validate.get())

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()

    def mandatory_sets(self):
        """
        Return mandatory set name
        """
        main_output = self.get_main_output_set_name()
        if main_output:
            return [main_output]
        return []

    def optional_sets(self):
        """
        Return optional set name
        """
        pass

    def root_group(self):
        return ""


class MayaBinaryWork(MayaWork):

    def _injection_provider(self, slot_name, default_type):
        if default_type == Versionable:
            return MayaBinaryScene
        return super(MayaBinaryWork, self)._injection_provider(slot_name, default_type)
