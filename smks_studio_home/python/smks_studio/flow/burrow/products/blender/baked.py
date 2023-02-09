# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from smks_studio.flow.common.file.alembic import AlembicArchive

from . import BlenderProduct


class BlenderAlembicBaked(BlenderProduct):
    TYPENAME = 'Bake'

    def _injection_provider(self, slot_name, default_type):
        return AlembicArchive

    def build(self, job, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils
        super(BlenderProduct, self).build(job, worker)
        main_source = self.main_source.get()
        source_path = main_source.get_direct_read_path()

        job.set_progress(0, 100, "Open Scene")

        bpy.ops.wm.open_mainfile(filepath=source_path)
        job.set_progress(25, 100, "Export")
        meshes = utils.list_meshes("*", get_hierarchy=True)
        worker.message("Exporting %d meshes" % len(meshes))
        utils.remove_all_modifiers(meshes)
        utils.export_alembic(self.file.working_path(), meshes)

        job.set_progress(90, 100, "Publish")
        if job.do_publish.get():
            self.file.do_publish("Export Alembic from %s" % os.path.basename(source_path), job.do_validate.get())
