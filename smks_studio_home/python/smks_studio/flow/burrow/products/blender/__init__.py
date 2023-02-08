# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.common.file.blender import BlenderScene
from smks_studio.flow.common.jobs.blender_job import BlenderJob
from smks_studio.flow.supa_nexus.dpa.file.product import Product


class MakeBlenderProductJob(BlenderJob):
    _product = flow.Parent(2)
    do_publish = flow.BoolParam(True)
    do_validate = flow.BoolParam(True)
    publish_message = flow.Param("")
    prod_tracker_status = flow.Param("")

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        self._product.build(self, worker)

    def title(self):
        return "Make {} Job".format(self._product.type_name())


class BlenderProduct(Product):
    TYPENAME = 'Blender'

    def _injection_provider(self, slot_name, default_type):
        return BlenderScene

    def get_make_product_job_type(self, for_source):
        return MakeBlenderProductJob

    def default_namespace(self):
        """
        Prefix to use for blender object, e.g. CH_Yolo:left_arm, it allow to
        get unique name when more than one asset are referenced/imported
        """
        try:
            return "{}_{}:".format(self._asset.ASSET_SHORT_TYPE, self._asset.name())
        except AttributeError:
            return "{}:".format(self._asset.name())

    def build(self, job, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils

        super(BlenderProduct, self).build(job, worker)
        main_source = self.main_source.get()

        job.set_progress(0, 100, "Initialize")

        if main_source:
            bpy.ops.wm.open_mainfile(filepath=main_source.get_direct_read_path())
        # TODO : use inheritance instead for this
        self.freeze_actors_version(worker)
        utils.save_scene(filepath=self.file.working_path())

        try:
            message = job.publish_message.get()
        except AttributeError:
            message = ""
        if not message:
            message = "Initialize Product"
        self.file.do_publish(message, True)

    def freeze_actors_version(self, worker):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender.utils import replace_linked_collection
        from smks_studio.flow.burrow.project.asset.actors import BlenderActor

        work = self._task.get_default_work()

        for input in self._task.inputs.mapped_items():
            if not isinstance(input, AssetActorInput):
                continue

            namespace = input.namespace.get()
            version = input.actor.get_actor().file.get_valid_versions()
            filepath = input.get_direct_read_path().replace("VALID", version[-1])

            if work.is_actor_anim(namespace) or not isinstance(input.actor.get_actor(), BlenderActor):
                continue

            try:
                asset_col = next(col for col in bpy.data.collections if col.get("reference_id") == namespace)
                replace_linked_collection(asset_col.all_objects, filepath, root_collection=asset_col)
            except:
                worker.warning("%s : cannot freeze input version" % namespace)
