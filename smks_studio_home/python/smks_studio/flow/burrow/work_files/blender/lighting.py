# """
#  .. codeauthor:: Florentin LUCE <https://gitlab.com/florentinluce>
# """

import os

from kabaret import flow

from smks_studio.flow.burrow.work_files.blender import BlenderWork
from smks_studio.flow.common.action.blender import BlenderContext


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
    # muster = flow.Child(LookdevContextMusterGroup)
    # submit_muster = flow.Child(SubmitBlenderRenderMirror)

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

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from ...project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender import import_attributes_in_blender

        from smks_studio.flow.burrow.products.scene_description import SceneDescriptionJson
        from smks_studio.flow.burrow.products.scene_description.blender import BlenderSceneDescription
        from smks_studio.flow.burrow.products.maya.attributes_json import AttributesJsonProduct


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

                    asset_col = blender_utils.create_collection(lighting_input._asset.ASSET_SHORT_TYPE, suffix=False)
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

                    asset_collection = blender_utils.get_root_from_reference(namespace, get_type="collection")
                    abc_filepath = lighting_input.get_direct_read_path()

                    if not asset_collection:
                        return

                    if is_update:
                        blender_utils.load_new_filecache(asset_collection.all_objects, new_abc_filepath=abc_filepath)
                    else:
                        blender_utils.assign_alembic_to_objects(
                            asset_collection.all_objects,
                            abc_filepath,
                            is_match=lambda obj, abc_obj_path: obj["maya_name"] in abc_obj_path.path,
                            read_data={"VERT", "POLY"})

                elif isinstance(lighting_input, SceneDescriptionJson):

                    lighting_input.read_and_apply(BlenderSceneDescription,
                                                  sd_version=input.version.get(),
                                                  asset_visitor=None)

                elif isinstance(lighting_input, AttributesJsonProduct):
                    # apply json attributes on object
                    import_attributes_in_blender.execute_in_blender(lighting_input.get_direct_read_path())


            except Exception as e:
                worker.message("Importing missing asset instead of %s due to %s" % (namespace, e))

        if reference:
            try:
                self.file.dependencies.list.add_item_from(input_path, input.file)
            except AttributeError:
                self.file.dependencies.list.add_item_from(input_path, input)

        if not handled:
            super(BlenderLightingWork, self)._ingest_input(worker, main_source_path, input, is_update)

    def configure_scene(self, worker, source_path):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender.lighting import apply_render_settings

        super(BlenderLightingWork, self).configure_scene(worker, source_path)

        project = self.root().project()
        json_file = self._task.inputs.add_input_from_file(project.common_resources.lighting.aov_library)
        apply_render_settings(json_file.path())

        blender_utils.create_collection("Hologram", suffix=False)

        holdout_col = blender_utils.create_collection("Holdout", suffix=False)
        blender_utils.find_layer_collection(holdout_col.name).holdout = True

    def load(self):
        import bpy
        if not bpy.app.background:
            session = self.root().session()
            session.create_view(bl_space_type="VIEW_3D")
