# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow
from smks_studio.flow.common.file.alembic import AlembicArchive
from smks_studio.flow.common.jobs.blender_job import BlenderJob
from smks_studio.flow.common.jobs.local_job import MayaLocalJob
from smks_studio.flow.supa_nexus.dpa.file.product import Product


class ModAlembic(Product):
    SET_SUFFIX = "_mod_output"
    TYPENAME = "ModOutput"

    export_origin = flow.Param("Maya").ui(editable=False)
    scale_info = flow.Param(1.0).ui(editable=False)

    def _injection_provider(self, slot_name, default_type):
        return AlembicArchive

    def get_make_product_job_type(self, for_source):
        from ..maya import MakeMayaProductJob
        from ..blender import MakeBlenderProductJob

        if not for_source:
            raise ValueError("Cannot determine process type without source input")
        source_path = for_source.file_path()
        if source_path.endswith('.ma'):
            return MakeMayaProductJob
        elif source_path.endswith('.blend'):
            return MakeBlenderProductJob
        raise ValueError("Cannot process file source {}".format(source_path))

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()

    def maya_pre_build_work(self):
        """
        Function called before exporting the alembic
        """
        return

    def build_from_maya(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0.5, 2, 'Opening Scene.')
        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)
        maya_utils.reap_references(worker.message)
        self.maya_pre_build_work()
        worker.set_progress(1, 2, 'Baking Scene.')

        objects = self.get_objects_to_export()

        if not objects:
            raise RuntimeError("The selection set {} does not contain valid shapes".format())

        generate_alembic.export_alembic(product_file, objects_list=objects, root=False)

    def build_from_blender(self, job, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils

        main_source = self.main_source.get()
        source_path = main_source.get_direct_read_path()

        job.set_progress(0, 100, "Open Scene")

        bpy.ops.wm.open_mainfile(filepath=source_path)
        job.set_progress(25, 100, "Export")
        meshes = utils.list_meshes("*", get_hierarchy=True)
        worker.message("Exporting %d meshes" % len(meshes))
        utils.remove_all_modifiers(meshes)
        utils.export_alembic(self.file.working_path(), meshes)

    def get_objects_to_export(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        bksn_set_name = self._asset.get_bksn_set_name()
        mod_output_set_name = "{}{}".format(self.get_asset().name(), self.SET_SUFFIX)
        objects = maya_utils.filter_set_content(bksn_set_name) + \
            maya_utils.filter_set_content(mod_output_set_name)
        return objects

    def build(self, job, worker):

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        if isinstance(job, MayaLocalJob):
            self.build_from_maya(job, worker)
        elif isinstance(job, BlenderJob):
            self.build_from_blender(job, worker)

        worker.set_progress(2, 2, 'Publishing Bake.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Product Generation",
                                 job.do_validate.get())
            self.touch()


class SmoothedModAlembic(ModAlembic):
    TYPENAME = "SmoothedModOutput"

    def maya_pre_build_work(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        maya_utils.cmds.polySmooth(self.get_objects_to_export(), divisions=2)

        for obj in self.get_objects_to_export():
            maya_utils.cmds.polySmooth(obj, divisions=1)

