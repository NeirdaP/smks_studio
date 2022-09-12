# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow
from smks_kabaret.flow import SmksConnection

from smks_studio.flow.common.file.alembic import AlembicArchive
from smks_studio.flow.burrow.products.maya import MayaProduct


class MayaAlembicGPUCache(MayaProduct):
    TYPENAME = 'GPUCache'

    def type_name(cls):
        return "Maya GPU Cache"

    def _injection_provider(self, slot_name, default_type):
        return AlembicArchive

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya.bake import export_gpu_cache
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0.5, 2, 'Opening Scene.')
        maya_utils.open_new_scene('', self.get_maya_settings(), worker.message)
        maya_utils.import_file(source.get_direct_read_path())
        maya_utils.reap_references(worker.message)
        worker.set_progress(1, 2, 'Baking Scene.')
        export_gpu_cache(product_file, messager=worker.message)

        worker.set_progress(2, 2, 'Publishing Bake.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Product Generation", job.do_validate.get())


class MayaAlembicBaked(MayaProduct):
    TYPENAME = 'Bake'

    # Scale maya scene to transform dm into meter,
    # see https://www.fevrierdorian.com/blog/post/2020/05/16/La-ferme-de-rendu-seconde-partie-Les-jobs
    # also see https://www.notion.so/supamonks/Scale-Rescale-Burrow-Inter-DCC-82860f3a463449ea85028830b1ac4a1b
    export_origin = flow.Param("Maya").ui(editable=False)
    scale_info = flow.Param(0.1).ui(editable=False)

    def _injection_provider(self, slot_name, default_type):
        return AlembicArchive

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0.5, 2, 'Opening Scene.')
        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)
        maya_utils.reap_references(worker.message)
        worker.set_progress(1, 2, 'Baking Scene.')

        bksn_name = get_bksn_name(self._asset.name())
        objects = maya_utils.get_shapes(maya_utils.list_set_content(bksn_name))

        generate_alembic.export_static_alembic(product_file, objects_list=objects,
                                               scale=self.scale_info.get())

        worker.set_progress(2, 2, 'Publishing Bake.')
        self._publish_from_job(worker, job)


class MayaAnimBaked(MayaAlembicBaked):
    TYPENAME = 'AnimBaked'
    _shot = flow.Parent(4)
    _task = flow.Parent(2)

    def update_from_source(self, source, wait_timeout=0):
        pass


class CameraBaked(MayaAnimBaked):
    INGEST_PRIORITY = 100
    TYPENAME = 'CameraBaked'
    LOCATOR_ROOT_NAME = "ROOT"

    scale_info = flow.Param(1).ui(editable=False)

    def update_from_source(self, source, wait_timeout=0):
        pass  # temporary tweak to avoid double generation

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya.generate_alembic import export_alembic_camera
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self._task.default_work()
        self.main_source.set(source)  # Force the MayaAnimCamWork as main source
        product_file = self.file.path()

        worker.set_progress(0.5, 2, 'Opening Scene.')
        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)
        range = self._shot.get_range_with_preroll()

        try:
            camera = maya_utils.get_camera(self._shot.get_cameras())
        except IndexError:
            camera = maya_utils.get_user_cameras()[0]
        self._task.scene_cameras.set([camera] + maya_utils.cmds.listRelatives(camera, parent=True))

        worker.set_progress(1, 2, 'Baking Camera {}'.format(camera))
        export_alembic_camera(camera, product_file, start=range[0], end=range[1], root_name=self.LOCATOR_ROOT_NAME)

        worker.set_progress(2, 2, 'Publishing Bake.')
        self._publish_from_job(worker, job)


class MayaActorAnimBaked(MayaAnimBaked):
    INGEST_PRIORITY = 200
    TYPENAME = 'ActorAnimBaked'

    namespace = flow.Param("").ui(editable=False)
    asset_from = SmksConnection(flow.Object)
    parallel = flow.BoolParam(True)

    def link_to_asset(self):
        namespace = self.namespace.get()
        input = self._task.inputs.get_mapped(namespace)

        if not input:
            return False

        self.asset_from.set(input.asset.get())
        return True

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic as abc
        from smks_studio.flow.common.dcc_scripts.maya import bake

        import maya.cmds as cmds

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        self.link_to_asset()

        source = self.main_source.get()

        namespace = self.namespace.get()
        asset_name = self.asset_from.get().name()
        filepath = self.file_path()
        scale = self.scale_info.get()

        worker.set_progress(0.5, 2, 'Opening Scene.')
        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)

        root = maya_utils.reference_roots(namespace)
        if not root:
            worker.message("%s is not found in maya" % namespace)

        # worker.set_progress(1, 3, 'reaping _references.')
        # maya_utils.reap_references(worker.message)

        # reload reference
        maya_utils.load_reference(namespace)
        range = self._shot.get_range_with_preroll()

        worker.set_progress(1, 2, 'exporting alembic {} from {} to {}.'.format(namespace, range[0], range[1]))

        if self.parallel.get():
            maya_utils.switch_eval_mode("parallel")
        else:
            maya_utils.switch_eval_mode("dg")

        # EXPORT ABC
        maya_utils.load_reference(namespace)

        meshes = maya_utils.list_set_content("{}:{}".format(namespace, bake.get_bksn_name(asset_name)))
        meshes = maya_utils.get_shapes(meshes, worker.message)

        try:
            abc.double_alembic_export(meshes, filepath, start=range[0], end=range[1],
                                      scale=scale)
        except Exception as error:
            worker.message("%s : cannot export normal abc because %s" % (namespace, error))
            roots = maya_utils.reference_roots(namespace)
            maya_utils.reap_reference(namespace, False)
            try:
                abc.double_alembic_export_by_geocache(meshes, roots=roots,
                                                      alembic_path=filepath, start=range[0], end=range[1],
                                                      scale=scale)
            except Exception as error:
                import traceback
                traceback.print_exc()
                raise RuntimeError("%s : cannot export geocache because %s" % (namespace, error))
            # TODO/WARNING: if something is done after the export, it cannot use this asset
            cmds.delete("{}:*".format(namespace))
        else:
            maya_utils.unload_reference(namespace)

        worker.set_progress(1, 2, 'Publishing Bake.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Product Generation", job.do_validate.get())


class MayaActorLayoutBaked(MayaAnimBaked):
    TYPENAME = 'ActorLayoutBaked'
    INGEST_PRIORITY = 230

    assets_linked = flow.Param("")

    def build(self, job, worker):
        from smks_studio.flow.burrow.project.asset.actors import MayaLayoutActor, MayaGPUActor
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput

        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.generate_alembic import export_transforms
        from smks_core.naming_conventions import get_convention

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()
        product_file = self.file.path()

        worker.set_progress(0, 2, 'Opening Scene for Actor Layout Baked.')
        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)

        # Get all the namespace of Actor GPU/Layout
        namespaces = [task_input.namespace.get() for task_input in self._task.inputs.mapped_items()
                      if isinstance(task_input, AssetActorInput)
                      and isinstance(task_input.actor.get_actor(), (MayaLayoutActor, MayaGPUActor))]

        self.assets_linked.set(", ".join(namespaces))

        worker.set_progress(1, 2, 'exporting layout and gpu alembic.')

        world_ctrl = []
        """ 
        Todo: Get all core controllers and check for the flag of the last transform
        for name in get_convention_names():
            world_ctrl.extend(get_convention(name).get_core_controllers().values())
        """
        world_ctrl.extend(get_convention("Supamonks").get_core_controllers().values())

        to_export = []
        for ctrl in reversed(world_ctrl):  # Get first deepest controller (c_fly_anim actually)
            # Todo:  Get the last c_fly for all asset (actually it can be different for all)
            #  but we take the same for every
            to_export = maya_utils.ls(["{}:{}".format(namespace, ctrl) for namespace in namespaces])
            if to_export:
                break
        if not to_export:
            raise RuntimeError("There is no Layout controller ! "
                               "Looking for {}".format(world_ctrl))

        try:
            export_transforms(to_export, product_file, messager=worker.warning, scale=0.1)
        except ValueError as e:
            worker.message(e)

        worker.set_progress(2, 2, 'Publishing Bake.')
        if job.do_publish.get():
            self.file.do_publish(job.publish_message.get() or "Product Generation", job.do_validate.get())
