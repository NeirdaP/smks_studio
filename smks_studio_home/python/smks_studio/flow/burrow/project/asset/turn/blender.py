from smks_studio.flow.burrow.project.asset.turn.turn import TurnScene
from smks_studio.flow.burrow.work_files.blender import BlenderWork


class BlenderTurnScene(TurnScene, BlenderWork):
    ICON = "blender"

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.burrow.project.asset.shading import ShadingBlenderProduct

        import bpy

        # Ensure it's versioned
        self.file.add_to_versioning()

        # Open the render set
        if self.render_set.get():
            default_render_set = self.render_set.get()
        else:
            default_render_set = (
                self.root()
                .project()
                .settings.shading.get_render_set_for(self.name(), "blender")
            )

        render_set = self.get_global_resources().blender_render_sets.get_mapped(
            default_render_set
        )
        bpy.ops.wm.open_mainfile(filepath=render_set.path())

        # Create host collection
        default_collection = blender_utils.create_collection(
            self.default_collection_name()
        )
        blender_utils.set_active_collection(default_collection.name)

        # Reference last published shading blender product
        shading_product = None
        for output_name in self._task.outputs.mapped_names():
            output = self._task.outputs.get_mapped(output_name)
            if isinstance(output, ShadingBlenderProduct):
                shading_product = output.get_direct_read_path()

        blender_utils.reference_external_scene(shading_product, messager=worker.message)

        # Save file
        work_path = self.file.working_path()
        blender_utils.save_scene(work_path, messager=worker.message)

        # Publish if needed
        if job.do_publish.get():
            self.file.do_publish(
                job.publish_message.get() or "Build Work", job.do_validate.get()
            )

        # Validate
        self.file.do_validate_last_version()
