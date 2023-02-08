# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import json

from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.common.file.json_file import JsonFile


def transfer_data_from_confo_anim_json(json_file_path, messager=None):
    """
    parse every mesh in scene and compare them with json[data]. Transfer values when matches
    :param str json_file_path: path to json

    TODO: this function may be optimized, find objects rather than travelling all objects
    """
    import bpy

    from smks_studio.flow.common.dcc_scripts.blender.attributes_io \
        import set_value_on_attr, get_json_data
    from smks_studio.flow.common.dcc_scripts.blender.utils import print_message

    messager = messager or print_message

    json_data = get_json_data(json_file_path)

    ATTR_MATCHING = dict(
        visibility=["hide_render", "hide_viewport"],
        maya_name=[],
        initial_name=[],
        currentUVSet=[],
    )

    for obj in bpy.data.objects:
        if obj.type not in ('MESH', 'EMPTY'):
            continue

        if obj.name not in json_data:
            continue

        for attr_dict in json_data[obj.name]:
            messager("Applying attributes to {}".format(obj.name))
            for attr_name, fvalue in attr_dict.items():
                for frame, value in fvalue.items():
                    blender_attrs = ATTR_MATCHING.get(attr_name)
                    if blender_attrs is None:
                        blender_attrs = [attr_name]

                    for attr in blender_attrs:
                        set_value_on_attr(obj, attr, not value, frame=frame)


class BlenderAttributesJsonProduct(BlenderProduct):
    """
    Json product which contains blender objects attributes
    Especially visibility which are not exported with in the cache alembics and custom attributes which
    is useful for the c_rig_add controller
    """
    INGEST_PRIORITY = 150
    TYPENAME = 'Attributes'

    def _injection_provider(self, slot_name, default_type):
        return JsonFile

    @classmethod
    def type_name(cls):
        return "Attributes Json"

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0.5, 2, 'Opening Scene.')
        blender_utils.open_scene(source.get_direct_read_path())

        worker.set_progress(1, 2, 'exporting data.')
        self.export(product_file, worker)

        worker.set_progress(2, 2, 'Publishing Scene.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Json Generation", job.do_validate.get())

    def export(self, product_file, worker):
        """
        Override this method to change the json export
        """
        from smks_studio.flow.common.dcc_scripts.blender.attributes_io import export_blender_attributes
        export_blender_attributes(product_file)

    def get_value(self, key):
        import traceback
        traceback.print_stack()
        print("WARNING: Is this function really used ?")
        data = {}

        json_filepath = self.file.path()
        if os.path.exists(json_filepath):
            with open(json_filepath) as file:
                data = json.load(file)

        return data.get(key, None)


class BlenderActorsAttributesJsonProduct(BlenderAttributesJsonProduct):
    TYPENAME = 'ActorsAttributes'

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
        from smks_studio.flow.common.dcc_scripts.blender.attributes_io import export_blender_attributes
        export_blender_attributes(product_file)

    def read_and_apply(self, messager=None):
        """
        Read the json product and apply the stored attributes in corresponding assets

        TODO: Should be a classmethod, this method should be used according to the DCC in which we are. e.g
        MayaActorsAttributesJson.read_and_apply(product_generated_by_blender)
        """
        from smks_studio.flow.common.dcc_scripts.blender.utils import print_message

        messager = messager or print_message

        json_file_path = self.file.get_direct_read_path()

        transfer_data_from_confo_anim_json(json_file_path, messager)
