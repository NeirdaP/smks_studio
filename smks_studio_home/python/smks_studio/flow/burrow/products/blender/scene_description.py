# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.common.file.json import JsonFile
from kabaret import flow


class SceneDescriptionJson(BlenderProduct):

    INGEST_PRIORITY = 150
    FAMILY = 'SceneDescription'
    asset = flow.Parent(4)
    task = flow.Parent(2)

    def _injection_provider(self, slot_name, default_type):
        return JsonFile

    @classmethod
    def type_name(cls):
        return "Scene Description Json"

    def build(self, job, worker):

        import bpy
        import json
        from smks_studio.flow.common.dcc_scripts.blender import utils
        from smks_studio.utils.file import file_modification_date

        source = self.main_source.get()
        product_file = self.file.path()
        asset = self.asset

        bpy.ops.wm.open_mainfile(filepath=source.get_direct_read_path())

        sceneDescription = {
            "casting": {},
            "date": file_modification_date(source.get_direct_read_path()),
            "path": source.get_direct_read_path(),
            "frame_in": bpy.context.scene.frame_start,
            "frame_out": bpy.context.scene.frame_end,
            "task": self.task.name()
        }

        for item in asset.casting.mapped_items():
            casted = item.casted.get()
            foundObjects = utils.find_objects("*%s*:MODEL*" % casted.name())

            for obj in foundObjects:
                if obj.instance_type != "COLLECTION":
                    continue

                try:
                    if obj['reference_id'] != item.reference_id.get():
                        continue
                except KeyError:
                    continue

                btranslation = list(obj.matrix_world.to_translation())
                brotation = list(obj.matrix_world.to_euler('XYZ'))
                bscale = list(obj.matrix_world.to_scale())

                sceneDescription['casting'][item.reference_id.get()] = {
                    'translation': [btranslation[0], btranslation[2], btranslation[1]],
                    'rotation': [brotation[0], brotation[2], brotation[1]],
                    'scale': [bscale[0], bscale[2], bscale[1]],
                    'oid': casted.oid(),
                    'name': casted.name(),
                    'blender_path': obj.instance_collection.library.filepath
                }

        with open(product_file, 'w') as json_file:
            json.dump(sceneDescription, json_file, indent=4)

        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Json Generation", job.do_validate.get())