import logging
import os
from kabaret import flow
from smks_kabaret.flow import indexed_relation, SmksRelative, SmksAction
from smks_kabaret.utils import copy_child
from smks_kabaret.values.choices import SmksChoiceValue
from smks_studio.flow.burrow.products.maya import local_to_server_refpath
from smks_studio.flow.burrow.products.maya.blast import MayaAnimBlastProduct
from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription
from smks_studio.flow.burrow.project.asset import MayaAnimActor, MayaGPUActor
from smks_studio.flow.burrow.project.asset.actors import SceneDescriptionActor
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.common.action.maya_client_actions import MayaSupaSaveClientAction, MayaWorkContext, \
    AddToAdditionalAnimOutputAction, RemoveFromAdditionalAnimOutputAction, ShowPlayBlastManager, \
    CreateTexturePreviewAction
from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import controller
from smks_studio.flow.common.file.versioning import PublishAll


class AnimSupaSave(MayaSupaSaveClientAction):
    """
    We override supa save as we need to specify what status task to change as Anim has multiple task trackers
    """
    _work = flow.Parent(2)
    task = indexed_relation(SmksRelative(), 5)

    def get_child_relative_oid(self, relation):
        if relation is AnimSupaSave.task:
            return self._work.publish.task.oid()

        return super(AnimSupaSave, self).get_child_relative_oid(relation)


class ShowAnimPlayBlastManager(ShowPlayBlastManager):
    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    def get_publish_blast_action(self):
        return self._task.get_product_of_type(MayaAnimBlastProduct, create=True)._publish_blast

    def get_scene(self):
        return self._work.file

    def get_cameras(self):
        # TODO: set camera name from CameraTask
        return self._asset.get_cameras()


class UpdateInputsAction(SmksAction):
    """
    Deprecated (apply_set_dress not relevent anymore), use UpdateInputAction in maya_client_action
    """
    ICON = 'update_maya'

    _task = flow.Parent(4)
    _work = flow.Parent(2)

    only_missing = flow.BoolParam()
    apply_set_dress = flow.BoolParam(True)

    CANCEL, OK = 'Cancel', 'Update'
    DEFAULT_MESSAGE = "Update Inputs"

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.bake import reload_gpu_caches
        if button is self.CANCEL:
            return
        self._task.inputs.update_from_casting()
        self._work.update(only_missing=self.only_missing.get(), apply_set_dress=self.apply_set_dress.get())
        reload_gpu_caches()


class UpdateCamerasAction(flow.Action):
    ICON = 'camera'

    _task = flow.Parent(4)
    _work = flow.Parent(2)

    CANCEL, OK = 'Cancel', 'Update'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        from smks_studio.flow.burrow.work_files.maya import FakeMayaWorker
        from smks_studio.flow.burrow.project.asset import CameraAsset
        from smks_studio.flow.common.dcc_scripts.maya import utils
        if button is self.CANCEL:
            return

        settings = self._task.get_shot().get_settings()
        sequence_cam = settings.global_settings.use_one_cam_per_sequence.get()
        if sequence_cam:
            raise NotImplementedError("Not Yet Implemented for Sequence Cam")

        worker = FakeMayaWorker()
        shot = self._task.get_shot()

        camera_short_name = CameraAsset.ASSET_SHORT_TYPE
        camera_group_name = "ASSETS|{}".format(camera_short_name)
        camera_parent = utils.ls(camera_group_name) or utils.make_transforms(camera_group_name)
        if isinstance(camera_parent, list):
            camera_parent = camera_parent[0]

        if not shot.is_sequence():  # If Anim Shot
            self._work.load_shot_camera(shot, camera_parent, worker.message)
        else:
            self._work.post_configure_scene(worker, is_update=False)


class UpdateSoundsAction(SmksAction):
    ICON = 'sound'

    _work = flow.Parent(2)
    _shot = flow.Parent(6)

    CANCEL, OK = 'Cancel', 'Update'
    DEFAULT_MESSAGE = 'Update sounds'

    def run(self, button):
        if button is self.CANCEL:
            return

        if self._shot.shot.get():
            self._work.load_shot_sounds()
        else:
            shot_list = self._shot.get_sequence_shots()
            sequence_in = self._shot.montage.get_scene_range()[0]

            for shot in shot_list:
                if '_Sh' not in shot.name():
                    continue
                self._work.load_shot_sounds(shot, sequence_in)


class ImportStoryboardAction(flow.Action):
    _work = flow.Parent(2)
    _shot = flow.Parent(6)

    def allow_context(self, context):
        return self._shot.is_sequence()

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        first = self._shot.montage.first.get() + 1000
        last = self._shot.montage.last.get() + 1000

        board = self._shot.get_task('Reference_S')
        board_path_list = board.inputs.mapped_items()
        for board_path in board_path_list:
            import_path = board_path.get_direct_read_path()
            if import_path.endswith('.xml'):
                continue
            if 'WithInfo' in import_path:
                continue

            maya_utils.change_default_resolution(w=1920, h=1080)
            cam = maya_utils.create_camera_for_board(
                import_path, parent='ANIMATIC', frame_in=first, frame_out=last, offset=-1000)
            maya_utils.tear_off_clean_camera(cam)


class ImportPrevizAction(SmksAction):
    _work = flow.Parent(2)
    _shot = flow.Parent(6)

    def allow_context(self, context):
        return self._shot.is_sequence()

    def run(self, button):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import bake
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from .. import UbiPrevizMayaBaked

        try:
            previz_task = self._asset.get_task("Previz")
        except flow.MappedNameError:
            return

        previz = previz_task.get_product_of_type(UbiPrevizMayaBaked)
        if previz:
            existing = cmds.ls("UBI_PREVIZ|Cache")
            if existing:
                cmds.delete(existing)
                for reference in cmds.ls("UBI_CAM_*:*RN"):
                    utils.remove_reference(reference)
                try:
                    cmds.delete("UBI_PREVIZ")
                except Exception as e:
                    print(e)

            parent = cmds.ls("UBI_PREVIZ|Cache") or utils.make_transforms("UBI_PREVIZ|Cache")
            node = bake.import_gpu_cache(previz.get_direct_read_path(), prefix='UbiPreviz')
            cmds.parent(node, parent)
            parent = cmds.ls("UBI_PREVIZ|Cameras") or utils.make_transforms("UBI_PREVIZ|Cameras")
            shot_list = self._asset.get_sequence_shots()
            for shot in shot_list:
                if '_Sh' not in shot.name():
                    continue
                shot_camera_task = shot.get_task('Camera')
                for input in shot_camera_task.inputs.mapped_items():
                    input_path = input.get_direct_read_path()
                    if not input_path.endswith('.ma') or not "Camera" in input_path:
                        continue

                    ns = 'UBI_CAM_{0}'.format(shot.name())
                    cmds.namespace(set=':')
                    utils.import_file(input_path, namespace=ns,
                                      parent=parent[0] if isinstance(parent, list) else parent)


class SynchronizeCasting(flow.Action):
    ICON = 'update_casting'

    _work = flow.Parent(2)
    _anim = flow.Parent(4)
    do_update_scene = flow.BoolParam(False)

    def needs_dialog(self):
        return True

    def run(self, button):
        self._work.synchronize_casting_from_scene()
        if self.do_update_scene.get():
            self._work.update()


class ShowMayaEditShotAction(SmksAction):
    ICON = 'edit_shot'

    _work = flow.Parent(2)
    _shot = flow.Parent(6)

    def allow_context(self, context):
        return self._shot.is_sequence()

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.gui.edit_shot_gui import create_panel
        editor = create_panel(self._work)
        editor.show()


class UpdateRangeClientAction(flow.Action):
    _anim = flow.Parent(2)
    ICON = "timeline"

    def get_buttons(self):
        self.message.set('This will conform the scene playback range to the Montage range.')
        return ['Confirm', 'Cancel']

    def run(self, button):
        if button == 'Confirm':
            import sys
            from smks_studio.flow.common.dcc_scripts.maya import utils as maya_assets_module
            first, last = self._anim.get_scene_range()
            maya_assets_module.set_range(first, last, lambda x: sys.stderr.write('%s\n' % (x,)))
            return self.get_result(close=True)


class SaveRangeClientAction(flow.Action):
    _anim = flow.Parent(2)

    OK = 'Save Ranges in Kabaret'
    ICON = "timeline"

    def get_buttons(self):
        self.message.set('This will update the Montage range to match the scene playback range.')
        return [self.OK]

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.utils import get_range

        montage = self._anim.get_montage()
        first, last = get_range()
        montage.set_scene_range(first, last)
        print(first, last)
        return self.get_result(close=True)


class ShowActorsManager(SmksAction):
    ICON = 'actor'

    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import launcher
        launcher.run(AnimAssemblyController(self._task, self._work))


class FixRefPathsAction(SmksAction):
    """Clean Maya Actors that have a bad/local path"""
    _shot = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)
    force_all_references = flow.BoolParam(False)

    def needs_dialog(self):
        return True

    def run(self, button):
        for input in self._task.inputs.mapped_items():
            if isinstance(input, AssetActorInput):
                local_to_server_refpath(input, force=self.force_all_references.get())


class AnimAssemblyController(controller.KabaretAssemblyController):
    ACTORS = {
        MayaGPUActor.type_name(): MayaGPUActor,
        MayaAnimActor.type_name(): MayaAnimActor
    }


class ReloadAllGPUCacheAction(SmksAction):

    ICON = "update"

    def run(self, button):
        import logging
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        gpu_cache_list = cmds.ls(type='gpuCache')
        count = 0
        for gpuCache in gpu_cache_list:
            try:
                maya_utils.cmds.gpuCache(gpuCache, e=True, refresh=True)
            except Exception:
                pass
            else:
                count += 1
        logging.getLogger("kabaret.smks_studio").info("{} GPU Reloaded !".format(count))


class BaseMayaContextTools(MayaWorkContext):
    ICON = 'maya_tools'

    with flow.group("Anim"):
        playblast_manager = flow.Child(ShowAnimPlayBlastManager).ui(label="Supa Blast Manager")

    with flow.group("Inputs"):
        actors_manager = flow.Child(ShowActorsManager)
    # update_cameras = flow.Child(UpdateCamerasAction)
    # update_sounds = flow.Child(UpdateSoundsAction)
    # fix_refs_path = flow.Child(FixRefPathsAction)
    # import_board = flow.Child(ImportStoryboardAction)
    # import_previz = flow.Child(ImportPrevizAction)

    with flow.group("Pipe"):
        edit_shot = flow.Child(ShowMayaEditShotAction)
        update_maya_range = flow.Child(UpdateRangeClientAction)
        save_pipe_range = flow.Child(SaveRangeClientAction)
        save_casting = flow.Child(SynchronizeCasting)

    with flow.group("Tools"):
        create_texture_previews = flow.Child(CreateTexturePreviewAction)
        reload_all_gpu = flow.Child(ReloadAllGPUCacheAction)

    def on_maya_load(self):
        try:
            self._parent.on_maya_load()
        except AttributeError as e:
            pass

        super(BaseMayaContextTools, self).on_maya_load()


class BaseMayaAnimWork(MayaWork):
    _shot = flow.Parent(4)  # type: smks_studio.flow.burrow.project.shot.Shot
    _maya_context = flow.Child(BaseMayaContextTools)

    def on_maya_load(self):
        """
        Here we make sure the type of actors are correctly set,
        as reference of reference replacement can't be saved by maya,
        so we switch manually to the stored type in inputs on scene startup
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.burrow.project.set.set_dress import SetActorInput

        set_inputs = [i for i in self.get_task().inputs.mapped_items() if isinstance(i, SetActorInput)]
        actors_manager = AnimAssemblyController(self.get_task(), self.get_task().get_default_work())

        for set_input in set_inputs:
            set_input.update_actors_casting()
            set_namespace = set_input.namespace.get()
            for actor in set_input.actors.mapped_items():
                actor_namespace = "{}:{}".format(set_namespace, actor.namespace.get())
                ref_node = "{}RN".format(actor_namespace)

                try:
                    actors_manager.update_actor_ref_path(ref_node, actor_namespace)
                except Exception as e:
                    print("\tError when changing actor {}: {}".format(actor_namespace, e))
                else:
                    try:
                        utils.load_reference(ref_node)
                    except Exception as e:
                        self.logger.warning("\tError when loading {}: {}".format(ref_node, e))
        for ref in utils.cmds.ls(rf=True):
            asset_input = self.get_input_from_ref(ref)
            if not asset_input:
                utils.unload_reference(ref)
            else:
                enabled = asset_input.enabled.get()
                if not enabled:
                    utils.unload_reference(ref)

        utils.set_range(*self.get_scene_range())

    def initialize(self, force=False, **kwargs):
        """
        Override of initialize to check if there is a camera in Casting,
        and warn user about it before initializing
        If there is no camera in casting, a confirm dialog shows up

        """
        from smks_studio.flow.burrow.project.asset import CameraAsset
        from qt_utils.message_box import show_confirm_dialogue
        from qtpy import QtWidgets

        camera_in_casting = False
        for item in self._shot.casting.mapped_items():
            if isinstance(item.casted.get(), CameraAsset):
                camera_in_casting = True
                break
        if not camera_in_casting:
            button = show_confirm_dialogue(
                "No camera found in casting",
                "Are you sure to continue?",
                window_title="Initialize",
                window_icon="build"
            )
            if not button or button == QtWidgets.QMessageBox.No:
                return
        super().initialize(force, **kwargs)

    def get_input_from_ref(self, ref):
        from smks_studio.flow.burrow.project.set.set_dress import SetActorInput
        logger = logging.getLogger("kabaret.smks_studio")
        namespace = ref
        if namespace.endswith("RN"):
            namespace = namespace[:-2]

        # Check if the namespace contains ":", which would mean it's a set
        if ":" in namespace:
            try:
                set_namespace, asset_namespace = namespace.split(":")
            except ValueError:
                # For now sets cannot have more than one namespace,
                # so if there are more than one ":", something is wrong
                logger.debug("Namespace {} not handled by the pipe, skipping".format(namespace))
                return

            else:
                try:
                    set_input = self._task.inputs.get_mapped(set_namespace)
                except flow.MappedNameError:
                    logger.debug("No set input found for set '{}', skipping".format(namespace))
                    return
                else:
                    if not isinstance(set_input, SetActorInput):
                        return
                    try:
                        asset_input = set_input.actors.get_mapped(asset_namespace)
                        return asset_input
                    except flow.MappedNameError:
                        logger.debug(
                            "No asset input found for namespace "
                            "'{}' in set input '{}', skipping".format(namespace, set_input.name())
                        )
                        return

        else:
            try:
                asset_input = self._task.inputs.get_mapped(namespace)
            except flow.MappedNameError:
                logger.debug("No asset input found for namespace '{}', skipping".format(namespace))
                return
            else:
                return asset_input

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    def get_maya_settings(self):
        settings = self._task.get_settings().maya.as_dict()
        first, last = self._shot.get_montage().get_scene_range()
        settings["start"] = first
        settings["end"] = last
        return settings

    def pre_build_work(self):
        self._task.inputs.update_from_casting()

    def build(self, job, worker):

        super(BaseMayaAnimWork, self).build(job, worker)
        self.touch()

    def update(self, **kwargs):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.work_files.maya import FakeMayaWorker
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput

        try:
            import maya.cmds as cmds
        except ImportError:
            super(MayaWork, self).update(**kwargs)
        else:
            logger = logging.getLogger("kabaret.smks_studio.maya")
            source = self.main_source.get()
            source_path = ''
            if source:
                source_path = source.get_direct_read_path()

            worker = FakeMayaWorker()

            self.file.dependencies.clear()
            existing = [namespace for namespace in cmds.namespaceInfo(listOnlyNamespaces=True) if '_id' in namespace]

            for i, ipt in enumerate(self._task.inputs.mapped_items()):
                if isinstance(ipt, ProductRefInput):
                    continue
                try:
                    existing.remove(ipt.namespace.get())
                except ValueError:
                    pass
                if kwargs.get("only_missing"):
                    if isinstance(ipt, AssetActorInput):
                        if not isinstance(ipt.actor.get_actor(), SceneDescriptionActor):
                            if len(maya_utils.list_objects_in_namespace(ipt.namespace.get())):
                                continue

                if not kwargs.get("apply_set_dress", True):
                    if isinstance(ipt, AssetActorInput):
                        if isinstance(ipt.actor.get_actor(), SceneDescriptionActor):
                            continue
                self._ingest_input(worker, source_path, ipt, True)
            trash = cmds.ls("TRASH") or maya_utils.make_transforms('TRASH')
            for namespace in existing:
                for root in maya_utils.list_root_in_namespaces(namespace):
                    maya_utils.cmds.lockNode(root, lock=False)
                    try:
                        root = cmds.parent(root, trash)
                    except:
                        pass
                    cmds.hide(root)
            # logger.info('Post configuring\nprogress:%f' % (100 * (max-5) / max))

            self.file.dependencies.lock.set(True)
            self.post_configure_scene(worker, True)

    def get_casting_info(self, base_casting=None):
        return self._shot.get_casting_info(base_casting)

    def get_shots_info(self, base_casting=None):
        return self._shot.get_shots_info(base_casting)

    def set_shots_info(self, info):
        return self._shot.set_shots_info(info)

    def get_context_node(self):
        return self._maya_context

    def get_montage(self):
        return self._shot.montage

    def get_casting(self):
        return self._shot.get_casting()

    def scene_description_id_matching(self, for_asset_parent=None):
        return self._shot.scene_description_id_matching(for_asset_parent)

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from smks_studio.utils.file import make_smart_path
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.burrow.products.scene_description import SceneDescriptionJson
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
        import maya.cmds as cmds

        input_path = input.get_direct_read_path()
        # missing_asset_path = self.root().project().common_resources.maya_missing_actor

        ext = os.path.splitext(input_path)[1]
        namespace = input.namespace.get()
        enabled = input.enabled.get()

        handled = False
        reference = ''

        if isinstance(input, ProductRefInput):
            return

        if isinstance(input, AssetActorInput):
            parent = self.make_parent_object_from_actor_input(input)

            anim_input = input.actor.get_actor()
            try:

                if ext in ('.ma', '.mb', '.abc'):
                    if not input_path or not os.path.isfile(input_path):
                        raise RuntimeError("The input path of %s is not correct: %r" % (namespace, input_path))
                    ref_node = namespace + 'RN'
                    if is_update and cmds.objExists(ref_node) and maya_utils.reference_roots(ref_node):
                        if not enabled:
                            maya_utils.unload_reference(ref_node)
                        existing_path = maya_utils.reference_path(ref_node)
                        if input.asset.get().name() not in existing_path or 'VALID' not in existing_path:
                            input_path = make_smart_path(input_path)
                            try:
                                maya_utils.change_reference(namespace, input_path, messager=worker.message)
                            except RuntimeError as e:
                                worker.warning("Error on asset %s due to %s" % (namespace, e))
                                # maya_utils.change_reference(namespace, missing_asset_path.path(),
                                #                             messager=worker.message)
                        else:
                            worker.message("%s is already loaded" % ref_node)
                    else:
                        input_path = make_smart_path(input_path.replace('\\', '/'))

                        maya_utils.ensure_reference(input_path, namespace, parent=parent,
                                                    loaded=enabled, messager=worker.message)

                    if cmds.objExists(ref_node):
                        reference = input_path
                    handled = True
                elif isinstance(anim_input, SceneDescriptionJson) and enabled:
                    asset_parent = self._shot.casting.get_mapped(namespace)

                    def reparent_asset(namespace, asset):
                        for root in maya_utils.reference_roots(namespace):
                            maya_utils.cmds.lockNode(root, l=False)
                            try:
                                cmds.parent(root, parent)
                            except Exception as e:
                                print(root, parent, e)

                    anim_input.read_and_apply(MayaSceneDescription,
                                              sd_version=input.version.get(),
                                              asset_visitor=reparent_asset,
                                              id_matching=self.scene_description_id_matching(asset_parent))
                    for group in cmds.listRelatives("ASSETS", children=True):
                        children = cmds.listRelatives(group, children=True)
                        if children:
                            maya_utils.clean_unsed_transforms(cmds.listRelatives(group, children=True))
                        else:
                            cmds.delete(group)
                    handled = True

            except Exception as e:
                import traceback
                worker.message("Importing missing asset instead of %s due to %s" % (namespace, e))
                worker.message(traceback.format_exc())
                maya_utils.ensure_reference(missing_asset_path.path(), namespace=namespace, messager=worker.message)
                handled = True
        if reference:
            try:
                self.file.dependencies.list.add_item_from(input_path, input.file)
            except AttributeError:
                self.file.dependencies.list.add_item_from(input_path, input)

        if not handled:
            super(BaseMayaAnimWork, self)._ingest_input(worker, main_source_path, input, is_update)

    def get_shot_cameras(self):
        pass

    def load_shot_sounds(self, shot=None, sequence_in=0):
        from smks_studio.utils.file import make_smart_path
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        if not shot:
            self._shot.load_shot_sounds_in_maya()
        else:
            shot_in = sequence_in + int(shot.montage.first.get())
            sounds_list = shot.get_all_sounds()
            for sound in sounds_list:
                try:
                    sound = sound.replace('\\', '/')
                    sound_name = sound.split('/')[-1].split('.wav')[0]
                    maya_utils.add_sound(make_smart_path(sound), sound_name, shot_in)
                except:
                    continue

    def load_shot_camera(self, shot, camera_parent, messager):
        from smks_studio.utils.file import make_smart_path
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from .camera import CameraTask
        from .. import CameraMayaProduct
        from maya import cmds

        messager("Load Camera of Shot %s" % shot.name())

        shot_camera_task = shot.get_task_of_type(CameraTask, create=True)
        camera_product = None

        for out in shot_camera_task.outputs.mapped_items():
            camera_path = out.get_direct_read_path()
            if not camera_path.endswith('.ma'):
                continue
            if os.path.isfile(camera_path):
                camera_product = out

        if not camera_product or not os.path.isfile(camera_product.file_path()):
            shot_camera_task.reset_camera(True)
            camera_product = shot_camera_task.get_product_of_type(CameraMayaProduct)

        camera_path = camera_product.get_direct_read_path()
        messager("Camera path: %s" % camera_path)

        ns = 'CM_{0}'.format(shot.name())
        cmds.namespace(set=':')

        camera_smart_path = make_smart_path(camera_path)
        if cmds.namespace(exists=ns):
            ref_node = None
            try:
                ref_node = cmds.referenceQuery(camera_smart_path, referenceNode=True)
            except RuntimeError:  # no corresponding reference
                pass
            if ref_node:
                messager('EXISTS AND IS REFERENCED : {0}'.format(ns))
                camera_node_list = maya_utils.reload_reference(camera_smart_path, namespace=ns, messager=messager)
            else:
                messager('EXISTS BUT NOT REFERENCED : {0}'.format(ns))
                cmds.namespace(set=':')
                camera_node_list = maya_utils.add_reference(
                    camera_smart_path, namespace=ns, parent=camera_parent, messager=messager
                )
        else:
            messager('The Camera %s is not in the scene' % ns)
            camera_node_list = maya_utils.add_reference(
                camera_smart_path, namespace=ns, parent=camera_parent, messager=messager
            )

        self.file.dependencies.list.add_item_from(camera_smart_path, camera_product.file)

        alembic_node_list = cmds.ls(camera_node_list, type='AlembicNode')

        for alembic_node in alembic_node_list:
            offset_value = cmds.getAttr('{0}.offset'.format(alembic_node))
            camera_offset = offset_value + shot.montage.first.get()
            cmds.setAttr('{0}.offset'.format(alembic_node), camera_offset)

        return camera_node_list

    def _get_scene_camera_namespaces(self):
        import maya.cmds as cmds

        cameras = set()

        for namespace in cmds.namespaceInfo(listOnlyNamespaces=True, absoluteName=True):
            if namespace.startswith(':CM_'):
                nodes = cmds.namespaceInfo(namespace, listNamespace=True, dagPath=True, recurse=True)
                is_cam = any("ASSETS|CM|" in node for node in nodes)
                if is_cam:
                    cameras.add(namespace)
        return cameras

    def post_configure_scene(self, worker, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        messager = worker.message

        first, last = self._shot.montage.get_scene_range()

        maya_utils.set_range(first, last, messager)
        camera_parent = maya_utils.ls("ASSETS|CM") or maya_utils.make_transforms("ASSETS|CM")
        if isinstance(camera_parent, list):
            camera_parent = camera_parent[0]

        if not self._shot.is_sequence():  # If Anim Shot and not cam per shot
            sequence_cam = self._shot.get_settings().global_settings.use_one_cam_per_sequence.get()
            if not sequence_cam:
                self.load_shot_camera(self._shot, camera_parent, worker.message)

        # Hide all selection sets
        for selection_set in maya_utils.cmds.ls(type="objectSet"):
            maya_utils.cmds.setAttr("{}.hiddenInOutliner".format(selection_set), True)

        # Update actors types in inputs from actor types in scene
        for ref in maya_utils.cmds.ls(rf=True):
            asset_input = self.get_input_from_ref(ref)
            if not asset_input:
                continue

            enabled = maya_utils.cmds.referenceQuery(ref, isLoaded=True)
            asset_input.enabled.set(enabled)

            self.update_actors_types_from_scene()

    def update_is_available(self):
        return True

    def get_scene_range(self):
        return self._shot.get_scene_range()

    def set_scene_range(self, first, last):
        self._shot.set_scene_range(first, last)


class MayaAnimContext(BaseMayaContextTools):

    with flow.group("Publish"):
        supa_save = copy_child(BaseMayaContextTools.supa_save, AnimSupaSave)

    with flow.group("Outputs"):
        add_to_additional = flow.Child(AddToAdditionalAnimOutputAction)
        remove_from_additional = flow.Child(RemoveFromAdditionalAnimOutputAction)


class AnimTaskTypeChoice(SmksChoiceValue):
    """
    Combo box to choose the state of the current anim when publishing
    (eg: Blocking, Spline etc...)
    """
    _parent = flow.Parent()

    def choices(self):
        task = self._parent.get_task()
        choices = task.task_tracker.tracked_task_names()
        return choices

    def _fill_ui(self, ui):
        from smks_studio.utils.color import VALID_COLOR, SECONDARY_COLOR

        if self._parent.status.is_connected():
            prod_tracker = self.root().project().production_tracker_client()
            ui["icon"] = prod_tracker.ICON
            ui["tooltip"] = "Task type<br> <font style='color:{}'> " \
                            "Connected to <b >{}</b></font>".format(VALID_COLOR, prod_tracker.prod_tracker_name())

        else:
            ui["icon"] = "clipboard"
            ui["tooltip"] = "Task type<br> <font style='color:{}'> " \
                            "Not connected to prod tracker".format(SECONDARY_COLOR)

    def is_connected(self):
        task_tracker = self._parent.get_task().task_tracker
        default = self.choices()[0]
        status_obj = task_tracker.get_tracked_task(self.get() or default)
        return status_obj.is_connected()


class AnimPublishAction(PublishAll):
    """
    We override Publish action as we need to specify what status task to change as Anim has multiple task trackers
    """
    task = indexed_relation(flow.Param("", AnimTaskTypeChoice).ui(tooltip="Task to change the status"), 4)

    def apply_status(self, comment="", attachments=None):
        task_name = self.task.get()
        task_tracker = self._parent.get_task().task_tracker
        task_obj = task_tracker.get_tracked_task(task_name)
        task_obj.publish_status(self.status.get(), comment=self.publish_message.get(), attachments=attachments)


class MayaAnimWork(BaseMayaAnimWork):
    _maya_context = flow.Child(MayaAnimContext)
    publish = flow.Child(AnimPublishAction)

