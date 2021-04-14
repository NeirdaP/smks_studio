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
        from smks_studio.flow.common.dcc_scripts.maya.export_attributes_from_maya import execute_in_maya
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name

        to_export = []
        for input in self._task.inputs.mapped_items():
            if input.enabled.get() and isinstance(input, AssetActorInput):
                namespace = input.namespace.get()
                asset = input.asset.get().name()
                to_export.append(namespace)
                to_export += maya_utils.list_set_content(get_bksn_name("%s:%s" % (namespace, asset)), relatives=False)

        execute_in_maya(to_export, product_file)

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

        all_distances = [d for d in data.values() if isinstance(d, float)]
        all_sizes = []
        min_dst = min(all_distances)
        max_dst = max(all_distances)
        min_size = min(all_sizes)
        max_size = max(all_sizes)

        for input_actor in input_actors:
            namespace_size = input_actor.namespace.get() + ' size'
            all_sizes.append(data[namespace_size])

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

        if maya:
            return

        for input_actor in input_actors:
            namespace = input_actor.namespace.get()
            namespace_size = namespace + ' size'
            namespace_dst = namespace + ' distance'
            namespace_visible = namespace + ' visible'

            if not data.get(namespace):
                continue

            asset_distance = data[namespace_dst]
            asset_size = data[namespace_size]
            asset_visible = data[namespace_visible]
            asset_size_in_image = asset_size * focal / asset_distance

            if not asset_visible:
                asset_size_in_image = size * focal / max_dst

            for lod_range in LOD.keys():
                if not asset_visible:
                    asset_size_in_image = size * focal / max_dst
                if asset_size_in_image >= lod_range[0] and asset_size_in_image < lod_range[1]:
                    print("switch", namespace, "to", LOD[lod_range].type_name())
                    input_actor.actor.set(LOD[lod_range].type_name())

                    break