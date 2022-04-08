# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import logging
import os
import re

from kabaret import flow
from smks_kabaret.flow import SmksAction
# smks_studio.flow.organ imports
from smks_studio.flow.burrow.products.maya import local_to_server_refpath
from smks_studio.flow.burrow.products.maya.attributes_json import (
    AttributesJsonProduct, ActorsAttributesJsonProduct,
    CameraDistanceJsonProduct
)
from smks_studio.flow.burrow.products.maya.baked import (
    MayaActorLayoutBaked, MayaActorAnimBaked, MayaAnimBaked
)
from smks_studio.flow.burrow.products.maya.blast import MayaBlastProduct
from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription
from smks_studio.flow.common.action.maya_client_actions import (
    MayaContext, ShowPlayBlastManager, CreateAdditionalBksnClientAction
)
from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import controller
from .anim_export import (
    ExportAnimData, AnimBakeMusterGroup, BakeAssetAnimGroup, ExportAnimDataJobs,
    MayaAnimProduct, MayaPreBakeProduct, ForAfterEffectsProduct
)
from .anim_ingest import AnimaBlastProduct
from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask
from smks_studio.flow.burrow.project.asset.actors import SceneDescriptionActor, MayaAnimActor, \
    MayaAssemblyActor, MayaGPUActor, MayaLayoutActor
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.common.task import SmksTaskStatusChoice
from smks_kabaret.flow import indexed_relation
from smks_studio.flow.common.action.maya_client_actions import SupaSaveClientAction, SetStatusToWipAction
from smks_kabaret.values.choices import SmksChoiceValue
from smks_studio.flow.supa_nexus.dpa.file.work_file import PublishAll
from smks_kabaret.flow import SmksRelative
from smks_studio.flow.burrow.project.admin import SendToProdTrackerValue
from smks_studio.flow.common.task.status import PublishTaskStatusChoice


class ShowAnimPlayBlastManager(ShowPlayBlastManager):

    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    def get_publish_blast_action(self):
        return self._task.get_product_of_type(MayaBlastProduct, create=True)._publish_blast

    def get_scene(self):
        return self._work.file

    def get_cameras(self):
        # TODO: set camera name from CameraTask
        return self._asset.get_cameras()


class KabaretAssemblyController(controller.AssemblyController):

    ACTORS = {
        MayaGPUActor.type_name(): MayaGPUActor,
        MayaLayoutActor.type_name(): MayaLayoutActor,
        MayaAnimActor.type_name(): MayaAnimActor
    }

    def __init__(self, task, work):
        super(KabaretAssemblyController, self).__init__()
        self._task = task
        self._work = work

    def available_actors_type(self):
        return list(self.ACTORS.keys())

    def get_actors_namespaces(self):
        return [input.namespace.get() for input in self._task.inputs.mapped_items()
                if isinstance(input, AssetActorInput)]

    def available_actors_types_for(self, actor_namespace):
        """
        return actors types names for the giving actor
        :param actor_namespace:
        :return: list of available Actor type for given actor
        """
        try:
            return self._task.inputs.get_mapped(actor_namespace.replace(':', '')).actor.choices()
        except flow.MappedNameError as e:
            print(e)
            return self.available_actors_type()

    def switch_actor(self, ref, actor_namespace, target_type):
        from smks_studio.flow.common.dcc_scripts.maya.utils import change_reference
        from smks_studio.utils.file import make_smart_path
        input = self._task.inputs.get_mapped(actor_namespace.replace(':', ''))
        try:
            input.actor.set(target_type)
        except flow.MappedNameError:
            # TODO: what can we do ?
            pass

        if self._work.file.is_local():
            local_path = input.pull_to_local()
            change_reference(ref, local_path)
            self._work.file.notify_local_dependency(local_path, input)
        else:
            path = make_smart_path(input.get_direct_read_path())
            change_reference(ref, path)
            self._work.file.notify_dependency(path, input)


class ShowActorsManager(SmksAction):

    ICON = 'actor'

    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import launcher
        launcher.run(KabaretAssemblyController(self._task, self._work))


class UpdateInputsAction(SmksAction):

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
            node = bake.import_gpu_cache(previz.get_direct_read_path(), namespace='UbiPreviz')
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

                    print("Import camera %s" % input)
                    ns = 'UBI_CAM_{0}'.format(shot.name())
                    cmds.namespace(set=':')
                    utils.import_file(input_path, namespace=ns, parent=parent[0] if isinstance(parent, list) else parent)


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
    _OK_BUTT = 'Save Ranges to Montage'

    _anim = flow.Parent(2)

    def get_buttons(self):
        self.message.set('This will update the Montage range to match the scene playback range.')
        return [self._OK_BUTT, 'Cancel']

    def run(self, button):
        if button != self._OK_BUTT:
            return
        from smks_studio.flow.common.dcc_scripts.maya.utils import get_range

        montage = self._anim.get_montage()
        first, last = get_range()
        montage.set_scene_range(first, last)
        return self.get_result(close=True)


class BaseMayaContextTools(MayaContext):
    ICON = 'maya_tools'

    pull_range = flow.Child(UpdateRangeClientAction)
    push_range = flow.Child(SaveRangeClientAction)
    create_additional_bksn = flow.Child(CreateAdditionalBksnClientAction)
    playblast_manager = flow.Child(ShowAnimPlayBlastManager).ui(label='PlayBlast Manager')
    update_inputs = flow.Child(UpdateInputsAction)
    synchro_casting = flow.Child(SynchronizeCasting)
    actors_manager = flow.Child(ShowActorsManager)
    update_cameras = flow.Child(UpdateCamerasAction)
    update_sounds = flow.Child(UpdateSoundsAction)
    fix_refs_path = flow.Child(FixRefPathsAction)
    import_board = flow.Child(ImportStoryboardAction)
    import_previz = flow.Child(ImportPrevizAction)
    edit_shot = flow.Child(ShowMayaEditShotAction)


class AnimTaskTypeChoices(SmksChoiceValue):

    _parent = flow.Parent()

    def choices(self):
        prod_tracker_task_names = self.root().project().admin.production_tracker
        return [prod_tracker_task_names.anim_blocking_task_name.get(),
                prod_tracker_task_names.anim_spline_task_name.get(),
                prod_tracker_task_names.anim_polish_task_name.get(),
                prod_tracker_task_names.anim_clean_task_name.get()]

    def _fill_ui(self, ui):
        from smks_studio.utils.color import VALID_COLOR, SECONDARY_COLOR

        if self._parent.status.is_task_connected():
            prod_tracker = self.root().project().production_tracker_client()
            ui["icon"] = prod_tracker.ICON
            ui["tooltip"] = "Task type<br> <font style='color:{}'> " \
                            "Connected to <b >{}</b></font>".format(VALID_COLOR, prod_tracker.prod_tracker_name())

        else:
            ui["icon"] = "clipboard"
            ui["tooltip"] = "Task type<br> <font style='color:{}'> " \
                            "Not connected to prod tracker".format(SECONDARY_COLOR)


class AnimSupaSave(SupaSaveClientAction):
    task = indexed_relation(SmksRelative(), 5)
    send_blast = indexed_relation(SmksRelative(), 5)

    def get_child_relative_oid(self, relation):
        if relation is AnimSupaSave.task:
            return self._work.publish.task.oid()
        if relation is AnimSupaSave.send_blast:
            return self._work.publish.send_blast.oid()
        return super(AnimSupaSave, self).get_child_relative_oid(relation)

    def run(self, button):
        super(AnimSupaSave, self).run(button)
        if self.send_blast.get():
            send_blast_action = self._context.get_task().outputs.get_product_of_type(MayaBlastProduct,
                                                                                     create=True).send_to_prod_tracker
            send_blast_action.task_status.set(self.status.get())
            send_blast_action.anim_type.set(self.task.get())
            send_blast_action.burn_in.set(True)
            send_blast_action.force_conversion.set(True)
            send_blast_action.conversion_preset.set("H264_1920_1080")
            send_blast_action.run(send_blast_action.OK)

class SetAnimStatusToWipAction(SetStatusToWipAction):
    task = flow.Param("", AnimTaskTypeChoices)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        wip_status = self.root().project().admin.task_statuses.work_in_progress.get().upper()
        self.OK = "Set to {}".format(wip_status)

        self.message.set("Select the task you want to switch to <font color=yellow><b>{}</b></font>".format(wip_status))
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return

        project = self.root().project()
        smks_task_names = project.admin.production_tracker
        task_name = self.task.get()

        task_status = self._context.blocking
        if task_name == smks_task_names.anim_spline_task_name.get():
            task_status = self._context.spline
        elif task_name == smks_task_names.anim_polish_task_name.get():
            task_status = self._context.polish

        smks_task_statuses = project.admin.task_statuses
        task_status.set(smks_task_statuses.work_in_progress.get().upper())


class MayaAnimContext(BaseMayaContextTools):
    supa_save = indexed_relation(flow.Child(AnimSupaSave), 6)


class BaseMayaAnimWork(MayaWork):

    _shot = flow.Parent(4)  # type: smks_studio.flow.burrow.project.shot.Shot
    _maya_context = flow.Child(BaseMayaContextTools)

    def get_maya_settings(self):
        settings = self._task.get_settings().maya.as_dict()
        first, last = self._shot.get_montage().get_scene_range()
        settings["start"] = first
        settings["end"] = last
        return settings

    def build(self, job, worker):
        self._task.inputs.update_from_casting()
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

            max = 10+float(len(self._task.inputs))

            # logger.info('Updating Scene\nprogress:0')
            for i, input in enumerate(self._task.inputs.mapped_items()):
                if isinstance(input, ProductRefInput):
                    continue
                # logger.info('Ingesting input %s\nprogress:%f' % (input.name(), 100*float(i)/max))
                try:
                    existing.remove(input.namespace.get())
                except ValueError:
                    pass
                if kwargs.get("only_missing"):
                    if isinstance(input, AssetActorInput):
                        if not isinstance(input.actor.get_actor(), SceneDescriptionActor):
                            if len(maya_utils.list_objects_in_namespace(input.namespace.get())):
                                continue
                if not kwargs.get("apply_set_dress", True):
                    if isinstance(input, AssetActorInput):
                        if isinstance(input.actor.get_actor(), SceneDescriptionActor):
                            continue
                self._ingest_input(worker, source_path, input, True)
            trash = cmds.ls("TRASH") or maya_utils.make_transforms('TRASH')
            for namespace in existing:
                print("REMOVE %s" % namespace)
                ref_node = namespace+'RN'
                for root in maya_utils.list_root_in_namespaces(namespace):
                    try:
                        root = cmds.parent(root, trash)
                    except:
                        pass
                    cmds.hide(root)
                if cmds.objExists(ref_node):
                    maya_utils.remove_objects_from_set([ref_node], "%s_Casting" % self._shot.name())
                    maya_utils.add_objects_to_set([ref_node], "%s_Uncasted" % self._shot.name())
                    maya_utils.unload_reference(ref_node)
            # logger.info('Post configuring\nprogress:%f' % (100 * (max-5) / max))

            self.file.dependencies.lock.set(True)
            self.post_configure_scene(worker, True)
            logger.info('Update Ended')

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
        missing_asset_path = self.root().project().common_resources.maya_missing_actor

        ext = os.path.splitext(input_path)[1]
        namespace = input.namespace.get()
        enabled = input.enabled.get()

        handled = False
        reference = ''

        if isinstance(input, ProductRefInput):
            return

        if isinstance(input, AssetActorInput):
            anim_input = input.actor.get_actor()
            try:
                parent = maya_utils.make_transforms('|'.join((
                    "ASSETS",
                    anim_input._asset.ASSET_SHORT_TYPE,
                    anim_input._asset.name()
                )))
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
                                worker.message("Importing missing asset instead of %s due to %s" % (namespace, e))
                                maya_utils.change_reference(namespace, missing_asset_path.path(),
                                                            messager=worker.message)
                        else:
                            worker.message("%s is already loaded" % ref_node)
                    else:
                        input_path = make_smart_path(input_path.replace('\\', '/'))
                        maya_utils.ensure_reference(input_path, namespace, parent=parent,
                                                    loaded=enabled, messager=worker.message)

                    if cmds.objExists(ref_node):
                        if enabled:
                            maya_utils.remove_objects_from_set([ref_node], "%s_Uncasted" % self._shot.name())
                            maya_utils.add_objects_to_set([ref_node], '%s_Casting' % self._asset.name())
                        else:
                            maya_utils.remove_objects_from_set([ref_node], "%s_Casting" % self._shot.name())
                            maya_utils.add_objects_to_set([ref_node], "%s_Uncasted" % self._shot.name())
                        reference = input_path
                    handled = True
                elif isinstance(anim_input, SceneDescriptionJson) and enabled:
                    asset_parent = self._shot.casting.get_mapped(namespace)

                    def reparent_asset(namespace, asset):
                        for root in maya_utils.reference_roots(namespace):
                            try:
                                cmds.parent(root, parent)
                            except Exception as e:
                                print(root, parent, e)

                    anim_input.read_and_apply(MayaSceneDescription,
                                              sd_version=input.version.get(),
                                              asset_visitor=reparent_asset,
                                              id_matching=self.sd_id_matching(asset_parent))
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
        import time
        from smks_studio.utils.file import make_smart_path
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from .camera import CameraTask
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
            self.load_shot_sounds()
            sequence_cam = self._shot.get_settings().global_settings.use_one_cam_per_sequence.get()
            if not sequence_cam:
                self.load_shot_camera(self._shot, camera_parent, worker.message)

    def update_is_available(self):
        return True

    def get_scene_range(self):
        return self._shot.get_scene_range()

    def set_scene_range(self, first, last):
        self._shot.set_scene_range(first, last)


class AnimPublishTaskStatusChoice(PublishTaskStatusChoice):

    def prod_tracker_task_dict(self):
        """
        Here we track the spline task in prod tracker as it is supposedly always needed
        It's dirty but meh
        :return: spline prod tracker task dict
        :rtype: dict()
        """
        task_name = self.root().project().admin.production_tracker.anim_spline_task_name.get()
        return self.get_prod_tracker_task_from_name(task_name)


class SendBlastToProdTrackerValue(SendToProdTrackerValue):
    _parent = flow.Parent()

    def _fill_ui(self, ui):
        super(SendBlastToProdTrackerValue, self)._fill_ui(ui)
        if not self._parent.status.is_task_connected():
            ui["hidden"] = True


class AnimPublishAction(PublishAll):

    status = indexed_relation(flow.Param("", AnimPublishTaskStatusChoice), 4)
    task = indexed_relation(flow.Param("", AnimTaskTypeChoices).ui(tooltip="Task to change the status"), 4)
    send_blast = indexed_relation(flow.Param(False, SendBlastToProdTrackerValue).ui(
        tooltip="Sends last valid blast to prod tracker"), 4)

    def apply_status(self):

        if self.send_blast.get():
            return

        try:
            task_name = self.task.get()
            task = self._parent.get_task()
            smks_task_names = self.root().project().admin.production_tracker

            smks_task = task.blocking
            if task_name == smks_task_names.anim_spline_task_name.get():
                smks_task = task.spline
            elif task_name == smks_task_names.anim_polish_task_name.get():
                smks_task = task.polish
            elif task_name == smks_task_names.anim_clean_task_name.get():
                smks_task = task.clean

            smks_task.publish_status(self.status.get(), self.publish_message.get())

        except AttributeError as e:
            logger = logging.getLogger("kabaret.smks_studio")
            logger.debug(e)

    def run(self, button):
        super(AnimPublishAction, self).run(button)
        if self.send_blast.get():

            send_blast_action = self._parent.get_task().outputs.get_product_of_type(MayaBlastProduct,
                                                                             create=True).send_to_prod_tracker
            send_blast_action.task_status.set(self.status.get())
            send_blast_action.anim_type.set(self.task.get())
            send_blast_action.burn_in.set(True)
            send_blast_action.force_conversion.set(True)
            send_blast_action.conversion_preset.set("H264_1920_1080")
            send_blast_action.publish_message.set(self.publish_message.get())

            send_blast_action.run(send_blast_action.OK)


class MayaAnimWork(BaseMayaAnimWork):
    _maya_context = flow.Child(MayaAnimContext)
    publish = flow.Child(AnimPublishAction)


class AnimBlockingTaskStatusChoice(SmksTaskStatusChoice):

    def prod_tracker_task_dict(self):

        task_name = self.root().project().admin.production_tracker.anim_blocking_task_name.get()
        return self.get_prod_tracker_task_from_name(task_name)


class AnimSplineTaskStatusChoice(SmksTaskStatusChoice):

    def prod_tracker_task_dict(self):

        task_name = self.root().project().admin.production_tracker.anim_spline_task_name.get()
        return self.get_prod_tracker_task_from_name(task_name)


class AnimPolishTaskStatusChoice(SmksTaskStatusChoice):

    def prod_tracker_task_dict(self):

        task_name = self.root().project().admin.production_tracker.anim_polish_task_name.get()
        return self.get_prod_tracker_task_from_name(task_name)


class AnimCleanTaskStatusChoice(SmksTaskStatusChoice):

    def prod_tracker_task_dict(self):

        task_name = self.root().project().admin.production_tracker.anim_clean_task_name.get()
        return self.get_prod_tracker_task_from_name(task_name)


class BaseAnimTask(ShotProductTask):
    TYPENAME = 'Animation'
    ICON = 'anim'

    @classmethod
    def enabled_casting_actor_types(cls):
        return [MayaGPUActor, SceneDescriptionActor, MayaAnimActor, MayaAssemblyActor, MayaLayoutActor]

    def get_environment_namespace(self):
        return "Anim"

    def available_work_types(self):
        return [MayaAnimWork]

    def get_default_work_type(self, for_basename=''):
        return MayaAnimWork

    def available_product_types(self):
        return [MayaAnimBaked, MayaBlastProduct, MayaSceneDescription, AttributesJsonProduct]

    def get_default_product_type(self):
        return MayaAnimBaked

    def allow_bab(self):
        return True


class AnimTask(BaseAnimTask):
    TYPENAME = 'Animation'

    blocking = indexed_relation(flow.Param("", AnimBlockingTaskStatusChoice), 1).ui(hidden=True)
    spline = indexed_relation(flow.Param("", AnimSplineTaskStatusChoice), 1).ui(hidden=True)
    polish = indexed_relation(flow.Param("", AnimPolishTaskStatusChoice), 1).ui(hidden=True)
    clean = indexed_relation(flow.Param("", AnimCleanTaskStatusChoice), 1).ui(hidden=True)
    status = flow.Param("").ui(hidden=True)

    with flow.group("Export Stuff"):
        export_anim_data = flow.Child(ExportAnimData)
        muster_bake_anim_data = flow.Child(AnimBakeMusterGroup)
        actors_anim_to_bake = flow.Child(BakeAssetAnimGroup)
        export_anim_data_jobs = flow.Child(ExportAnimDataJobs)

    def __init__(self, parent, name):
        super(AnimTask, self).__init__(parent, name)
        for status_param in (self.blocking, self.spline, self.polish):
            if isinstance(status_param, SmksTaskStatusChoice):
                if status_param.is_task_connected():
                    status_param.set_task_status_from_prod_tracker()

        anim_baked = self.products.get_product_of_type(MayaAnimBaked, strict=True)
        if anim_baked:
            self.products.remove(anim_baked.name())

        # remove AnimProduct connections since it's the PreBake which generate it
        anim_product = self.get_product_of_type(MayaAnimProduct, strict=True)
        if anim_product:
            anim_product.main_source.set(None)

    def available_product_types(self):
        return [MayaAnimProduct, MayaActorAnimBaked, MayaActorLayoutBaked,
                MayaBlastProduct, AnimaBlastProduct, MayaSceneDescription,
                ActorsAttributesJsonProduct, CameraDistanceJsonProduct, ForAfterEffectsProduct]

    def get_default_product_type(self):
        return MayaAnimProduct

    def default_images_product(self):
        product = self.get_product_of_type(MayaBlastProduct, strict=True)
        if product:
            read_path = product.get_direct_read_path()
            if not read_path or not os.listdir(read_path):
                return self.get_product_of_type(MayaBlastProduct)
            return product
        return super(AnimTask, self).default_images_product()

    def ensure_camera_product(self, product):
        from .camera import CameraTask, MayaAnimCamWork

        camera_task = self.get_shot().get_task_of_type(CameraTask, create=True)
        file_name = "%s-CameraAnim" % self._shot.name()
        cam_work = [work for work in camera_task.works.mapped_items() if work.basename.get().startswith(file_name)]
        if not cam_work:
            cam_work = camera_task.add_work_file(file_name, MayaAnimCamWork)
        else:
            cam_work = cam_work[0]

        anim_input = camera_task.inputs.add_input_from_product(product)
        if cam_work.main_source.get() != anim_input:
            cam_work.main_source.set(anim_input)
            cam_work.initialize(force=True, do_publish=True, do_validate=True, is_anim=True).wait()

    def on_validate(self, product):
        """
        Process run when task is validate
        :param  product: object on which you process validation (work or product)
        """
        from smks_studio.flow.burrow.project.shot.lighting import ConfoAnimTask, LightingTask
        from smks_studio.flow.burrow.project.shot.fx import FXTask
        from smks_studio.flow.burrow.project.shot.shot_task import BABGroup
        from smks_studio.flow.burrow.project.shot.anim.anim_export import ForAfterEffectsProduct
        if isinstance(product, BABGroup):
            return

        super(AnimTask, self).on_validate(product)

        if isinstance(product, MayaAnimWork):
            # MayaPreBakeProduct create both anim product and pre bake
            # TODO: Make a clean Job to generate these two product
            print("CREATE MAYA ANIM PRODUCT + PRE BAKE")
            self.ensure_product_from_work(product, MayaPreBakeProduct)
            self.ensure_camera_product(product)

            self.send_product_to_task(product, task_types=(LightingTask, FXTask))
        self.touch()

    def send_product_to_task(self, product, task_types=None):
        for task_type in task_types:
            task = self.get_shot().get_task_of_type(task_type, create=True, strict=True)
            task.inputs.update_from_casting()

            # add as inputs
            input = task.inputs.add_input_from_product(product)

            # write inputs attribute from product
            if isinstance(product, MayaActorAnimBaked):
                input.namespace.set(product.namespace.get())
            elif isinstance(product, MayaActorLayoutBaked):
                input.namespace.set(product.assets_linked.get())


