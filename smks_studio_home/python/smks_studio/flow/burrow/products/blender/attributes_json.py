# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import json

from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.common.file.json_file import JsonFile


class BlenderAttributesJsonProduct(BlenderProduct):
    INGEST_PRIORITY = 150
    FAMILY = 'Attributes'

    def _injection_provider(self, slot_name, default_type):
        return JsonFile

    @classmethod
    def type_name(cls):
        return "Attributes Json"

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0, 2, 'Opening Scene.')
        blender_utils.open_scene(source.get_direct_read_path())

        worker.set_progress(1, 2, 'exporting data.')
        self.export(product_file, worker)

        worker.set_progress(2, 2, 'Publishing Scene.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Json Generation", job.do_validate.get())

    def export(self, product_file, worker):
        from smks_studio.flow.common.dcc_scripts.blender.export_attributes_from_blender import execute_in_blender
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name

        execute_in_blender(product_file)

    def get_value(self, key):
        data = {}

        json_filepath = self.file.path()
        if os.path.exists(json_filepath):
            with open(json_filepath) as file:
                data = json.load(file)

        return data.get(key, None)


class BlenderActorsAttributesJsonProduct(BlenderAttributesJsonProduct):
    FAMILY = 'ActorsAttributes'

    def update_from_source(self, source, wait_timeout=0):
        """
        :param source: can be a BaseProduct or work_file.BaseWork, it will be used as
        the main source of this product
        :param wait_timeout: if different to 0, wait for the job for the given time in seconds,
        if wait_timeout is negative, it will wait until the job end
        :return:
        """
        pass

    def export(self, product_file, worker):
        from smks_studio.flow.common.dcc_scripts.blender import export_attributes_from_blender as exp_attr

        exp_attr.execute_in_blender(product_file)

    def read_and_apply(self):
        from smks_studio.flow.common.dcc_scripts.blender.import_attributes_in_blender import execute_in_blender_lighting


        json_filepath = self.file.path()
        if os.path.exists(json_filepath):

            execute_in_blender_lighting(json_filepath)

