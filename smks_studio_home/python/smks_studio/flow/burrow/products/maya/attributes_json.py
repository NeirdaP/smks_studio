# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import json

from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.common.file.json_file import JsonFile


class AttributesJsonProduct(MayaProduct):
    INGEST_PRIORITY = 150
    TYPENAME = 'Attributes'

    def _injection_provider(self, slot_name, default_type):
        return JsonFile

    @classmethod
    def type_name(cls):
        return "Attributes Json"

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0.5, 2, 'Opening Scene.')
        maya_utils.open_scene(source.get_direct_read_path())

        worker.set_progress(1, 2, 'exporting data.')
        self.export(product_file, worker)

        worker.set_progress(2, 2, 'Publishing Scene.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Json Generation", job.do_validate.get())

    def export(self, product_file, worker):
        from smks_studio.flow.common.dcc_scripts.maya.export_attributes_from_maya import execute_in_maya
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name

        meshes = maya_utils.filter_set_content(get_bksn_name(self._asset.name()))
        execute_in_maya(meshes, product_file)

    def get_value(self, key):
        data = {}

        json_filepath = self.file.path()
        if os.path.exists(json_filepath):
            with open(json_filepath) as file:
                data = json.load(file)

        return data.get(key, None)


class ActorsAttributesJsonProduct(AttributesJsonProduct):
    """
    Json product which contains maya objects attributes, especially c_rigAdd attributes
    """

    TYPENAME = 'ActorsAttributes'

    @classmethod
    def type_name(cls):
        return "Maya Attributes Json"

    def update_from_source(self, source, wait_timeout=0):
        pass

    def export(self, product_file, worker):
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.common.dcc_scripts.maya import export_attributes_from_maya as exp_attr
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name

        start, end = self._task.get_shot().get_scene_range()

        to_export = []
        for input in self._task.inputs.mapped_items():
            if input.enabled.get() and isinstance(input, AssetActorInput):
                namespace = input.namespace.get()
                asset = input.asset.get().name()

                worker.message("Checking attributes of {}".format(namespace))
                to_export.append(exp_attr.get_rig_add_in_scene(namespace=namespace))
                bksn_content = maya_utils.filter_set_content(get_bksn_name("%s:%s" % (namespace, asset)))
                to_export += bksn_content + maya_utils.get_shapes(bksn_content)

        exp_attr.execute_in_maya(to_export, product_file, start, end, messager=worker.message)

    def read_and_apply(self, messager=None):
        """
        TODO: this is a read_and_apply specific to blender, should be a classmethod of BlenderAttributesJson
        :param messager:
        """
        from smks_studio.flow.common.dcc_scripts.blender.attributes_io import transfer_data_from_json
        json_file_path = self.file.get_direct_read_path()
        transfer_data_from_json(json_file_path, messager=messager)


class CameraAttributesJsonProduct(AttributesJsonProduct):
    """
    Json Product which list attributes of the official camera defined by self._asset.get_camera()
    """
    INGEST_PRIORITY = 160
    TYPENAME = 'CameraAttributes'

    def export(self, product_file, worker):
        from smks_studio.flow.common.dcc_scripts.maya.export_attributes_from_maya import export_camera_attributes
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        range = self._asset.get_scene_range()

        try:
            camera = maya_utils.get_camera(self._asset.get_cameras())
        except IndexError:
            camera = maya_utils.get_user_cameras()[0]

        worker.message("Fetch attributes from {}".format(camera))
        export_camera_attributes(camera, product_file, range[0], range[1])

    def read_and_apply(self, camera):
        from smks_studio.flow.common.dcc_scripts.blender.attributes_io import execute_for_camera

        json_filepath = self.file.path()
        if os.path.exists(json_filepath):
            execute_for_camera(json_filepath, camera)


class CameraDistanceJsonProduct(AttributesJsonProduct):
    """
    Json Product containing distances between official camera and all assets
    TODO: This product has been started but not yet completed
    """
    INGEST_PRIORITY = 1
    TYPENAME = 'DistanceToCamera'

    def update_from_source(self, source, wait_timeout=0):
        pass

    def export(self, product_file, worker):
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        # NOTE: NOT YET COMPLETED
        return

        to_evaluate = []
        for input in self._task.inputs.mapped_items():
            if input.enabled.get() and isinstance(input, AssetActorInput):
                namespace = input.namespace.get()
                to_evaluate.append(namespace)

        camera = maya_utils.get_camera(self._asset.get_cameras(), type="transform")

        data = maya_utils.get_distance_from_camera(to_evaluate, camera, messager=worker.warning)
        with open(product_file, 'w') as outfile:
            json.dump(data, outfile, indent=4, sort_keys=True)

    def read_and_apply(self, worker, input_actors, focal=50, blender=False, maya=False):

        json_filepath = self.file.path()
        if not os.path.exists(json_filepath):
            return

        with open(json_filepath) as json_file:
            data = json.load(json_file)

        LOD = {}
        INVISIBLE = None

        focal_converted = focal * 0.1  # mm to cm

        if blender:
            from smks_studio.flow.burrow.project.asset.actors import BlenderActorRenderHI, BlenderActorRenderMD, \
                BlenderActorRenderLO, BlenderActorRenderProxy

            LOD = {
                (0 * focal_converted, 100 * focal_converted): BlenderActorRenderHI,
                (100 * focal_converted, 1000 * focal_converted): BlenderActorRenderMD,
                (1000 * focal_converted, 10000 * focal_converted): BlenderActorRenderLO,
                (10000 * focal_converted, float('inf')): BlenderActorRenderProxy
            }
            INVISIBLE = BlenderActorRenderProxy

        if maya:
            return

        for input_actor in input_actors:
            namespace = input_actor.namespace.get()
            if not data.get(namespace):
                continue

            asset_distance = data[namespace]["distance"]
            asset_size = data[namespace]["size"]
            asset_visible = data[namespace]["visible"]

            if not asset_visible or not asset_size or not asset_distance:
                continue

            asset_size_in_image = asset_size * focal / asset_distance

            if asset_visible:
                for lod_range in LOD.keys():
                    if asset_size_in_image >= lod_range[0] and asset_size_in_image < lod_range[1]:
                        actor_to_switch = LOD[lod_range].type_name()
                        break
            else:
                actor_to_switch = INVISIBLE.type_name()

            if actor_to_switch in input_actor.actor.choices():
                worker.message("switch", namespace, "to", actor_to_switch)
                input_actor.actor.set(actor_to_switch)
            else:
                worker.warning("%s : cannot switch to %s" % (namespace, actor_to_switch))
