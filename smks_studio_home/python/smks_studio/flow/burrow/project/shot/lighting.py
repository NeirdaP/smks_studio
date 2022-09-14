# """
#  .. codeauthor:: Florentin LUCE <https://gitlab.com/florentinluce>
# """
import os
import shutil

from kabaret import flow
from smks_kabaret.flow import SmksAction
from smks_kabaret.utils import copy_child
# Work file
from smks_studio.flow.burrow.work_files.blender.lighting import BlenderLightingWork, BlenderConfoAnimWork
from smks_studio.flow.burrow.project.shot.shot_task import ShotProductTask

# Product
from smks_studio.flow.burrow.products.blender import BlenderProduct
from smks_studio.flow.burrow.products.images.render import RenderProduct, BlenderLightingRenderProduct
from smks_studio.flow.burrow.products.maya.baked import CameraBaked
from smks_studio.flow.burrow.project.shot import CameraTask
from smks_studio.flow.burrow.project.shot.shot_task import ShotDispatcherTask, ShotInputs

from smks_studio.flow.burrow.project.asset.actors import BlenderActorRenderHI, BlenderActorRenderUHI,\
    BlenderActorRenderLO, BlenderActorRenderMD, SceneDescriptionActor, BlenderActorRenderMDLO, BlenderActorRenderMDHI
from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
from smks_studio.flow.burrow.products.blender.attributes_json import BlenderActorsAttributesJsonProduct
from smks_studio.flow.burrow.products.blender.blast import BlenderBlastProduct
from smks_studio.flow.burrow.products.maya.attributes_json import ActorsAttributesJsonProduct
from smks_studio.flow.burrow.products.blender.cache import FXCacheProduct
from smks_studio.flow.burrow.work_files.blender.cache import FXCacheWork
from smks_studio.flow.common.task.status import SmksTaskStatusChoice
from smks_kabaret.flow import indexed_relation


class GetKeyLights(SmksAction):
    ICON = 'lighting'
    _task = flow.Parent()
    _shot = flow.Parent(3)

    def run(self, button):
        keyshot_product = self._shot.get_keyshot_task_product(self._task)
        if keyshot_product:
            input = self._task.inputs.add_input_from_product(keyshot_product)
            input.namespace.set("keyshot")

    def allow_context(self, context):
        return True


class AddAnimInputs(SmksAction):
    """
    Add all inputs from task Anim and also the camera baked/attributes json from the task Camera (it also updates the input)
    """
    _shot = flow.Parent(4)
    _task = flow.Parent(2)

    def add_anim_inputs(self):
        from smks_studio.flow.burrow.project.shot.anim import AnimTask
        from smks_studio.flow.burrow.products.maya.attributes_json import AttributesJsonProduct

        anim_task = self._shot.get_task_of_type(AnimTask)
        cam_task = self._shot.get_task_of_type(CameraTask)

        if anim_task:
            for product in anim_task.products.mapped_items():
                self._task.send_product_to_task(product, task_types=[type(self._task)])

        if cam_task:
            for product in cam_task.products.mapped_items():
                if isinstance(product, (CameraBaked, AttributesJsonProduct)):
                    self._task.send_product_to_task(product, task_types=[type(self._task)])
        self._task.inputs.touch()

    def run(self, button):
        self.add_anim_inputs()


class BaseLightingInputs(ShotInputs):

    add_anim_inputs = flow.Child(AddAnimInputs)


class BaseLightingTask(ShotDispatcherTask):

    inputs = copy_child(ShotProductTask.inputs, BaseLightingInputs).ui(show_filter=True)

    @classmethod
    def enabled_casting_actor_types(cls):
        return [BlenderActorRenderMD, BlenderActorRenderHI, BlenderActorRenderMDLO,
                BlenderActorRenderMDHI, BlenderActorRenderLO, BlenderActorRenderUHI,
                SceneDescriptionActor]

    def available_work_types(self):
        return [BlenderLightingWork, BlenderConfoAnimWork, ]

    def get_default_work_type(self, for_basename=''):
        return BlenderConfoAnimWork

    def available_product_types(self):
        return [BlenderProduct, BlenderLightingRenderProduct]

    def get_default_product_type(self):
        return BlenderProduct

    def allow_bab(self):
        return True

    def copy_fx_cache(self, fx_cache, blender_work, blender_product):
        from smks_studio.utils.file import file_modification_date

        last_product_version = blender_work.file.get_valid_versions()[-1]
        last_work_version = fx_cache.file.get_valid_versions()[-1]

        vs_system = self.root().project().versioning_system()

        work_revision = vs_system.get_version_revision(fx_cache.file, last_work_version)
        vs_system.add_version_to_revision(fx_cache.file, last_product_version, work_revision)

        product_name = blender_product.file.path_basename()

        new_FX_product = self.get_product_of_type(FXCacheProduct, create=True)
        new_FX_product.basename.set('blendcache_%s' % product_name.split('.')[0])

        if fx_cache.file.can_publish()[0]:
            fx_cache.file.do_publish('Auto publish from scene validation')

        work_path = fx_cache.get_direct_read_path()
        product_path = new_FX_product.file_path()

        work_fxs = os.listdir(work_path)

        if work_fxs:
            if file_modification_date(os.path.join(work_path, work_fxs[0])) > file_modification_date(product_path):
                shutil.copytree(work_path, product_path, dirs_exist_ok=True)
                new_FX_product.file.do_publish('Copy cache from %s' % fx_cache.basename.get(), True)

    def get_prod_tracker_render_task_name(self):
        return self.root().project().admin.production_tracker.lighting_render_task_name.get()

    def on_validate(self, product):
        super(BaseLightingTask, self).on_validate(product)

        if isinstance(product, BlenderLightingWork):
            self.get_product_of_type(BlenderLightingRenderProduct, create=True)

            new_product = self.get_product_of_type(BlenderProduct, create=True, strict=True)
            new_product.main_source.set(product)
            new_product.generate(force=True, do_publish=True, do_validate=True)

            fx_cache = self.get_work_of_type(FXCacheWork)

            if fx_cache:
                self.copy_fx_cache(fx_cache, product, new_product)

    def make_folder_key(self, name):
        return name.replace('.', '').replace('-', '_')

    def get_folder(self, basename, create=True):
        """
        For render job, get a folder for the given pass
        :param basename:
        :param create: if True creates the render folder
        :return:
        """
        name = self.make_folder_key(basename)
        try:
            render = self.products.get_mapped(name)
        except flow.MappedNameError:
            if create:
                render = self.products.direct_add_product(name, BlenderLightingRenderProduct)
            else:
                raise KeyError("There is no folder with name %r" % basename)
        return render.folder

    def get_folder_from_scene_name_and_render_name(self, scene_basename, render_name, create=False):
        """
        For Comp Muster, get the render folder for the the scene name and
        write node name
        :param scene_basename:
        :param render_name:
        :param create: if True creates the render folder
        """
        basename = self.make_folder_name(scene_basename, render_name)
        return self.get_folder(basename, create)

    def make_folder_name(self, scene_basename, render_name):
        """
        For Comp Muster, format the render folder name according to the the scene name and
        write node name
        :param scene_basename:
        :param render_name:
        """
        if render_name == "All":
            return "{}-Rendered".format(self._shot.name())
        return "{}-Rendered_{}".format(self._shot.name(), render_name)

    def send_product_to_task(self, product, task_types=None):

        from smks_studio.flow.burrow.products.maya.baked import MayaActorAnimBaked
        from smks_studio.flow.burrow.products.maya.baked import MayaActorLayoutBaked

        for task_type in task_types:
            task = self.get_shot().get_task_of_type(task_type, create=True, strict=True)
            task.inputs.update_from_casting()

            # Add as inputs
            input = task.inputs.add_input_from_product(product)

            # write inputs attribute from product
            if isinstance(product, MayaActorAnimBaked):
                input.namespace.set(product.namespace.get())
            elif isinstance(product, MayaActorLayoutBaked):
                input.namespace.set(product.assets_linked.get())


class ConfoAnimTask(BaseLightingTask):
    TYPENAME = 'Confo Anim'

    def __init__(self, parent, name):
        super(ConfoAnimTask, self).__init__(parent, name)
        blast = self.get_product_of_type(BlenderBlastProduct)
        if blast:
            blast.main_source.set(None)
        self.lighting_requirements = 0

    def available_product_types(self):
        return super(ConfoAnimTask, self).available_product_types() + [BlenderBlastProduct]

    def available_work_types(self):
        return [BlenderLightingWork, BlenderConfoAnimWork]

    def get_default_work_type(self, for_basename=''):
        return BlenderConfoAnimWork

    def on_validate(self, product):
        """
        Triggered when validating the following products or works:
            Blender Confo Anim Work:
            - Create the Actor Attributes JSON if doesn't exists
                with the product as main source and publish validate it
            Actor Attributes JSON:
            - Create the task Fx and Lighting and add itself to the input
                (or replace if there are already an Actor Attributes JSON)
            BlenderProduct:
            - Create task Fx and Lighting, create the work and add itself as the main source
            FXCacheProduct:
            - Create task Lighting, create the FXCacheWork and add itself as the main source, and copy all the
                cache of the FXCacheProduct into FXCacheWork
        Then it generate Lighting, and initialize the work if it's not in WIP or TODO
        :param product: Product that are validate
        :return:
        """

        super(ConfoAnimTask, self).on_validate(product)

        if isinstance(product, BlenderConfoAnimWork):
            if not self.get_product_of_type(BlenderActorsAttributesJsonProduct):
                new_product = self.get_product_of_type(BlenderActorsAttributesJsonProduct, create=True)
                new_product.main_source.set(product)
                new_product.generate(force=True, do_publish=True, do_validate=True)
            self.lighting_requirements = 0

        if isinstance(product, BlenderActorsAttributesJsonProduct):
            self.lighting_requirements += 1

            for task_type in (LightingTask):
                next_task = self.get_shot().get_task_of_type(task_type, create=True, strict=True)
                next_task.inputs.add_input_from_product(product)

                for input in next_task.inputs.mapped_items():
                    if isinstance(input, ProductRefInput):
                        if isinstance(input.product.get(), ActorsAttributesJsonProduct):
                            next_task.inputs.remove(input.name())

        if type(product) is BlenderProduct:
            for task_type in (LightingTask):
                next_task = self.get_shot().get_task_of_type(task_type, create=True, strict=True)
                work = next_task.get_default_work(create=True)
                work.main_source.set(product)
                self.lighting_requirements += 1

        if isinstance(product, FXCacheProduct):
            next_task = self.get_shot().get_task_of_type(LightingTask, create=True, strict=True)
            work = next_task.get_work_of_type(FXCacheWork, create=True)
            work.main_source.set(product)
            work_path = work.file_path()
            product_path = product.get_direct_read_path()

            shutil.copytree(product_path, work_path, dirs_exist_ok=True)

            work.file.do_publish('Copy cache from %s' % product.basename.get(), True)

        if self.lighting_requirements >= 2:  # Need at least the ActorAttributesJSON and a BlenderProduct

            # Generate Lighting
            for task_type in (LightingTask):
                next_task = self.get_shot().get_task_of_type(task_type, create=True, strict=True)
                next_task.inputs.update_from_casting()

                if task_type is LightingTask:
                    keyshot_product = self._shot.get_keyshot_task_product(next_task)
                    if keyshot_product:
                        next_task.inputs.add_input_from_product(keyshot_product)

                # next_task.status.update_from_prod_tracker()
                work = next_task.get_default_work(create=True)
                if not os.path.isfile(work.file_path()):
                    work.initialize(force=True, do_publish=True, do_validate=False)


class ReinitRenderProductsAction(SmksAction):

    _task = flow.Parent()

    def run(self, button):
        for output in self._task.outputs.mapped_items():
            if type(output) == RenderProduct:
                self._task.outputs.change_type(output.name(), BlenderLightingRenderProduct)
        self._task.outputs.touch()


class LightingTaskStatusChoice(SmksTaskStatusChoice):

    def prod_tracker_task_dict(self):

        task_name = self.root().project().admin.production_tracker.lighting_task_name.get()
        return self.get_prod_tracker_task_from_name(task_name)


class LightingRenderTaskStatusChoice(SmksTaskStatusChoice):

    def prod_tracker_task_dict(self):

        task_name = self.root().project().admin.production_tracker.lighting_render_task_name.get()
        return self.get_prod_tracker_task_from_name(task_name)


class LightingTask(BaseLightingTask):
    TYPENAME = 'Lighting'
    ICON = 'lighting'
    status = indexed_relation(flow.Param("", LightingTaskStatusChoice).ui(label="Lighting", hidden=True), 1)
    render_status = indexed_relation(flow.Param("", LightingRenderTaskStatusChoice).ui(label="Render", hidden=True), 1)
    reinit_render_products = flow.Child(ReinitRenderProductsAction)

    with flow.group("Pipe Stuff"):
        get_keylight = flow.Child(GetKeyLights)

    def available_work_types(self):
        return [BlenderLightingWork]

    def get_default_work_type(self, for_basename=''):
        return BlenderLightingWork

    def on_render_start(self, job_id):
        """
        Function called when dispatcher starts rendering
        :param int job_id: dispatcher's job id
        """
        self.render_status.publish_status(self.root().project().admin.task_statuses.rendering.get().upper())

    def get_output_basename(self, job):

        output_file = job.attributeGetString("BLENDEROUTPUTFILE")
        basename = os.path.splitext(output_file)[0]
        return basename

    def on_validate(self, product):
        """
        Triggered when validating the given product or work of Lighting :
            BlenderProduct or RenderProduct :
                - Create Compositing task and add itself as an input. Create the work of compositing if it doesn't
                exists and don't initialize it if the status is already in Toodo or WTS
        :param product: Product that are validate
        """
        from smks_studio.flow.burrow.project.shot.comp import CompTask

        super(LightingTask, self).on_validate(product)
        comp_task = None

        if isinstance(product, RenderProduct):
            # when validate blender product send render product to comp
            comp_task = self.get_shot().get_task_of_type(CompTask, create=True)
            comp_task.inputs.add_input_from_product(product)

            work = comp_task.get_default_work(create=True)
            # comp_task.status.update_from_prod_tracker()
            if not os.path.isfile(work.file_path()):
                work.initialize(force=True, do_publish=True, do_validate=False)

    def default_images_product(self):
        return self.get_product_of_type(BlenderLightingRenderProduct, create=True)

