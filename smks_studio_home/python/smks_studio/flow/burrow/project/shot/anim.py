# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import logging

from kabaret import flow
from smks_kabaret.flow import SmksAction

from smks_studio.flow.common.action.maya_client_actions import (
    MayaContext, ShowPlayBlastManager, CreateAdditionalBksnClientAction
)

from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.maya.blast import MayaBlastProduct
from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
from smks_studio.flow.burrow.products.maya.attributes_json import AttributesJsonProduct
from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription

from .shot_task import ShotProductTask
from ..asset.actors import SceneDescriptionActor, MayaAnimActor, MayaAssemblyActor, MayaGPUActor, MayaLayoutActor
from ...work_files.maya import MayaWork

from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import controller
from ..casting.asset_actor_input import AssetActorInput


class ShowAnimPlayBlastManager(ShowPlayBlastManager):

    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    def get_publish_blast_action(self):
        return self._task.get_product_of_type(MayaBlastProduct, create=True)._publish_blast

    def get_scene(self):
        return self._work.file

    def get_cameras(self):
        return self._asset.get_task_of_type(CameraTask)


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
            change_reference(ref, input.get_direct_read_path())
            self._work.file.notify_dependency(input.get_direct_read_path(), input)


class ShowActorsManager(SmksAction):

    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import launcher
        launcher.run(KabaretAssemblyController(self._task, self._work))


class UpdateInputsAction(flow.Action):

    _work = flow.Parent(2)

    CANCEL, OK = 'Cancel', 'Update'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return
        self._work.update()


class BaseMayaContextTools(MayaContext):
    ICON = 'maya_tools'

    create_additional_bksn = flow.Child(CreateAdditionalBksnClientAction)
    playblast_manager = flow.Child(ShowAnimPlayBlastManager).ui(label='PlayBlast Manager')
    update_inputs = flow.Child(UpdateInputsAction)
    actors_manager = flow.Child(ShowActorsManager)


class MayaAnimWork(MayaWork):

    _shot = flow.Parent(4)
    _maya_context = flow.Child(BaseMayaContextTools)

    def pre_build_work(self):
        pass

    def get_context_node(self):
        return self._maya_context

    def get_montage(self):
        return self._shot.montage

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput, VersionableInput
        from smks_studio.flow.supa_nexus.dpa.file.product import Product
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        import maya.cmds as cmds

        input_path = input.get_direct_read_path()

        ext = os.path.splitext(input_path)[1]
        namespace = input.namespace.get()

        anim_input = input
        if isinstance(input, AssetActorInput):
            anim_input = input.actor.get_actor()
        elif isinstance(input, ProductRefInput):
            anim_input = input.product.get()

        handled = False
        reference = ''

        if isinstance(anim_input, Product) or isinstance(anim_input, VersionableInput):
            if ext in ('.ma', '.mb', '.abc'):
                if os.path.abspath(input_path) != os.path.abspath(main_source_path):
                    parent = maya_utils.make_transforms('|'.join((
                        "ASSETS",
                        anim_input._asset.ASSET_SHORT_TYPE,
                        anim_input._asset.name()
                    )))
                    input_path = input_path.replace('\\', '/')
                    for key, value in os.environ.items():
                        if key.endswith("_PATH") and os.path.isdir(value):
                            input_path = input_path.replace(value.replace('\\', '/')+'/', "$%s/" % key)
                    if is_update and cmds.objExists(namespace+'RN'):
                        maya_utils.change_reference(namespace, input_path, messager=worker.message)
                    else:
                        try:
                            maya_utils.ensure_reference(input_path, parent=parent, namespace=namespace, messager=worker.message)
                        except RuntimeError as e:
                            print(e)
                    reference = input_path
                    handled = True

        if reference:
            try:
                self.file.dependencies.list.add_item_from(input_path, input.file)
            except AttributeError:
                self.file.dependencies.list.add_item_from(input_path, input)

        if not handled:
            super(MayaAnimWork, self)._ingest_input(worker, main_source_path, input, is_update)

    def post_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import rigging_anim
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from maya import cmds

        is_update = job.update.get()

        messager = worker.message

        first, last = self._shot.montage.get_scene_range()
        shots_start_frame = self._shot.get_settings().global_settings.shots_start_frame.get()

        if shots_start_frame:
            duration = last - first
            start_frame_to_keep = int(first - duration)
            end_frame_to_keep = int(last + duration)

            shift = shots_start_frame - first
            if rigging_anim.has_keyframes(start_frame_to_keep, end_frame_to_keep):
                try:
                    rigging_anim.shift_keys(start_frame_to_keep, end_frame_to_keep, shift, messager)
                except RuntimeError as e:
                    messager("ERROR: %r" % e)

        maya_utils.set_range(first, last, messager)

        ##
        if is_update:
            for cam in cmds.ls(cameras=True):
                if cam.endswith('CM_Main'):
                    cmds.delete(cam)

        if self._shot.name().startswith('ACT'):
            shot_list = self._shot.get_sequence_shots()
            shot_in = first
            sequence_in = first

            for shot in shot_list:
                if '_Sh' not in shot.name():
                    continue
                nb_frames = shot.montage.nb_frames.get()
                sequence_out = sequence_in + nb_frames -1
                shot_out = shot_in + nb_frames -1

                shot_camera_task = shot.get_task('Camera')

                # shot_task = shot.get_task('Layout')
                extra_folder = shot.extra_resources.path()
                sounds_list = []
                for root, dirs, files in os.walk(extra_folder):
                    for f in files:
                        if f.endswith('.wav'):
                            sounds_list.append('/'.join([root, f]))

                for out in shot_camera_task.outputs.mapped_items():
                    input_path = out.get_direct_read_path()
                    if not input_path.endswith('.ma'):
                        continue

                    path_done = []
                    # IMPORT SHOT FOR SHOT IN SEQUENCE
                    if input_path not in path_done:
                        input_path = input_path.replace('\\', '/')
                        path_done.append(input_path)
                    # ns = os.path.abspath(input_path).split('\\')[-1].split('.')[0]
                    # ns = input_path.split('/')[-1].split('.')[0]
                    ns = 'CM_{0}'.format(shot.name())
                    cmds.namespace(set=':')

                    camera_node_list = maya_utils.import_file(
                        input_path, namespace=ns, messager=worker.message)

                    for cam_node in camera_node_list:
                        """                        
                        if cmds.objectType(cam_node, isType='transform'):
                        suffix = ''
                        if '_AlembicNode' in cam_node:
                            suffix = '_AlembicNode'

                        if cmds.namespace(exists=':{0}'.format(ns)) is False:
                            cmds.namespace(addNamespace=ns)

                        cmds.namespace(set=':{0}'.format(ns))
                        try:
                            cam_node = cmds.rename(cam_node, 'CM_Main{0}'.format(suffix))
                        except RuntimeError:
                            messager('LOCKED NODE FOUND : {0}'.format(cam_node))
                        """

                        if cam_node.endswith('_AlembicNode'):
                            # start_frame = cmds.getAttr('{0}.startFrame'.format(cam_node))
                            offset_value = cmds.getAttr('{0}.offset'.format(cam_node))
                            camera_offset = offset_value + shot.montage.first.get()
                            cmds.setAttr('{0}.offset'.format(cam_node), camera_offset)

                        if not cam_node.endswith('CM_Main'):
                            continue
                        try:
                            maya_utils.organize_sequencer(
                                cam_node, sequence_in, sequence_out)

                        except:
                            continue
                        for sound in sounds_list:
                            if '.backup' in sound:
                                continue
                            ## TEMP
                            if '_16b' in sound:
                                continue
                            try:
                                sound = sound.replace('\\', '/')
                                sound_name = sound.split('/')[-1].split('.wav')[0]
                                maya_utils.add_sound(sound, sound_name, sequence_in)
                            except:
                                continue

                        sequence_in = sequence_out + 1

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

    def post_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        import maya.cmds as cmds
        """        
        for input in self._task.inputs.mapped_items():
            input_path = input.get_direct_read_path()

            ext = os.path.splitext(input_path)[1]
            if ext == ".abc":
                alembic_name = os.path.basename(input_path)
                worker.message("Get Alembic %s" % alembic_name)
                for node in cmds.ls(type="AlembicNode"):
                    path = cmds.getAttr("%s.abc_File" % node)
                    worker.message(path)
                    if not os.path.exists(path) and os.path.basename(path) == alembic_name:
                        worker.message("Replace path %s to %s" % (path, input_path))
                        cmds.setAttr("%s.abc_File" % node, input_path, type="string")
        super(UbiCamWork, self).post_configure_scene(job, worker)
        """
        maya_utils.reap_references()

        cam_list = cmds.ls(type='camera')
        for cam in cam_list:
            if 'CM_Main' not in cam:
                continue

            # near / far clip x10
            for attr in ['nearClipPlane', 'farClipPlane']:
                try:
                    cmds.setAttr('{0}.{1}'.format(cam, attr), lock=False)
                    value = cmds.getAttr('{0}.{1}'.format(cam, attr))
                    value = value *10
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


class MayaAnimBaked(MayaAlembicBaked):
    FAMILY = 'AnimBaked'


class MayaLayoutProduct(MayaProduct):
    FAMILY = "LayoutProduct"


class AnimTask(ShotProductTask):
    TYPENAME = 'Setup'
    ICON = 'setup'

    _shot = flow.Parent()

    @classmethod
    def enabled_casting_actor_types(cls):
        return [MayaGPUActor, SceneDescriptionActor, MayaAnimActor, MayaAssemblyActor,MayaLayoutActor]

    def available_work_types(self):
        return [MayaAnimWork]

    def get_default_work_type(self, for_basename=''):
        return MayaAnimWork

    def available_product_types(self):
        return [MayaAnimBaked, MayaSceneDescription, AttributesJsonProduct]

    def get_default_product_type(self):
        return MayaAnimBaked


class CameraBaked(MayaAnimBaked):

    FAMILY = 'CameraBaked'

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import bake
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0, 2, 'Opening Scene.')
        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)
        maya_utils.reap_references(worker.message)
        worker.set_progress(1, 2, 'Baking Scene.')
        bake.export_alembic_cache(product_file, with_cams=True, messager=worker.message)

        worker.set_progress(2, 2, 'Publishing Bake.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Product Generation", job.do_validate.get())


class CameraMayaProduct(MayaProduct):
    pass


class CameraTask(AnimTask):

    def available_product_types(self):
        return [CameraMayaProduct, CameraBaked]

    def get_default_product_type(self):
        return CameraMayaProduct


class LayoutTask(AnimTask):

    def available_product_types(self):
        return [MayaLayoutProduct, MayaAnimBaked, MayaSceneDescription, AttributesJsonProduct]

    def get_default_product_type(self):
        return MayaLayoutProduct
