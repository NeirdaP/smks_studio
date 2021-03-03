# """
#  .. codeauthor:: Florentin LUCE <https://gitlab.com/florentinluce>
# """

import os
import logging

from kabaret import flow

from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput

from smks_studio.flow.burrow.work_files.blender import BlenderWork
from smks_studio.flow.common.action.blender import BlenderContext
from smks_studio.flow.muster.blender import SubmitBlenderRenderMirror, LightingContextMusterGroup, LightingMusterGroup


class UpdateInputsAction(flow.Action):
    _work = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        self._work.update()


class LightingContext(BlenderContext):

    _work = flow.Parent()

    update_inputs = flow.Child(UpdateInputsAction)
    # switch_actors = flow.Child(SwitchActorAction)
    muster = flow.Child(LightingContextMusterGroup)
    submit_muster = flow.Child(SubmitBlenderRenderMirror)

    def __init__(self, parent, name):
        super(LightingContext, self).__init__(parent, name)
        self.file = self._work.file

    def load(self):
        import bpy
        from bpy.app.handlers import persistent
        super(LightingContext, self).load()

        if not os.environ.get("SMKS_BLENDER_USE_SCENE_SETTINGS", "True") == "True":
            if not bpy.app.background:
                self._work.apply_blender_settings()
            else:
                @persistent
                def load_handler(scene):
                    self._work.apply_blender_settings(scene)
                bpy.app.handlers.render_init.append(load_handler)

        if not bpy.app.background:
            session = self.root().session()
            session.create_view(bl_space_type="VIEW_3D")


class BlenderLightingWork(BlenderWork):

    _shot = flow.Parent(4)
    _context = flow.Child(LightingContext)
    muster = flow.Child(LightingMusterGroup)

    with flow.group("More Actions"):
        muster_submit = flow.Child(SubmitBlenderRenderMirror)

    def get_context_node(self):
        return self._context

    def get_casting_info(self):
        return self._shot.get_casting_info()

    def get_shots_info(self):
        return self._shot.get_shots_info()

    def set_shots_info(self, info):
        return self._shot.set_shots_info(info)

    def default_collection_name(self):
        return self._shot.name()

    def update(self, **kwargs):
        try:
            import bpy
        except:
            in_blender_gui = False
        else:
            in_blender_gui = (bpy.app.background is not None) and not bpy.app.background

        if in_blender_gui:
            from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
            from smks_studio.flow.burrow.work_files.blender import FakeBlenderWorker

            main_source = self.main_source.get()
            default_collection = blender_utils.create_collection(self.default_collection_name())
            source_path = ''
            if main_source:
                source_path = main_source.file_path()

            errors = []
            for input in self._task.inputs.mapped_items():
                blender_utils.set_active_collection(default_collection.name)
                self._ingest_input(FakeBlenderWorker(), source_path, input, True)
            if errors:
                logging.getLogger("kabaret.smks_studio.blender").warning("Errors happened during input update:\n-%s" %
                                                                       "\n-".join(errors))
        else:
            super(BlenderWork, self).update(**kwargs)

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from ...project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender import alembic as blender_abc
        from smks_studio.flow.common.dcc_scripts.blender import import_attributes_in_blender

        from smks_studio.flow.burrow.products.scene_description import SceneDescriptionJson
        from smks_studio.flow.burrow.products.scene_description.blender import BlenderSceneDescription
        from smks_studio.flow.burrow.products.maya.baked import MayaActorLayoutBaked, MayaActorAnimBaked, CameraBaked
        from smks_studio.flow.burrow.products.maya.attributes_json import ShotAttributesJsonProduct, \
            CameraAttributesJsonProduct

        namespace = input.namespace.get()

        if not is_update and self._shot.shot.get():
            return

        # IMPORT ACTOR RENDER
        if isinstance(input, AssetActorInput):
            worker.message("ingest of %s" % namespace)

            actor_input = input.actor.get_actor()
            asset_col = blender_utils.create_collection(actor_input._asset.ASSET_SHORT_TYPE, suffix=False)

            #if is_update or blender_utils.get_root_from_reference(namespace, get_type="object"):
            #    return

            if self.is_actor_anim(namespace):
                blender_utils.append_blender_objects(actor_input.get_direct_read_path(),
                                                     collection_pattern='*:MODEL*',
                                                     destination=asset_col)

            else:
                blender_utils.reference_external_scene(actor_input.get_direct_read_path(),
                                                       library_override=False,
                                                       id=namespace,
                                                       instanciate=False,
                                                       collection_pattern='*:MODEL*',
                                                       destination=asset_col)

        if isinstance(input, ProductRefInput):
            product = input.product.get()

            # ASSIGN ACTOR ANIM ABC
            if isinstance(product, MayaActorAnimBaked):

                asset_collection = blender_utils.get_root_from_reference(namespace, get_type="collection")
                abc_filepath = product.get_direct_read_path()

                if asset_collection:
                    worker.message("apply ActorAnimBaked on %s" % namespace)
                else:
                    worker.warning("cannot find collection for %s" % namespace)
                    return

                blender_abc.assign_alembic_to_objects(
                    asset_collection.all_objects,
                    abc_filepath,
                    is_match=lambda obj, abc_obj_path: obj["maya_name"] in abc_obj_path.path,
                    type="modifier",
                    read_data={"VERT", "POLY"})

            # ASSIGN ACTOR LAYOUT/GPU ANIM
            elif isinstance(product, MayaActorLayoutBaked):
                abc_filepath = product.get_direct_read_path()

                asset_roots = []
                for sub_namespace in list(namespace.split(", ")):
                    root = blender_utils.get_root_from_reference(sub_namespace, get_type="object")
                    if root:
                        worker.message("apply actorLayoutBaked on %s" % namespace)
                        asset_roots.append(root)
                    else:
                        worker.warning("cannot find root for %s" % namespace)

                blender_abc.assign_alembic_to_objects(
                    asset_roots,
                    abc_filepath,
                    is_match=lambda obj, abc_obj_path: obj["maya_name"] in abc_obj_path.path,
                    type = "constraint")

            elif isinstance(product, CameraBaked):
                cam_col = blender_utils.create_collection("CM", suffix=False)
                blender_utils.set_active_collection(cam_col.name)
                blender_abc.import_alembic(product.get_direct_read_path(), scale=0.1, set_frame_range=False)

            elif isinstance(product, CameraAttributesJsonProduct):
                camera = blender_utils.get_camera("*%s*" % self._shot.name())
                product.read_and_apply(camera)

            elif isinstance(product, SceneDescriptionJson):
                product.read_and_apply(BlenderSceneDescription,
                                       sd_version=input.version.get(),
                                       asset_visitor=None)

            elif os.path.splitext(product.get_direct_read_path())[-1] == ".blend":
                lights_collection = blender_utils.create_collection("LT")
                blender_utils.append_blender_objects(product.get_direct_read_path(),
                                                     collection_pattern='LT',
                                                     destination=lights_collection)

            """
            elif isinstance(product, AttributesJsonProduct):
                # apply json attributes on object
                import_attributes_in_blender.execute_in_blender(product.get_direct_read_path())
            """

    def configure_scene(self, worker, source_path):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender.lighting import apply_render_settings

        super(BlenderLightingWork, self).configure_scene(worker, source_path)

        project = self.root().project()
        json_file = self._task.inputs.add_input_from_file(project.common_resources.lighting.render_settings)
        apply_render_settings(json_file.path())

        first, last = self._shot.montage.get_scene_range()
        blender_utils.set_range(first, last)

    def post_configure_scene(self, worker, is_update):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils

        blender_utils.create_collection("Hologram", suffix=False)

        holdout_col = blender_utils.create_collection("Holdout", suffix=False)
        blender_utils.find_layer_collection(holdout_col.name).holdout = True

    def is_actor_anim(self, namespace):
        from smks_studio.flow.burrow.products.maya.baked import MayaActorAnimBaked

        for ipt in self._task.inputs.mapped_items():
            if isinstance(ipt, ProductRefInput) and isinstance(ipt.product.get(), MayaActorAnimBaked) \
                    and ipt.namespace.get() == namespace:
                return True

        return False


class BlenderConfoAnimWork(BlenderLightingWork):

    def post_configure_scene(self, worker, is_update):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        import bpy

        bpy.context.scene.render.engine = 'BLENDER_EEVEE'
        bpy.context.scene.eevee.use_gtao = True
        bpy.context.scene.eevee.gtao_distance = 0.1

        camera = blender_utils.get_camera("*")
        camera.data.dof.use_dof = True
        camera.data.dof.aperture_fstop = 0.8
