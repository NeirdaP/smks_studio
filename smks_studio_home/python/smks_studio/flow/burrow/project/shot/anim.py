# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import re
import logging

from kabaret import flow
from smks_kabaret.flow import SmksAction, SmksObject
from smks_kabaret.values.choices import SmksMultiChoice
from smks_studio.flow.muster import submit as muster_submit

from smks_studio.flow.common.action.maya_client_actions import (
    MayaContext, ShowPlayBlastManager, CreateAdditionalBksnClientAction
)

# smks_studio.flow.organ imports
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, SingleRunningJobs, RunJobAction
from smks_studio.flow.burrow.products.maya import MayaProduct, local_to_server_refpath
from smks_studio.flow.burrow.products.maya.blast import MayaBlastProduct
from smks_studio.flow.burrow.products.maya.baked import MayaActorLayoutBaked, MayaActorAnimBaked, MayaAnimBaked, CameraBaked
from smks_studio.flow.burrow.products.maya.attributes_json import AttributesJsonProduct, ActorsAttributesJsonProduct, \
    CameraAttributesJsonProduct, CameraDistanceJsonProduct
from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription

from .shot_task import ShotProductTask
from ..asset.actors import SceneDescriptionActor, MayaAnimActor, MayaAssemblyActor, MayaGPUActor, MayaLayoutActor
from ...work_files.maya import MayaWork

from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import controller
from smks_studio.utils.flow_utils import OnValidateOptions, ActionMirror

from ..casting.asset_actor_input import AssetActorInput
from .anim_ingest import AnimaBlastProduct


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
        if button is self.CANCEL:
            return
        self._task.inputs.update_from_casting()
        self._work.update(only_missing=self.only_missing.get(), apply_set_dress=self.apply_set_dress.get())


class UpdateCamerasAction(flow.Action):

    ICON = 'camera'

    _work = flow.Parent(2)

    CANCEL, OK = 'Cancel', 'Update'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return
        from smks_studio.flow.common.jobs.worker.worker import FakeWorker
        from smks_studio.flow.burrow.work_files.maya import FakeMayaWorker

        worker = FakeMayaWorker()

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

    _shot = flow.Parent(6)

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


class ShowMayaEditShotAction(SmksAction):
    ICON = 'edit_shot'

    _work = flow.Parent(2)

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.gui.edit_shot_gui import create_panel
        editor = create_panel(self._work)
        editor.show()


class ShowKabaretEditShotAction(SmksAction):

    ICON = 'edit_shot'

    _task = flow.Parent()

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.gui.edit_shot_gui import create_panel
        editor = create_panel(self._task)
        editor.show()


class ImportPrevizAction(SmksAction):

    _asset = flow.Parent(6)
    _work = flow.Parent(2)

    def run(self, button):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import bake
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from . import UbiPrevizAlembicIngest, UbiPrevizMayaBaked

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


class BaseMayaContextTools(MayaContext):
    ICON = 'maya_tools'

    create_additional_bksn = flow.Child(CreateAdditionalBksnClientAction)
    playblast_manager = flow.Child(ShowAnimPlayBlastManager).ui(label='PlayBlast Manager')
    update_inputs = flow.Child(UpdateInputsAction)
    synchro_casting = flow.Child(SynchronizeCasting)
    actors_manager = flow.Child(ShowActorsManager)
    update_cameras = flow.Child(UpdateCamerasAction)
    update_sounds = flow.Child(UpdateSoundsAction)
    fix_refs_path = flow.Child(FixRefPathsAction)
    import_board = flow.Child(ImportStoryboardAction)
    edit_shot = flow.Child(ShowMayaEditShotAction)
    import_previz = flow.Child(ImportPrevizAction)


class MayaAnimWork(MayaWork):

    _shot = flow.Parent(4)
    _maya_context = flow.Child(BaseMayaContextTools)

    def build(self, job, worker):
        self._task.inputs.update_from_casting()
        super(MayaAnimWork, self).build(job, worker)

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

    def sd_id_matching(self, for_asset_parent=None):
        return self._shot.sd_id_matching(for_asset_parent)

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

        if not is_update and self._shot.shot.get():
            return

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
            super(MayaAnimWork, self)._ingest_input(worker, main_source_path, input, is_update)

    def get_shot_cameras(self):
        pass

    def load_shot_sounds(self, shot=None, sequence_in=0):
        from smks_studio.utils.file import make_smart_path
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        if not shot:
            self._shot.load_shot_sounds_in_maya()
        else:
            shot_in = sequence_in + shot.montage.first.get()
            sounds_list = shot.get_all_sounds()
            for sound in sounds_list:
                try:
                    sound = sound.replace('\\', '/')
                    sound_name = sound.split('/')[-1].split('.wav')[0]
                    maya_utils.add_sound(make_smart_path(sound), sound_name, shot_in)
                except:
                    continue

    def load_shot_camera(self, shot, sequence_in, camera_parent, messager):
        import time
        from smks_studio.utils.file import make_smart_path
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from maya import cmds

        messager("Load Camera of Shot %s" % shot.name())

        shot_in = sequence_in + shot.montage.first.get()
        shot_out = sequence_in + shot.montage.last.get()

        shot_camera_task = shot.get_task_of_type(CameraTask, create=True)
        camera_product = None

        for out in shot_camera_task.outputs.mapped_items():
            input_path = out.get_direct_read_path()
            if not input_path.endswith('.ma'):
                continue
            camera_product = out

        if not camera_product:
            camera_product = shot_camera_task.reset_camera(create=True, wait=True)

        i = 0
        camera_path = ''
        while i < 5 and not camera_path:  # tweak because camera path is not yet ready
            camera_path = camera_product.get_direct_read_path()
            i += 1
            time.sleep(0.2)
        messager("Camera path: %s" % camera_path)

        path_done = []
        # IMPORT SHOT FOR SHOT IN SEQUENCE
        if camera_path not in path_done:
            camera_path = camera_path.replace('\\', '/')
            path_done.append(camera_path)

        # CLEAN IMPORTED CAMS:
        if cmds.listRelatives('ASSETS|CM', children=True):
            if not cmds.ls('TRASH_CAMS'):
                maya_utils.make_transforms('TRASH|TRASH_CAMS')

            for asset in cmds.listRelatives('ASSETS|CM', children=True):
                name = asset.split(':')[0]
                try:
                    new_asset = cmds.rename(asset, name)
                    cmds.parent(new_asset, 'TRASH_CAMS')
                except:
                    print('{0} is a ref, do not delete'.format(asset))

        ns = 'CM_{0}'.format(shot.name())
        cmds.namespace(set=':')

        camera_node_list = None

        camera_smart_path = make_smart_path(camera_path)
        if cmds.namespace(exists=ns):
            asset_list = [asset for asset in cmds.namespaceInfo(listNamespace=True)]
            cmds.namespace(set=ns)

            for asset in asset_list:
                if cmds.referenceQuery(asset, isNodeReferenced=True):
                    messager('EXISTS AND IS REFERENCED : {0}'.format(ns))
                    camera_node_list = maya_utils.reload_reference(camera_smart_path, namespace=ns, messager=messager)
                else:
                    messager('EXISTS BUT NOT REFERENCED : {0}'.format(ns))
                    cmds.namespace(set=':')
                    camera_node_list = maya_utils.add_reference(
                        camera_smart_path, namespace=ns, parent=camera_parent, messager=messager)
        else:
            messager('The Camera %s is not in the scene' % ns)
            camera_node_list = maya_utils.add_reference(
                camera_smart_path, namespace=ns, parent=camera_parent, messager=messager)

        self.file.dependencies.list.add_item_from(camera_smart_path, camera_product.file)

        alembic_node_list = cmds.ls(camera_node_list, type='AlembicNode')

        for alembic_node in alembic_node_list:
            offset_value = cmds.getAttr('{0}.offset'.format(alembic_node))
            camera_offset = offset_value + shot.montage.first.get()
            cmds.setAttr('{0}.offset'.format(alembic_node), camera_offset)

        if cmds.objExists('TRASH_CAMS'):
            old_cams = cmds.listRelatives('TRASH_CAMS', children=True, fullPath=True) or []
            new_cams = cmds.listRelatives('CM', children=True, fullPath=True) or []

            def get_nodes_list(cams):
                node_list = {}
                for cam in cams:
                    node_list[cam] = {}
                    for node in cmds.listRelatives(cam, allDescendents=True, fullPath=True):
                        shortnode = node.split(cam)[-1]
                        shortnode = re.sub('\|\w*:', '|', shortnode)  # Remove namespaces from longpath
                        node_list[cam][shortnode] = node
                return node_list

            old_cams_nodes = get_nodes_list(old_cams)
            new_cams_nodes = get_nodes_list(new_cams)

            for old in old_cams:
                try:
                    namespace = cmds.getAttr(old + '.oldnamespace')
                    new = [i for i in new_cams if namespace + ':' in i][0]
                    for shortnode in old_cams_nodes[old]:
                        try:
                            if cmds.ls(old_cams_nodes[old][shortnode], type='transform'):
                                maya_utils.copy_attrs(old_cams_nodes[old][shortnode], new_cams_nodes[new][shortnode])
                            maya_utils.copy_paste_animation(old_cams_nodes[old][shortnode], new_cams_nodes[new][shortnode])
                        except KeyError:
                            pass  # The node exists in the old rig, but not in the new one
                except IndexError:
                    print("Couldn't find a new camera for camera:", old)

        camera_node_list = cmds.ls(camera_node_list, type='camera')
        for cam_node in camera_node_list:
            try:
                maya_utils.organize_sequencer(cam_node, shot_in, shot_out)
            except:
                continue

    def post_configure_scene(self, worker, is_update):
        from smks_studio.utils.file import make_smart_path
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from maya import cmds

        messager = worker.message

        first, last = self._shot.montage.get_scene_range()

        maya_utils.set_range(first, last, messager)

        if self._shot.shot.get():  # If Anim Shot
            self.load_shot_sounds()

        ##  Layout init
        if not is_update:
            maya_utils.clean_sequencer()
            maya_utils.clear_sound_files()

            camera_parent = cmds.ls("ASSETS|CM") or maya_utils.make_transforms("ASSETS|CM")
            if isinstance(camera_parent, list):
                camera_parent = camera_parent[0]
            if self._shot.shot.get():  # Anim
                shot_list = [self._shot]
            else:  # Layout
                shot_list = self._shot.get_sequence_shots()
            sequence_in = first

            ns_set = set()

            for ns in cmds.namespaceInfo(listOnlyNamespaces=True, absoluteName=True):
                if ns.startswith(':CM_Act'):
                    ns_set.add(ns)

            topass = {}
            parents = cmds.listRelatives('ASSETS|CM', children=True, fullPath=True)
            for ns in ns_set:
                try:
                    nodes = cmds.namespaceInfo(ns, listNamespace=True, dagPath=True, recurse=True)
                    parent = [i for i in nodes if i in parents]
                    if parent and not cmds.referenceQuery(parent[0], isNodeReferenced=True):
                        cmds.addAttr(parent[0], longName='oldnamespace', dataType='string')
                        cmds.setAttr(parent[0] + '.oldnamespace', ns[1:], type='string')
                        cmds.namespace(removeNamespace=ns, mergeNamespaceWithRoot=True)
                    elif parent and cmds.referenceQuery(parent[0], isNodeReferenced=True):
                        topass[ns.replace(':CM_', '')] = ns  # If it is a reference, pass it
                except Exception as e:
                    print(str(e))

                    # check if camera reference exists
                    try:
                        camera_path = cmds.referenceQuery(ns+'RN', filename=True)
                    except RuntimeError:
                        pass
                    else:
                        if camera_path:
                            topass[ns.replace(':CM_', '')] = ns

            for shot in shot_list:
                if '_Sh' not in shot.name():
                    continue
                self.load_shot_sounds(shot, sequence_in)
                if shot.name() in topass:
                    print('PASS REFCAMERA ALREADY EXISTS:', shot.name())

                    camera_product = shot.get_camera_product()
                    if camera_product:
                        maya_utils.ensure_reference(make_smart_path(camera_product.get_direct_read_path()),
                                                    topass[shot.name()])

                    shot_in = sequence_in + shot.montage.first.get()
                    shot_out = sequence_in + shot.montage.last.get()
                    nodes = cmds.namespaceInfo(topass[shot.name()], listNamespace=True, dagPath=True, recurse=True)
                    cameras = cmds.ls(nodes, type='camera')
                    for cam in cameras:
                        try:
                            maya_utils.organize_sequencer(cam, shot_in, shot_out)
                        except:
                            pass
                    continue
                else:
                    self.load_shot_camera(shot, sequence_in, camera_parent, worker.message)

        for shot in cmds.sequenceManager(listShots=True) or []:
            cmds.shot(shot, edit=True, lock=True)

        extra_folders = [{'EXTRA': ['INFO_LAYOUT', 'PIP', 'ANIMATIC']}, 'TRASH']
        for folder in extra_folders:
            if isinstance(folder, dict):
                for key in folder:
                    for item in folder[key]:
                        if is_update and cmds.ls(item):
                            continue
                        maya_utils.make_transforms('|'.join((key, item)))

            else:
                if is_update and cmds.ls(folder):
                    continue
                maya_utils.make_transforms(folder)

    def update_is_available(self):
        return True


class UbiCamWork(MayaAnimWork):

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput

        if isinstance(input, AssetActorInput):
            return
        elif isinstance(input, ProductRefInput):
            return

        input_path = input.get_direct_read_path()

        ext = os.path.splitext(input_path)[1]
        if ext in ('.mb', '.ma') and input_path != main_source_path:
            try:
                maya_utils.import_file(input_path, preserve_references=False, messager=worker.message)
            except Exception as e:
                worker.message(str(e))

    def post_configure_scene(self, worker, is_update):
        from smks_studio.utils.file import make_smart_path

        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        import maya.cmds as cmds
        for input in self._task.inputs.mapped_items():
            input_path = input.get_direct_read_path()

            ext = os.path.splitext(input_path)[1]
            if ext == ".abc":
                alembic_name = make_smart_path(os.path.basename(input_path))
                worker.message("Get Alembic %s" % alembic_name)
                for node in cmds.ls(type="AlembicNode"):
                    path = cmds.getAttr("%s.abc_File" % node)
                    worker.message(path)
                    if os.path.basename(path) == alembic_name:
                        worker.message("Replace path %s to %s" % (path, input_path))
                        cmds.setAttr("%s.abc_File" % node, make_smart_path(input_path), type="string")
        maya_utils.reap_references()

        cam_list = cmds.ls(type='camera')
        for cam in cam_list:
            if 'CM_Main' not in cam:
                continue

            # near / far clip x10
            for attr in ['nearClipPlane', 'farClipPlane']:
                # query connections
                connections = cmds.listConnections('{0}.{1}'.format(cam, attr))
                if connections:
                    for c in connections:
                        attr_list = cmds.listAttr(c)
                        for at in attr_list:
                            if at != 'outCamera':
                                continue
                            for i in range(len(cmds.listConnections('{0}.{1}'.format(c, at)))):
                                try:
                                    '{0}.outCamera[{1}]'.format(c, i)
                                    cmds.disconnectAttr('{0}.outCamera[{1}]'.format(c, i), '{0}.{1}'.format(cam, attr))
                                except:
                                    continue

                try:
                    cmds.setAttr('{0}.{1}'.format(cam, attr), lock=False)
                    value = cmds.getAttr('{0}.{1}'.format(cam, attr))
                    value = value * 10
                    cmds.setAttr('{0}.{1}'.format(cam, attr), value)
                    # cmds.setAttr('{0}.{1}'.format(cam, attr), lock=True)
                except RuntimeError:
                    continue

            # change aperture
            aperture_value = 1.78
            try:
                cmds.setAttr('{0}.horizontalFilmAperture'.format(cam),
                         (cmds.getAttr('{0}.verticalFilmAperture'.format(cam)) * aperture_value))
            except RuntimeError:
                continue

            # get cam transform
            cam = cmds.listRelatives(cam, parent=True)[0]

            # force scale to 1
            for attr in ['scaleX', 'scaleY', 'scaleZ']:
                cmds.setAttr('{0}.{1}'.format(cam, attr), 1)

            # lock transforms
            maya_utils.lock_selected_asset_transforms(cam)

            # remove namespace
            cmds.rename(cam, ':{0}'.format(cam.split(':')[-1]))


class ExportAnimData(SmksAction):
    _task = flow.Parent(1)
    _shot = flow.Parent(3)
    send_alembic_exports_to_muster = flow.Param(True).ui(editor="bool")

    def __init__(self, parent, name):
        super(ExportAnimData, self).__init__(parent, name)
        self.process = None

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if self.process and self.process.is_alive():
            self.set_warning_message("Cannot run a job when another is running")
            return [self.CANCEL]
        else:
            self._task.muster_bake_anim_data.submit
            return [self.CANCEL, self.OK]

    def run(self, button):
        if button is not self.CANCEL:
            import threading
            self.process = threading.Thread(target=self.thread_process)
            self.process.start()

    def generate_camera_alembic(self, product):
        camera_task = self._task.get_shot().get_task_of_type(CameraTask)
        file_name = "%s-CameraAnim" % self._shot.name()
        cam_work = [work for work in camera_task.works.mapped_items() if work.basename.get().startswith(file_name)]
        if not cam_work:
            cam_work = camera_task.add_work_file(file_name, MayaAnimCamWork)
        else:
            cam_work = cam_work[0]

        anim_input = camera_task.inputs.add_input_from_product(product)
        cam_work.main_source.set(anim_input)
        cam_work.initialize(do_publish=True, do_validate=True, is_anim=True).wait()

    def generate_actor_anim_baked(self):
        if self.send_alembic_exports_to_muster.get():
            self._task.muster_bake_anim_data.submit.process(self.OK)
        else:
            job = self._task.actors_anim_to_bake.jobs.create_job()
            self._task.actors_anim_to_bake.submit._configure_job(job, SubmitAssetAnimBaked.OK_ALL)
            job.submit()
            job.wait()

    def create_confo_anim(self):
        from smks_studio.flow.burrow.project.shot.lighting import ConfoAnimTask, LightingTask
        from smks_studio.flow.burrow.project.shot.fx import FXTask

        for product in self._task.products.mapped_items():
            if isinstance(product, MayaBlastProduct) or isinstance(product, MayaAnimProduct) \
                    or type(product) not in self._task.available_product_types():
                continue

            self._task.send_product_to_task(product, task_types=(ConfoAnimTask, LightingTask, FXTask))

        confo_task = self._task.get_shot().get_task_of_type(ConfoAnimTask, create=True, strict=True)
        work = confo_task.get_default_work(create=True)
        if not os.path.isfile(work.file_path()) or confo_task.status.get() in ("TODO", "WTS"):
            work.initialize(do_publish=True, do_validate=False)

    def thread_process(self):
        anim_product_type = self._task.get_default_product_type()
        anim_product = self._task.get_product_of_type(anim_product_type)

        self.generate_camera_alembic(anim_product)

        # Generate scene description and layout abc
        for product_type in (MayaSceneDescription, MayaActorLayoutBaked, ActorsAttributesJsonProduct,
                             CameraDistanceJsonProduct):
            product_json = self._task.get_product_of_type(product_type, create=True)
            product_json.main_source.set(anim_product)
            job = product_json.generate(force=True, do_publish=True, do_validate=True)

            if isinstance(product_type, ActorsAttributesJsonProduct):
                job.wait()

        self.generate_actor_anim_baked()

        self.create_confo_anim()


class AssetAnimBakedJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return AssetAnimBakedJob


class AssetAnimBakedJob(MayaLocalJob):

    _task = flow.Parent(3)
    anim_actor = flow.Param([])
    rescale = flow.BoolParam()

    def run_job(self, worker):
        from maya import cmds
        from smks_studio.utils.file import make_smart_path
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic as abc

        scale = 0.1
        if not self.rescale.get():
            scale = 1

        worker.set_log_filename(self.get_log_filename())

        source = self._task.get_product_of_type(MayaAnimProduct)

        max = 1 + len(self.anim_actor.get())

        worker.set_progress(0, max, 'Opening Scene')
        maya_utils.open_scene(source.get_direct_read_path(), maya_settings=None, messager=worker.message)
        range = self._task._shot.get_range_with_preroll()

        worker.set_progress(0.5, max, 'Baking Constraints')
        maya_utils.bake_constrained_ctrls()


        worker.set_progress(1, max, 'Unloading References')
        for ref in cmds.ls(rf=True):
            maya_utils.unload_reference(ref)

        for n, namespace in enumerate(self.anim_actor.get()):

            # INITIALIAZE PRODUCT
            product_name = "%s_%s" % (self._task._shot.name(), namespace)

            if product_name in [opt.name() for opt in self._task.outputs.mapped_items()]:
                product = self._task.outputs.get_mapped("%s-%s" % (product_name, MayaActorAnimBaked.FAMILY))
            else:
                product = self._task.outputs.add(product_name, object_type=MayaActorAnimBaked)
            product.main_source.set(source)
            product.namespace.set(namespace)
            product.file.add_to_versioning()

            if not product.link_to_asset():
                worker.warning("%s : cannot find asset from" % namespace)
                continue

            # LOAD REFERENCE
            ref_path = make_smart_path(self._task.inputs.get_mapped(namespace).get_direct_read_path())
            maya_utils.reload_reference(ref_path, namespace)

            asset_name = product.asset_from.get().name()
            maya_name = "%s:%s" % (namespace, asset_name)
            filepath = product.file.path().replace("\\", "/")

            # EXPORT ABC
            worker.set_progress(1+n, max, 'exporting alembic %s.' % namespace)
            try:
                abc.double_alembic_export(maya_name, filepath, start=range[0], end=range[1], scale=scale)
            except Exception as error:
                worker.message("%s : cannot export normal abc because %s" % (namespace, error))
                try:
                    abc.double_alembic_export_by_geocache(maya_name, filepath, start=range[0], end=range[1], scale=scale)
                except Exception as error:
                    worker.warning("%s : cannot export geocache because %s" % (namespace, error))

            maya_utils.unload_reference(namespace)

            product.file.do_publish("Product Generation", True)


class ActorAnimChoices(SmksMultiChoice):

    _anim = flow.Parent(3)

    def unfiltered_choices(self):
        return [ipt.namespace.get() for ipt in self._anim.inputs.mapped_items() if isinstance(ipt, AssetActorInput) and
                ipt.actor.get() == MayaAnimActor.type_name()]


class SubmitAssetAnimBaked(RunJobAction):

    _anim = flow.Parent(3)
    anim_actor = flow.Param([], ActorAnimChoices)
    rescale = flow.BoolParam(True)

    CANCEL, OK, OK_ALL = 'Cancel', 'Run', 'All'

    def __init__(self, parent, name):
        super(SubmitAssetAnimBaked, self).__init__(parent, name)
        self.anim_actor.set(self.anim_actor.unfiltered_choices())

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def _configure_job(self, job, button):

        job.rescale.set(self.rescale.get())

        if button == self.OK:
            job.anim_actor.set(self.anim_actor.get())
        if button == self.OK_ALL:
            job.anim_actor.set(self.anim_actor.unfiltered_choices())


class AssetAnimBakedGroup(SmksObject):
    ICON = 'job'

    submit = flow.Child(SubmitAssetAnimBaked)
    jobs = flow.Child(AssetAnimBakedJobs).ui(sort_by="Date", sort_order="desc", expanded=True)


class AnimBakeSubmitAction(muster_submit.SubmitAction):

    anim_actor = flow.Param([], ActorAnimChoices)
    rescale = flow.BoolParam(True)
    job_settings = flow.Child(muster_submit.JobSettingsGroup)

    def get_shot(self):
        return self._muster_group.render.shot

    def get_montage(self):
        return self.get_shot().montage

    def reset(self):
        self.job_settings.reset()

    def as_dict(self):
        settings = self.job_settings.as_dict('job')
        settings['anim_actor'] = self.anim_actor.get()
        settings['rescale'] = self.rescale.get()
        return settings


class AnimBakeMusterGroup(muster_submit.MusterSubmitGroup):

    _shot = flow.Parent(2)
    _task = flow.Parent()
    submit = flow.Child(AnimBakeSubmitAction)

    def get_dept(self):
        return 'Anim'

    def get_settings(self):
        return self.submit

    def get_shot(self):
        return self._shot

    def get_render_file_object(self):
        return self._task.actors_anim_to_bake

    def get_render_folders(self):
        return self._task

    def get_environment(self, scene_object):
        return None

    def get_project_path(self):
        return ''

    def _submit_job(
            self, muster, project_name, project_tools_path, dept,
            anim_task, vrak_object, render_folders, project_path,
            settings_dict, environment, muster_template_params
    ):
        from smks_studio.flow.muster import Muster
        job = self._task.actors_anim_to_bake.jobs.create_job()
        job.anim_actor.set(settings_dict['anim_actor'])
        job.rescale.set(settings_dict['rescale'])
        pools = settings_dict['job.pool']
        priority = settings_dict['job.priority']
        packet_size = settings_dict['job.packet_size']
        paused = settings_dict['job.paused']
        worker_module_name = "smks_studio.flow.common.jobs.run_job"
        flags = '-m {} {}'.format(worker_module_name, job.oid())
        job_ids = muster.submit_script_job(anim_task, "I:/bin/Python3KBR/python.exe", flags, dept, anim_task, env={}, pools='MID', priority=priority, packet_size=packet_size, paused=paused, job_path_method=Muster.JOB_PATH_METHOD.TASK_BY_DEPARTMENT)
        return job_ids


class MayaLayoutProduct(MayaProduct):
    FAMILY = "LayoutProduct"

    def _process_scene(self, job, worker):
        super(MayaLayoutProduct, self)._process_scene(job, worker)
        self.fix_actors_paths(job, worker)


class MayaAnimProduct(MayaProduct):
    FAMILY = "AnimProduct"
    _anim = flow.Parent(2)

    def _process_scene(self, job, worker):
        from maya import cmds
        from smks_studio.flow.common.dcc_scripts.maya.utils import set_range
        logger = logging.getLogger("kabaret.smks_studio.maya")

        # set timeline
        first, last = self._task._shot.montage.get_scene_range()
        set_range(first, last, messager=worker.message)

        # Update casting from duplicated assets
        casting = self._anim.get_casting()
        refs = {}
        if cmds.ls('duplicate_asset', type='objectSet'):
            nodes = cmds.sets('duplicate_asset', query=True) or []
            for n in nodes:
                namespace = cmds.referenceQuery(n, namespace=True).replace(':', '')
                refs[namespace] = cmds.referenceQuery(n, filename=True, withoutCopyNumber=True)
        for namespace in refs:
            asset, id = namespace.rsplit('_id', 1)
            casted = casting.find(asset, id)
            if not casted:
                asset = self.root().project().assets.get_mapped(asset)
                logger.info('Add duplicated reference {} to casting'.format(namespace))
                casted = casting.add(asset, id, origin="Duplicated asset in Animation")
                self._task.inputs.add_input_from_asset(asset, id)

        # Clean Maya Actors
        self.fix_actors_paths(job, worker)


class BaseAnimTask(ShotProductTask):
    TYPENAME = 'Animation'
    ICON = 'anim'

    @classmethod
    def enabled_casting_actor_types(cls):
        return [MayaGPUActor, SceneDescriptionActor, MayaAnimActor, MayaAssemblyActor, MayaLayoutActor]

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

    with flow.group("Export Stuff"):
        export_anim_data = flow.Child(ExportAnimData)
        muster_bake_anim_data = flow.Child(AnimBakeMusterGroup)
        actors_anim_to_bake = flow.Child(AssetAnimBakedGroup)

    def __init__(self, parent, name):
        super(AnimTask, self).__init__(parent, name)

        anim_baked = self.products.get_product_of_type(MayaAnimBaked, strict=True)
        if anim_baked:
            self.products.remove(anim_baked.name())

    def available_product_types(self):
        return [MayaAnimProduct, MayaActorAnimBaked, MayaActorLayoutBaked,
                MayaBlastProduct, AnimaBlastProduct, MayaSceneDescription,
                ActorsAttributesJsonProduct, CameraDistanceJsonProduct]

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

    def on_validate(self, product):
        """
        Process run when task is validate
        :param  product: object on which you process validation (work or product)
        """

        from smks_studio.flow.burrow.project.shot.lighting import ConfoAnimTask, LightingTask
        from smks_studio.flow.burrow.project.shot.fx import FXTask
        from .shot_task import BABGroup

        if isinstance(product, BABGroup):
            return

        super(AnimTask, self).on_validate(product)

        if isinstance(product, MayaAnimWork):
            new_product = self.get_product_of_type(MayaAnimProduct, create=True)
            new_product.main_source.set(product)
            new_product.generate(force=True, do_publish=True, do_validate=True)

        elif not isinstance(product, MayaBlastProduct) or not isinstance(product, MayaAnimProduct) \
                or not type(product) not in self.available_product_types():
            self.send_product_to_task(product, task_types=(ConfoAnimTask, LightingTask, FXTask))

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


class CameraMayaProduct(MayaProduct):

    def _process_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.reap_references(worker.message)
        utils.save_scene(self.file.path())


class CameraAnimMayaProduct(CameraMayaProduct):

    FAMILY = "CameraAnim"


class ResetCamAction(SmksAction):

    _cam = flow.Parent()

    def run(self, button):
        self._cam.reset_camera(create=True)


class MayaCamWork(MayaAnimWork):

    def pre_build_work(self):
        pass

    def configure_scene(self, worker, source_path, work_file):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_utils.open_new_scene(work_file, self.get_maya_settings(), worker.message)

        camera_parent = maya_utils.make_transforms("CM_Main")
        if source_path and os.path.isfile(source_path):
            maya_utils.add_reference(source_path, namespace='CM_%s' % self._shot.name(), parent=camera_parent)
        maya_utils.save_scene(work_file, worker.message)

    def build(self, job, worker):

        is_update = job.update.get()
        source = self.main_source.get()
        source_path = ''

        if source:
            source_path = source.get_direct_read_path()
        work_file = self.file.working_path()

        max = 2 + len(self._task.inputs.mapped_names())

        worker.set_progress(0, max, 'Initializing Scene.')
        self.configure_scene(worker, source_path, work_file)

        if job.do_publish.get():
            worker.set_progress(2, 2, 'Publishing Scene.')
            message = job.publish_message.get() or ("Update Work" if is_update else "Build Work")
            self.file.do_publish(message, job.do_validate.get())


class MayaAnimCamWork(MayaCamWork):

    def configure_scene(self, worker, source_path, work_file):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        maya_utils.open_scene(source_path, self.get_maya_settings(), worker.message)

        range = self._shot.get_scene_range()
        camera = maya_utils.get_camera(self._shot.get_cameras())
        maya_utils.export_scene(work_file, objects=[camera], messager=worker.message)

        maya_utils.open_scene(work_file, self.get_maya_settings(), worker.message)
        maya_utils.set_range(range[0]-1, range[1]+1, worker.message)
        maya_utils.save_scene(work_file)


class CameraTask(BaseAnimTask):
    TYPENAME = 'Camera'

    reset_camera_action = flow.Child(ResetCamAction).ui(label="Reset Camera")

    def __init__(self, parent, name):
        super(CameraTask, self).__init__(parent, name)
        # if not len(self.inputs):
        #     self.reset_camera()

    def reset_camera(self, create=False, wait=False):
        import time
        from smks_studio.flow.burrow.project.asset.actors import ActorizationTask
        self.inputs.clear()

        cam = self.root().project().assets.get_default_cam()
        cam = cam.get_task_of_type(ActorizationTask)
        if cam:
            input = self.inputs.add_input_from_product(cam.get_product_of_type(MayaAnimActor, create=True))
            self.works.clear()
            self.products.clear()
            work = self.works.add_work_from(input, MayaCamWork)
            output = self.products.add_product_from(work, CameraMayaProduct)
            output.main_source.set(work)

            if create:
                job = work.initialize(force=True, do_publish=True, do_validate=True)
                if wait:
                    job.wait()
                    time.sleep(3.5)
                    output_job = output.make_product_jobs.running_job.get()
                    if output_job:
                        output_job.wait()
                    else:
                        output.generate(force=True, do_publish=True, do_validate=True).wait()
                    time.sleep(3.5)
            return output
        return None

    def available_product_types(self):
        return [CameraMayaProduct, CameraAnimMayaProduct, CameraBaked, CameraAttributesJsonProduct]

    def get_default_product_type(self):
        return CameraMayaProduct

    @classmethod
    def enabled_casting_actor_types(cls):
        return []

    def on_validate(self, product):

        if isinstance(product, MayaCamWork):
            if isinstance(product, MayaAnimCamWork):
                new_product = self.get_product_of_type(CameraAnimMayaProduct, create=True)
            else:
                new_product = self.get_product_of_type(CameraMayaProduct, create=True)
            new_product.main_source.set(product)
            new_product.generate(force=True, do_publish=True, do_validate=True)

        if isinstance(product, CameraAnimMayaProduct):
            from smks_studio.flow.burrow.project.shot.lighting import ConfoAnimTask, LightingTask
            from smks_studio.flow.burrow.project.shot.fx import FXTask

            # generate cameraBaked and Json products
            for product_type in (CameraBaked, CameraAttributesJsonProduct):

                new_product = self.get_product_of_type(product_type, create=True)
                new_product.main_source.set(product)

                for task_type in (ConfoAnimTask, LightingTask, FXTask):
                    task = self.get_shot().get_task_of_type(task_type, create=True, strict=True)
                    if not new_product.name() in task.inputs.mapped_items():
                        task.inputs.add_input_from_product(new_product)

                new_product.generate(force=True, do_publish=True, do_validate=True)


class SplitJob(MayaLocalJob):

    _split_group = flow.Parent(2)
    _layout = flow.Parent(3)
    _sequence = flow.Parent(5)
    split_only_shots = flow.Param(None).ui(editable=False)
    split_only_blasts = flow.BoolParam().ui(editable=False)
    skip_confo_blasts = flow.BoolParam().ui(editable=False)

    def split_blast(self, worker, sequence_blast, shot):
        from smks_studio.flow.common.action.video import ConvertVideo

        shot_layout = None
        for task in shot.tasks.mapped_items():
            if task.name().lower() == "layout":
                shot_layout = task
                break
        if not shot_layout:
            shot_layout = shot.add_task("Layout", LayoutTask)

        shot_blast = shot_layout.get_product_of_type(MayaBlastProduct, create=True)
        worker.message("Split blast to %s" % shot_blast.folder.path())
        original_first, original_last = self._layout.get_shot().montage.get_scene_range()
        first, last = shot.montage.get_range()
        fps = self._sequence.get_settings().image.frame_rate.get()

        if os.path.isfile(sequence_blast.movie.get_direct_read_path()):
            worker.message("Splitting video for %s [%s -> %s]" % (shot_blast.movie.path(), first, last))
            ConvertVideo.convert(sequence_blast.movie.get_direct_read_path(), shot_blast.movie.path(), "mp4",
                                 range=(first, last), frame_rate=fps)

        first, last = first + original_first, last + original_first
        blast_folder = shot_blast.folder

        blast_folder.add_to_versioning()
        blast_version = sequence_blast.folder.get_valid_versions()[0]
        blast_folder.create_new_version(blast_version, False)
        dst = blast_folder.get_version_path(blast_version, in_repo=True)
        worker.message("Send %s to %s" % (sequence_blast.folder.path(), dst))
        sequence_blast.folder.copy_to(dst, first, last)
        blast_folder.do_publish("Split from Layout", also_validate=True)

    def run_job(self, worker):
        import maya.cmds as cmds
        import math
        from smks_studio.utils.file import make_smart_path
        from smks_studio.utils.python import profiling
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim

        # with profiling("MAYA_SPLIT"):
        worker.set_log_filename(self.get_log_filename())
        worker.set_progress(0, 1, 'Split Layout.')

        # INIT
        product = self._layout.default_product()
        layout_scene = product.get_direct_read_path()
        sequence = self._layout.get_shot()
        layout_casting = sequence.casting
        sequence_blast = self._layout.get_product_of_type(MayaBlastProduct)
        blast_jobs = []

        shots = dict((shot.name(), shot) for shot in self._layout.get_sequence_shots())
        shots_names = self.split_only_shots.get()
        if shots_names:
            shots = [shots[name] for name in shots_names]

        # GET SEQ MONTAGE INFO
        nb_steps = len(shots)*2 + 1
        worker.set_progress(1, nb_steps, 'Split Layout.')
        shots_start_frame = self._layout.get_settings().global_settings.shots_start_frame.get()
        original_first, original_last = sequence.montage.get_scene_range()
        sequence_name = sequence.name().lower()

        if not self.split_only_blasts.get():
            utils.open_scene(layout_scene)

            # Get all objects relatives to sequence/shot (e.g. sounds and cameras)
            sequence_elements = []
            for object in cmds.ls(["*", "*::*"]):
                object_l = object.lower()
                if sequence_name in object_l:
                    sequence_elements.append(object)

            # Delete seq manager and Trash objects
            if not cmds.sequenceManager(listShots=True):
                raise ValueError('The Maya Layout Product has not been generated correctly. '
                                 'Check the outputs of the Layout Sequence')
            for shot in cmds.sequenceManager(listShots=True):
                cmds.lockNode(shot, l=False)
                cmds.delete(shot)

            for object in cmds.ls("TRASH"):
                cmds.lockNode(object, l=False)
                cmds.delete(object)

            utils.repath_all_with_smart_paths()

        for i, shot in enumerate(shots):
            confo_task = None
            for task in shot.tasks.mapped_items():
                if task.name().lower() == "confo_layout":
                    confo_task = task
                    break
            if not confo_task:
                confo_task = shot.add_task("Confo_Layout", LayoutTask)

            work = confo_task.default_work()
            confo_task.inputs.add_input_from_product(product)
            first, last = shot.montage.get_range()
            first, last = first + original_first, last + original_first

            layout_casting_namespaces = set()
            for ref in cmds.ls(rf=True):
                try:
                    layout_casting_namespaces.add(cmds.referenceQuery(ref, namespace=True).replace(':', ''))
                except Exception as e:
                    print(e)
            worker.message(' namespaces in layout: %r' % layout_casting_namespaces)
            if not self.split_only_blasts.get():
                shot_name = shot.name().lower()
                anim_casting = dict((item.namespace.get(), item) for item in shot.casting.mapped_items())

                references = dict()
                for namespace in layout_casting_namespaces:
                    references[namespace] = namespace in anim_casting or shot_name in namespace.lower()

                worker.set_progress((i*2) + 1, nb_steps, 'Split to %s' % shot.name())
                work.file.add_to_versioning()

                # Keep only elements of this shot
                to_delete = []
                for object in sequence_elements:
                    object_l = object.lower()
                    if shot_name not in object_l:
                        to_delete.append(object)

                shot.load_shot_sounds_in_maya()
                rigging_anim.split_layout(
                    layout_scene, work.file.path(), shots_start_frame, first, last,
                    references, original_first, original_last, to_delete=to_delete, messager=worker.message
                )
                worker.message("Publish %s" % work.file.path())
                work.file.do_publish('Split %s' % layout_scene, True)
            confo_task.inputs.update_from_casting()

            if sequence_blast and os.path.exists(sequence_blast.get_direct_read_path()):
                worker.set_progress((i * 2) + 1.5, nb_steps, 'Copying Blast')
                self.split_blast(worker, sequence_blast, shot)

            if blast_jobs:
                sleep_time = 5*math.log(last-first)
                worker.message("Waiting for previous blast: %s" % sleep_time)
                blast_jobs[-1].wait(sleep_time)

            if not self.skip_confo_blasts.get():
                shot_blast = confo_task.get_product_of_type(MayaBlastProduct, create=True)
                worker.set_progress((i*2) + 2, nb_steps, 'Blast %s' % shot_blast.folder.path())
                job = shot_blast.generate(force=True, do_publish=True, do_validate=True,
                                    publish_message="Auto Blast from Split")
                blast_jobs.append(job)

        for job in blast_jobs:
            worker.message("Waiting for blast %s" % job.oid())
            job.wait()

        try:
            confo = self._sequence.get_task("Confo_Layout")
        except flow.MappedNameError:
            pass
        else:
            confo.bab.build()
            confo.bab.send_to_prod_tracker(True)


class SplitJobs(SingleRunningJobs):

    ALLOW_MULTIPLE_RUNNING = True

    @classmethod
    def mapped_type(cls):
        return SplitJob


class ShotsChoiceValue(SmksMultiChoice):
    _layout = flow.Parent(3)

    def unfiltered_choices(self):
        return [shot.name() for shot in self._layout.get_sequence_shots()]


class SubmitSplitAction(RunJobAction):
    _layout = flow.Parent(2)

    shots = flow.Param([], ShotsChoiceValue).ui(default_height=200)
    only_blasts = flow.BoolParam()
    skip_confo_blasts = flow.BoolParam()

    CANCEL, OK, SPLIT_ALL = 'Cancel', 'Split Magueule', 'SPLIT ALL'

    def __init__(self, parent, name):
        super(SubmitSplitAction, self).__init__(parent, name)
        if self.shots.get() is None:
            self.shots.set(self.shots.choices())

    def get_buttons(self):
        return [self.CANCEL, self.OK, self.SPLIT_ALL]

    def _configure_job(self, job, button):
        job.split_only_blasts.set(self.only_blasts.get())
        job.skip_confo_blasts.set(self.skip_confo_blasts.get())
        if button == self.OK:
            job.split_only_shots.set(self.shots.get())
        elif button == self.SPLIT_ALL:
            job.split_only_shots.set(self.shots.choices())


class SplitGroup(SmksObject):
    _sequence = flow.Parent()
    ICON = 'job'

    bake_task = flow.Parent()

    submit = flow.Child(SubmitSplitAction)
    jobs = flow.Child(SplitJobs).ui(sort_by="Date", sort_order="desc", expanded=True)


class ShotsChoiceValueMirror(ShotsChoiceValue):
    _layout = flow.Parent(2)


class SplitMirror(ActionMirror):
    ICON = 'sitemap'

    _layout = flow.Parent()
    shots = flow.Param([], ShotsChoiceValueMirror).ui(default_height=200)
    only_blasts = flow.BoolParam()
    skip_confo_blasts = flow.BoolParam()

    def __init__(self, parent, name):
        super(SplitMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._layout.split_group.submit)

    def _fill_ui(self, ui):
        pass

    def run(self, button):
        self._mirrored.shots.set(self.shots.get())
        self._mirrored.only_blasts.set(self.only_blasts.get())
        self._mirrored.skip_confo_blasts.set(self.skip_confo_blasts.get())
        return super(SplitMirror, self).run(button)


class LayoutTask(BaseAnimTask):
    TYPENAME = 'Layout'

    edit_shot = flow.Child(ShowKabaretEditShotAction)
    split = flow.Child(SplitMirror)

    with flow.group("Pipe Stuff"):
        split_group = flow.Child(SplitGroup)

    def available_product_types(self):
        return [MayaLayoutProduct, MayaAnimBaked, MayaBlastProduct,
                MayaSceneDescription, AttributesJsonProduct]

    def get_default_product_type(self):
        return MayaLayoutProduct

    def get_sequence_shots(self, sorted=True):
        return self._shot.get_sequence_shots(sorted)

    def on_validate(self, product):
        super(LayoutTask, self).on_validate(product)
        if isinstance(product, MayaWork):
            new_product = self.get_product_of_type(MayaLayoutProduct, create=True)
            if not new_product.main_source.get() or not os.path.isfile(new_product.file_path()):
                new_product.main_source.set(product)
                new_product.generate(force=True, do_publish=True, do_validate=True)
        if not self._shot.is_sequence() and isinstance(product, MayaLayoutProduct):
            anim_task = self.get_shot().get_task_of_type(AnimTask, create=True)
            input = anim_task.inputs.add_input_from_product(product)
            work = anim_task.get_default_work(create=True)
            work.main_source.set(input)
            if not os.path.isfile(work.file_path())\
                    or anim_task.status.get() in ("TODO", "WTS"):
                work.initialize(force=True, do_publish=True, do_validate=False)
