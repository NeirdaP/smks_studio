# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import logging

from kabaret import flow
from smks_kabaret.flow import SmksAction, SmksObject
from smks_kabaret.values.choices import SmksMultiChoice

from .shot_task import ShotProductTask
from ..asset.actors import (
    SceneDescriptionActor, BlenderActorRenderHI, BlenderActorRenderUHI, BlenderActorRenderLO, BlenderActorRenderMD
)
from ...work_files.blender import BlenderWork
from ...products.blender import BlenderProduct


class BlenderLightingWork(BlenderWork):

    _shot = flow.Parent(4)
    _context = flow.Child(LightingContext)

    def get_context_node(self):
        return self._context

    def get_casting_info(self):
        return self._shot.get_casting_info()

    def get_shots_info(self):
        return self._shot.get_shots_info()

    def set_shots_info(self, info):
        return self._shot.set_shots_info(info)

    def _ingest_input(self, worker, main_source_path, input, is_update):
        import bpy
        from ...project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.burrow.products.scene_description import SceneDescriptionJson
        from smks_studio.flow.burrow.products.scene_description.blender import BlenderSceneDescription

        input_path = input.get_direct_read_path()
        ext = os.path.splitext(input_path)[1]
        namespace = input.namespace.get()

        handled = False
        reference = ''

        if not is_update and self._shot.shot.get():
            return

        if isinstance(input, AssetActorInput):
            lighting_input = input.actor.get_actor()

            try:

                if ext == ".blend":
                    # cas des actors render
                    # TODO identifier le type d'actor maya

                    asset_col = blender_utils.create_collection(lighting_input._asset.ASSET_SHORT_TYPE)
                    blender_utils.set_active_collection(asset_col.name)

                    if lighting_input == "Anim":
                        blender_utils.append_blender_objects(lighting_input.get_direct_read_path(),
                                                             collection_pattern='*:MODEL*')

                    elif lighting_input in ("GPU", "Layout"):
                        blender_utils.reference_external_scene(lighting_input.get_direct_read_path(),
                                                               library_override=False,
                                                               id=namespace,
                                                               instanciate=False,
                                                               collection_pattern='*:MODEL*')
                    else:
                        raise ValueError("actor type must be GPU, Layout or Anim")

                elif ext == ".abc":

                    blender_utils.assign_alembic_to_objects(
                        bpy.data.collections.get("*%s:MODEL.*" % lighting_input._asset.name()).objects,
                        lighting_input.get_direct_read_path(),
                        is_match=lambda obj, abc_obj_path: obj["maya_name"] in abc_obj_path.path,
                        read_data={"VERT", "POLY"})

                elif isinstance(lighting_input, SceneDescriptionJson):

                    lighting_input.read_and_apply(BlenderSceneDescription,
                                                  sd_version=input.version.get(),
                                                  asset_visitor=None)


            except Exception as e:
                worker.message("Importing missing asset instead of %s due to %s" % (namespace, e))

        if reference:
            try:
                self.file.dependencies.list.add_item_from(input_path, input.file)
            except AttributeError:
                self.file.dependencies.list.add_item_from(input_path, input)

        if not handled:
            super(MayaAnimWork, self)._ingest_input(worker, main_source_path, input, is_update)

    def configure_scene(self, worker, source_path):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender.lighting import apply_render_settings

        super(BlenderLightingWork, self).configure_scene(worker, source_path)

        apply_render_settings()

    def load(self):
        import bpy
        if not bpy.app.background:
            session = self.root().session()
            session.create_view(bl_space_type="VIEW_3D")



class LightingTask(ShotProductTask):
    TYPENAME = 'Setup'
    ICON = 'setup'

    @classmethod
    def enabled_casting_actor_types(cls):
        return [SceneDescriptionActor, BlenderActorRenderHI, BlenderActorRenderUHI,
                BlenderActorRenderLO, BlenderActorRenderMD]

    def available_work_types(self):
        return [BlenderLightingWork]

    def get_default_work_type(self, for_basename=''):
        return BlenderLightingWork

    def available_product_types(self):
        return []

    def get_default_product_type(self):
        return BlenderProduct

    def allow_bab(self):
        return True


