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
            self.file.do_publish(job.publish_message.get() or "Json Generation", job.make_prod_ready.get())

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
        for input in self._work.inputs.mapped_items():
            if input.enabled.get() and isinstance(input, AssetActorInput):
                namespace = input.namespace.get()
                to_evaluate.append(namespace)

        camera = maya_utils.get_camera(self._asset.get_cameras(), type="transform")

        data = maya_utils.get_distance_from_camera(to_evaluate, camera, messager=worker.warning)
        with open(product_file, 'w') as outfile:
            json.dump(data, outfile, indent=4, sort_keys=True)

    def read_and_apply(self, worker, input_actors, focal=50, maya=False):

        json_filepath = self.file.path()
        if not os.path.exists(json_filepath):
            return

        with open(json_filepath) as json_file:
            data = json.load(json_file)

        LOD = {}
        INVISIBLE = None

        focal_converted = focal * 0.1  # mm to cm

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
