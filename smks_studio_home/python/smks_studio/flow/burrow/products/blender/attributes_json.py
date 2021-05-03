# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os
import json

from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.common.file.json_file import JsonFile


class AttributesJsonProduct(BlenderProduct):
    INGEST_PRIORITY = 150
    FAMILY = 'Attributes'

    def _injection_provider(self, slot_name, default_type):
        return JsonFile

    @classmethod
    def type_name(cls):
        return "Attributes Json"

    def build(self, job, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        source = self.main_source.get()
        product_file = self.file.path()

        super(BlenderProduct, self).build(job, worker)
        main_source = self.main_source.get()

        if main_source:
            bpy.ops.wm.open_mainfile(filepath=main_source.get_direct_read_path())

        worker.set_progress(0, 2, 'Opening Scene.')

        worker.set_progress(1, 2, 'exporting data.')
        self.export(product_file, worker)

        worker.set_progress(2, 2, 'Publishing Scene.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Json Generation", job.do_validate.get())

    def export(self, product_file, worker):
        from smks_studio.flow.common.dcc_scripts.blender.export_attributes_from_blender import execute_in_blender
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name

        meshes = blender_utils.get_all_assets_objects_in_scene(get_bksn_name(self._asset.name()))
        execute_in_blender(meshes, product_file)

    def get_value(self, key):
        data = {}

        json_filepath = self.file.path()
        if os.path.exists(json_filepath):
            with open(json_filepath) as file:
                data = json.load(file)

        return data.get(key, None)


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

    def read_and_apply(self, worker, input_actors, focal=50, blender=False, maya=False):

        json_filepath = self.file.path()
        if not os.path.exists(json_filepath):
            return

        with open(json_filepath) as json_file:
            data = json.load(json_file)

        LOD = {}
        INVISIBLE = None

        focal_converted = focal * 0.1 # mm to cm

        if blender:
            from smks_studio.flow.burrow.project.asset.actors import BlenderActorRenderHI, BlenderActorRenderMD, \
                BlenderActorRenderLO, BlenderActorRenderProxy

            LOD = {
                (0*focal_converted, 100*focal_converted): BlenderActorRenderHI,
                (100*focal_converted, 1000*focal_converted): BlenderActorRenderMD,
                (1000*focal_converted, 10000*focal_converted): BlenderActorRenderLO,
                (10000*focal_converted, float('inf')): BlenderActorRenderProxy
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
