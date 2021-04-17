# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import json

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
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0, 2, 'Opening Scene.')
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

        meshes = maya_utils.list_set_content(get_bksn_name(self._asset.name()))
        execute_in_maya(meshes, product_file)


class ActorsAttributesJsonProduct(AttributesJsonProduct):
    FAMILY = 'ActorsAttributes'

    def update_from_source(self, source):
        pass

    def export(self, product_file, worker):
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.common.dcc_scripts.maya import export_attributes_from_maya as exp_attr
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name

        to_export = []
        for input in self._task.inputs.mapped_items():
            if input.enabled.get() and isinstance(input, AssetActorInput):
                namespace = input.namespace.get()
                asset = input.asset.get().name()
                to_export.append(exp_attr.get_rig_add_in_scene(namespace=namespace))
                to_export += maya_utils.list_set_content(get_bksn_name("%s:%s" % (namespace, asset)), relatives=False)

        exp_attr.execute_in_maya(to_export, product_file)

    def read_and_apply(self):
        from smks_studio.flow.common.dcc_scripts.blender.import_attributes_in_blender import execute_in_blender

        json_filepath = self.file.path()
        if os.path.exists(json_filepath):
            execute_in_blender(json_filepath)


class CameraAttributesJsonProduct(AttributesJsonProduct):
    INGEST_PRIORITY = 160
    FAMILY = 'CameraAttributes'

    def export(self, product_file, worker):
        from smks_studio.flow.common.dcc_scripts.maya.export_attributes_from_maya import execute_for_camera
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        range = self._asset.get_scene_range()
        camera = maya_utils.get_camera(self._asset.get_cameras())
        execute_for_camera(camera, product_file, range[0], range[1])

    def read_and_apply(self, camera):
        from smks_studio.flow.common.dcc_scripts.blender.import_attributes_in_blender import execute_for_camera

        json_filepath = self.file.path()
        if os.path.exists(json_filepath):
            execute_for_camera(json_filepath, camera)


class CameraDistanceJsonProduct(AttributesJsonProduct):
    INGEST_PRIORITY = 1
    FAMILY = 'DistanceToCamera'

    def update_from_source(self, source):
        pass

    def export(self, product_file, worker):
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        to_evaluate = []
        for input in self._task.inputs.mapped_items():
            if input.enabled.get() and isinstance(input, AssetActorInput):
                namespace = input.namespace.get()
                to_evaluate.append(namespace)

        camera = maya_utils.get_camera(self._asset.get_cameras(), type="transform")

        data = maya_utils.get_distance_from_camera(to_evaluate, camera, messager=worker.warning)
        with open(product_file, 'w') as outfile:
            json.dump(data, outfile, indent=4, sort_keys=True)

    def read_and_apply(self, input_actors, focal=50, blender=False, maya=False):

        json_filepath = self.file.path()
        if not os.path.exists(json_filepath):
            return

        with open(json_filepath) as json_file:
            data = json.load(json_file)

        all_numbers = [v for v in data.values()]
        all_distances = [v["distance"] for v in all_numbers if isinstance(v["distance"], float)]
        min_dst = min(all_distances)
        max_dst = max(all_distances)
        all_sizes = [v["size"] for v in all_numbers if isinstance(v["size"], float)]
        min_size = min(all_sizes)
        max_size = max(all_sizes)

        for input_actor in input_actors:
            all_sizes.append(data[input_actor.namespace.get()]["size"])

        dist = max_dst - min_dst
        size = max_size - min_size

        LOD = {}

        if blender:
            from smks_studio.flow.burrow.project.asset.actors import BlenderActorRenderHI, BlenderActorRenderMD, \
                BlenderActorRenderLO, BlenderActorRenderProxy

            LOD = {
                (max_size * focal / min_dst, (min_size + size * 0.75) * focal / (min_dst + dist * 0.25)): BlenderActorRenderHI,
                ((min_size + size * 0.75) * focal / (min_dst + dist * 0.25), (min_size + size * 0.5) * focal / (min_dst + dist * 0.5)): BlenderActorRenderMD,
                ((min_size + size * 0.5) * focal / (min_dst + dist * 0.5), (min_size + size * 0.25) * focal / (min_dst + dist * 0.75)): BlenderActorRenderLO,
                ((min_size + size * 0.25) * focal / (min_dst + dist * 0.75), min_size * focal / max_dst): BlenderActorRenderProxy
            }

        print("...................")
        print(LOD)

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

            print("...", namespace)

            if not asset_visible:
                asset_size_in_image = size * focal / max_dst

            for lod_range in LOD.keys():

                print("......", asset_size_in_image)

                if asset_size_in_image >= lod_range[0] and asset_size_in_image < lod_range[1]:
                    print("switch", namespace, "to", LOD[lod_range].type_name())
                    input_actor.actor.set(LOD[lod_range].type_name())

                    break