# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os

from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.common.file.json_file import JsonFile


class AttributesJsonProduct(MayaProduct):
    INGEST_PRIORITY = 150
    FAMILY = 'Attributes'

    def _injection_provider(self, slot_name, default_type):
        return JsonFile

    @classmethod
    def type_name(cls):
        return "Attributes Json"

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya.export_attributes_from_maya import execute_in_maya
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name

        source = self.main_source.get()
        product_file = self.file.path()

        maya_utils.open_scene(source.get_direct_read_path())

        meshes = maya_utils.list_set_content(get_bksn_name(self._asset.name()))
        execute_in_maya(meshes, product_file)

        worker.set_progress(2, 2, 'Publishing Scene.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Json Generation", job.do_validate.get())


class ShotAttributesJsonProduct(AttributesJsonProduct):
    INGEST_PRIORITY = 150
    FAMILY = 'ShotAttributes'

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya.export_attributes_from_maya import execute_in_maya
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name

        source = self.main_source.get()
        product_file = self.file.path()

        maya_utils.open_scene(source.get_direct_read_path())

        meshes = []
        for asset in self._task._shot.casting.mapped_names():
            meshes += maya_utils.list_set_content(get_bksn_name(asset))

        meshes = maya_utils.ls("*:c_rigAdd")

        execute_in_maya(meshes, product_file)

        worker.set_progress(2, 2, 'Publishing Scene.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Json Generation", job.do_validate.get())

    def read_and_apply(self):
        from smks_studio.flow.common.dcc_scripts.blender.import_attributes_in_blender import execute_in_blender

        json_filepath = self.file.path()
        execute_in_blender(json_filepath)

class CameraAttributesJsonProduct(AttributesJsonProduct):
    INGEST_PRIORITY = 130
    FAMILY = 'CameraAttributes'

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya.export_attributes_from_maya import execute_for_camera
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        source = self.main_source.get()
        product_file = self.file.path()

        maya_utils.open_scene(source.get_direct_read_path())

        range = self._asset.get_scene_range()
        camera = maya_utils.get_camera(self._asset.get_cameras())
        execute_for_camera(camera, product_file, range[0], range[1])

        worker.set_progress(2, 2, 'Publishing Scene.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Json Generation", job.do_validate.get())

    def read_and_apply(self, camera):
        from smks_studio.flow.common.dcc_scripts.blender.import_attributes_in_blender import execute_for_camera

        json_filepath = self.file.path()

        if os.path.exists(json_filepath):
            execute_for_camera(json_filepath, camera)




