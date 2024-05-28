# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os

from kabaret import flow

from smks_kabaret.flow import SmksConnection, SmksMap
from smks_kabaret.flow import SmksObject
from smks_kabaret.utils import find_closest_parent_of_type
from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.common.file.alembic import AlembicArchive
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.file.file import Folder
from smks_studio.flow.common.file.versioning import Versionable
from kabaret.app import resources
from smks_studio.flow.burrow.products.maya import MakeMayaProductJob


class MayaAlembicGPUCache(MayaProduct):
    TYPENAME = 'GPUCache'

    @classmethod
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
    ICON = "alembic"
    TYPENAME = "Bake"
    SET_NAME = "bake_output"
    # Scale maya scene to transform dm into meter,
    # see https://www.fevrierdorian.com/blog/post/2020/05/16/La-ferme-de-rendu-seconde-partie-Les-jobs
    # also see https://www.notion.so/supamonks/Scale-Rescale-Burrow-Inter-DCC-82860f3a463449ea85028830b1ac4a1b
    export_origin = flow.Param("Maya").ui(editable=False)
    scale_info = flow.Param(1).ui(editable=False)

    def _injection_provider(self, slot_name, default_type):
        return AlembicArchive

    def pre_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        super(MayaAlembicBaked, self).pre_configure_scene(job, worker)
        # Reap references to allow renaming of object
        utils.reap_references(rmv_namespace=False)
        asset = self.get_asset()
        renamed = utils.search_and_replace("_mshShape", "_msh")
        if renamed:
            worker.warning("These transforms has been renamed: {}".format(', '.join(renamed)))

        try:
            bake_output = asset.get_bake_output_set_name()
        except AttributeError:
            pass
        else:
            bake_output = utils.find_backward_compatible_set(bake_output)
            meshes_group = utils.cmds.ls("msh_grp", l=True)
            if meshes_group and meshes_group[0] not in utils.list_set_content(bake_output):
                utils.add_objects_to_set(meshes_group, bake_output)
                worker.warning("msh_grp is not in in {}".format(bake_output))

        # Reset pivot of all objects, as parents of meshes may not be exported,
        # so parent space will change, and change the pivot of meshes as a consequence.
        objects_to_reset = set()

        for obj in utils.cmds.ls(type="deformableShape", long=True):
            parents = obj.split("|")
            parents = parents[1:-1]
            parents_longname = []

            for i, parent, in enumerate(parents):
                hierarchy = parents[:i]
                parent_longname = "|".join(hierarchy) + "|" + parent
                parents_longname.append(parent_longname)

            objects_to_reset.update(parents_longname)

        utils.reset_pivots(list(objects_to_reset))
        utils.clean_shape_names()
        utils.match_shapes_namespaces_with_transforms()
    
    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()

        worker.set_progress(0.5, 2, 'Opening Scene.')
        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)
        self.pre_configure_scene(job, worker)
        worker.set_progress(1, 2, 'Baking Scene.')

        self.export()
        worker.set_progress(2, 2, 'Publishing Bake.')
        self._publish_from_job(worker, job)

    def export(self):
        """
        Function to call when inside maya to export alembics
        """
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic

        objects = self.get_objects_to_export()
        product_file = self.file.path()

        if objects:
            generate_alembic.export_alembic(
                product_file, objects_list=objects, root=self.get_export_objects_as_root()
            )

    def get_export_objects_as_root(self):
        """
        If True is returned, objects will be exported as root,
        meaning hierarchy above objects will not be exported
        """
        return True

    def get_export_set_name(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        return maya_utils.find_backward_compatible_set(self._asset.get_bake_output_set_name())

    def get_descendants(self):
        """
        If True is return, will check for all descendants in the set content to get meshes only
        """
        return True

    def get_objects_to_export(self):
        """
        :return: list of objects to be exported
        :rtype: list()
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        set_name = self.get_export_set_name()
        if self.get_descendants():
            objects = maya_utils.filter_set_content(set_name)
        else:
            objects = maya_utils.list_set_content(set_name)
        return objects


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
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self._task.default_work()
        self.main_source.set(source)

        worker.set_progress(0.5, 2, 'Opening Scene.')
        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)

        try:
            camera = maya_utils.get_camera(self._shot.get_cameras())
        except IndexError:
            camera = maya_utils.get_user_cameras()[0]
        self._task.scene_cameras.set([camera] + maya_utils.cmds.listRelatives(camera, parent=True))

        # self._task.scene_cameras.set([camera]+maya_utils.cmds.listRelatives(camera, parent=True))

        worker.set_progress(1, 2, 'Baking Camera {}'.format(camera))
        self.export()
        worker.set_progress(2, 2, 'Publishing Bake.')
        self.do_publish("Product Generation", True)

    def export(self):
        """
        Function executed in maya to bake
        """
        from smks_studio.flow.common.dcc_scripts.maya.generate_alembic import export_alembic_camera
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        try:
            camera = maya_utils.get_camera(self._shot.get_cameras())
        except IndexError:
            camera = maya_utils.get_user_cameras()[0]

        product_file = self.file.path()
        shot_range = self._shot.get_range_with_preroll()

        export_alembic_camera(
            camera,
            product_file,
            start=shot_range[0],
            end=shot_range[1],
        )


class AssetRef(SmksObject):
    ICON = "asset"
    ref = SmksConnection(flow.Object)
    namespace = flow.Param("")


class AssetsRefMap(SmksMap):
    ICON = "actor"

    @classmethod
    def mapped_type(cls):
        return AssetRef

    def add_ref(self, ref, name="", namespace=""):
        if not name:
            name = ref.name()

        name = name.replace(' ', '_').replace(".", "_")
        self._check_name(name)
        item = super(SmksMap, self).add(name, AssetRef)
        item.ref.set(ref)
        item.namespace.set(namespace)


class MayaActorGPUBaked(MayaAnimBaked):
    ICON = "gpu"
    TYPENAME = "ActorGPUBaked"
    namespace = flow.Param("").ui(editable=False)

    assets = flow.Child(AssetsRefMap)

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.shot import Shot
        from smks_studio.flow.burrow.project.set import Set
        self.file.add_to_versioning()
        source = self.main_source.get()

        worker.set_progress(0.5, 2, "Opening Scene.")

        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)

        parent = find_closest_parent_of_type(self, (Shot, Set))
        range_with_preroll = parent.get_range_with_preroll()

        worker.set_progress(1, 2, "Exporting alembic GPU caches from {} to {}.".format(
                range_with_preroll[0],
                range_with_preroll[1]
            )
        )

        self.export()
        worker.set_progress(2, 2, "Publishing Bake.")
        self.file.do_publish("Product Generation", True)

    def export(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic as abc
        from smks_studio.flow.burrow.project.shot import Shot
        from smks_studio.flow.burrow.project.set import Set

        self.link_assets()
        namespaces = [alembic.namespace.get() for alembic in self.assets.mapped_items()]
        if not namespaces:
            self.logger.warning("Cannot export GPU, there is not asset in GPU")
            return
        gpus = list()
        for namespace in namespaces:
            gpu_nodes = maya_utils.cmds.ls("{}:*".format(namespace), type="gpuCache")

            for gpu_node in gpu_nodes:
                gpu_transform = maya_utils.cmds.listRelatives(gpu_node, p=True)
                if gpu_transform:
                    gpus.extend(gpu_transform)

        if not gpus:
            self.logger.warning("Cannot export GPU Bake, cannot find any GPU of {}".format(", ".join(namespaces)))
            return

        parent = find_closest_parent_of_type(self, (Shot, Set))
        export_range = parent.get_range_with_preroll()

        maya_utils.bake_visibility(gpus, export_range[0], export_range[1])
        print("Exporting {} GPU transforms for {}".format(len(gpus), namespaces))
        abc.export_alembic(self.file_path(), objects_list=gpus, start=export_range[0], end=export_range[1])

    def link_assets(self):
        from smks_studio.flow.burrow.project.asset import MayaGPUActor
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput

        gpu_actors = [ipt for ipt in self.get_task().inputs.mapped_items() if isinstance(ipt, AssetActorInput)
                      and isinstance(ipt.actor.get_actor(), MayaGPUActor)]

        self.assets.clear()
        for gpu_actor in gpu_actors:
            asset = gpu_actor.asset.get()
            name = gpu_actor.namespace.get()
            self.assets.add_ref(asset, name, name)


    @classmethod
    def type_name(cls):
        return "Maya Actor GPU Baked"


class SetAlembics(SmksMap, FolderMixin):
    ICON = "Alembic"

    def columns(self):
        return ["Name", "Type", "Summary"]

    def _fill_row_cells(self, row, item):
        row["Name"] = item.name()
        row["Type"] = item.type_name()
        row["Summary"] = item.summary()


class SetAlembicFolder(Folder):
    """
    Just to change the icon and summary
    """
    ICON = "set"
    _parent = flow.Parent()

    def summary(self):

        if not os.path.exists(self.path()):
            return "<font color='#C42'>File not initialized.</font>"

        text = ['Available']
        image = None

        alembics = [i for i in self._parent.set_alembics.mapped_items()]
        exists = [os.path.exists(i.path()) for i in alembics]
        if any(exists):
            image = resources.get('icons.flow', 'unlock')

            valids = [i.file.can_publish() for i in alembics]
            if all(exists) and all(valids):
                text[0] = "<font color='#9CA'>Available.</font>"
                text[0] += "<br/><font color='#5F8'> Valid.</font>"

            else:
                text[0] = "<font color='#FD9'>Modified.</font>"
        else:
            text[0] = "<font color='#C42'>File not initialized.</font>"
        sum_up = '<table><tr>'

        if image:
            sum_up += '<td valign=\"middle\"><img src="%s" height="20"/></td>' % image
        sum_up += "<td valign=\"middle\"> %s</font></td></tr>" % text[0]
        for t in text[1:]:
            sum_up += "<tr><td valign=\"middle\"> %s</font></td></tr>" % t
        sum_up += "</table>"
        return sum_up

    def get_edit_action(self):
        return


class MayaActorAnimBaked(MayaAnimBaked):
    INGEST_PRIORITY = 200
    TYPENAME = "ActorAnimBaked"

    namespace = flow.Param("").ui(editable=False)
    asset_from = SmksConnection(flow.Object)
    parallel = flow.BoolParam(False)

    def get_related_input(self):
        return self._task.inputs.get_mapped(self.namespace.get())

    def link_to_asset(self):
        related_input = self.get_related_input()

        if not related_input:
            return False

        self.asset_from.set(related_input.asset.get())
        return True

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.asset import CameraAsset

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()

        namespace = self.namespace.get()

        worker.set_progress(0.2, 2, 'Opening Scene.')
        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)
        self.pre_configure_scene(job, worker)
        root = maya_utils.reference_roots(namespace)
        if not root:
            worker.message("%s is not found in maya" % namespace)

        range = self._shot.get_range_with_preroll()

        if self.parallel.get():
            maya_utils.switch_eval_mode("parallel")
        else:
            maya_utils.switch_eval_mode("dg")

        self.link_to_asset()

        if not isinstance(self.asset_from.get(), CameraAsset):
            worker.set_progress(0.5, 2, "Baking visibility")
            self.bake_visibility()

        worker.set_progress(1, 2, "Exporting alembic {} from {} to {}.".format(namespace, range[0], range[1]))
        self.export()

        worker.set_progress(2, 2, 'Publishing Bake.')
        self.file.do_publish("Product Generation", True)

    def bake_visibility(self):
        """
        Function to bake visibility on this ActorAnimBaked
        Use this only in the build method, as this will play through the timeline and will take some time
        If you have multiple ActorAnimBaked to bake visibility,
        use smks_studio.flow.common.dcc_scripts.maya.utils.bake_visibility
        by giving him the list of objects you want to bake
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        meshes = self.get_meshes_to_bake()
        shot_range = self._task.get_shot().get_range_with_preroll()

        maya_utils.bake_visibility(meshes, shot_range[0], shot_range[1])

    def get_meshes_to_bake(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        namespace = self.namespace.get()
        asset = self.asset_from.get()
        bksn_set_name = maya_utils.find_backward_compatible_set(
            asset.get_bksn_set_name(),
            namespace=namespace
        )
        bake_output_set_name = maya_utils.find_backward_compatible_set(
            asset.get_bake_output_set_name(),
            namespace=namespace
        )
        meshes = maya_utils.filter_set_content(bksn_set_name) + \
                 maya_utils.filter_set_content(bake_output_set_name)
        return meshes

    def export(self):
        """
        Function executed in maya to bake
        """
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic as abc
        self.link_to_asset()

        filepath = self.file_path()

        meshes = self.get_meshes_to_bake()
        shot_range = self._task.get_shot().get_range_with_preroll()
        abc.export_alembic(
            filepath, objects_list=meshes, start=shot_range[0], end=shot_range[1],
            messenger=self.logger.info
        )


class MayaActorSetBaked(MayaActorAnimBaked):
    """
    A Folder with all associated exports of alembics coming from the related SetActor
    """
    TYPENAME = "ActorSetBaked"
    ICON = "set"
    _shot = flow.Parent(4)
    _task = flow.Parent(2)
    set_alembics = flow.Child(SetAlembics)

    def _injection_provider(self, slot_name, default_type):
        """
        method used by kabaret to override a child type
        """
        if default_type is Versionable:
            return SetAlembicFolder
        return super(MayaActorSetBaked, self)._injection_provider(slot_name, default_type)

    def link_to_set(self):
        namespace = self.namespace.get()
        if not self._task.inputs.has_mapped_name(namespace):
            return False

        self.asset_from.set(self._task.inputs.get_mapped(namespace).asset.get())
        return True

    def get_make_product_job_type(self, for_source):
        return MakeMayaProductJob

    def pre_make_product(self):
        # Clear existing referenced actors
        self.set_alembics.clear()

        # Add alembics from referenced actor of corresponding set input
        set_input = self._task.inputs.get_mapped(self.namespace.get())
        if not set_input:
            return

        for ref_actor in set_input.actors.mapped_items():
            self.add_set_alembic_from_set_input_ref_actor(ref_actor)

    def add_set_alembic_from_set_input_ref_actor(self, actor):
        """
        Add an alembic in self.set_alembics depending on given actor
        :param SetActorInput actor: actor coming from set input
        """
        from smks_studio.flow.burrow.project.asset.rig import MayaGPUActor

        actor_type = actor.actor.get_actor_type()
        name = actor.namespace.get()
        namespace = "{}:{}".format(self.namespace.get(), actor.namespace.get())
        if actor_type is MayaGPUActor:
            if self.set_alembics.has_mapped_name(MayaSetActorGPUBaked.TYPENAME):
                product = self.set_alembics.get_mapped(MayaSetActorGPUBaked.TYPENAME)
            else:
                product = self.set_alembics.add(MayaSetActorGPUBaked.TYPENAME, MayaSetActorGPUBaked)

            product.assets.add_ref(actor.asset.get(), name, namespace)
            product.namespace.set(self.namespace.get())
        else:
            product = self.set_alembics.add(name, MayaSetActorAnimBaked)
            product.main_source.set(self.main_source.get())
            product.namespace.set(namespace)
            product.asset_from.set(actor.asset.get())

        return product

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.asset import CameraAsset

        source = self.main_source.get()

        namespace = self.namespace.get()

        worker.set_progress(0.5, 2, 'Opening Scene.')
        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)
        source.get_context_node().on_maya_load()
        self.pre_configure_scene(job, worker)
        root = maya_utils.reference_roots(namespace)
        if not root:
            worker.message("{} is not found in maya".format(namespace))

        shot_range = self._shot.get_range_with_preroll()

        if self.parallel.get():
            maya_utils.switch_eval_mode("parallel")
        else:
            maya_utils.switch_eval_mode("dg")

        if not isinstance(self.asset_from.get(), CameraAsset):
            worker.set_progress(1, 2, "Baking visibility")
            self.bake_visibility()

        worker.set_progress(1.5, 2, "Exporting alembic {} from {} to {}.".format(namespace, shot_range[0], shot_range[1]))
        self.export()

    def export(self):
        from smks_studio.utils.file import file_modification_date
        self.link_to_set()
        for set_alembic in self.set_alembics.mapped_items():
            set_alembic.file.add_to_versioning()
            set_alembic.export()
            set_alembic.file.do_publish("", True)
        self.file.last_modification.set(file_modification_date(self.file.path()))

    def get_maya_settings(self):
        return self._task.get_settings().maya.as_dict()

    def pre_configure_scene(self, job, worker):
        self.main_source.get().get_context_node().on_maya_load()
        super().pre_configure_scene(job, worker)


class MayaSetActorAnimBaked(MayaActorAnimBaked):
    """
    ActorAnimBaked used for sets
    """
    _parent = flow.Parent(2)
    _task = flow.Parent(4)
    _shot = flow.Parent(6)

    def path(self):
        return os.path.join(self._parent.path(), self._parent.basename.get())

    def get_related_input(self):
        set_namespace, actor_namespace = self.namespace.get().split(":")
        return self._task.inputs.get_mapped(set_namespace).actors.get_mapped(actor_namespace)

    def pre_configure_scene(self, job, worker):
        self.main_source.get().get_context_node().on_maya_load()
        super().pre_configure_scene(job, worker)


class MayaSetActorGPUBaked(MayaActorGPUBaked):
    """
    MayaActorGPUBaked used for sets
    """
    _parent = flow.Parent(2)
    _task = flow.Parent(4)
    _shot = flow.Parent(6)

    def path(self):
        return os.path.join(self._parent.path(), self._parent.basename.get())

    def pre_configure_scene(self, job, worker):
        self.main_source.get().get_context_node().on_maya_load()
        super().pre_configure_scene(job, worker)

    def link_assets(self):
        from smks_studio.flow.burrow.project.asset import MayaGPUActor

        self.assets.clear()
        inputs = self.get_task().inputs
        namespace = self.namespace.get()

        try:
            set_actor = inputs.get_mapped(namespace)
        except flow.MappedNameError:
            set_actor = [input_name for input_name in inputs.mapped_names() if namespace in input_name]
            try:
                set_actor = inputs.get_mapped(set_actor)
            except IndexError:
                raise RuntimeError("Cannot find input corresponding to {}".format(namespace))

        gpu_inputs = [i for i in set_actor.actors.mapped_items()
                      if isinstance(i.actor.get_actor(), MayaGPUActor)]

        for gpu_input in gpu_inputs:
            name = gpu_input.namespace.get()
            namespace = "{}:{}".format(set_actor.namespace.get(), gpu_input.namespace.get())
            asset = gpu_input.asset.get()
            self.assets.add_ref(asset, name, namespace)


class AdditionalAnimOutput(MayaAlembicBaked):
    TYPENAME = "AdditionalAnimOutput"
    SET_NAME = "additional_anim_output"
    namespace = flow.Param("additional_anim_output")

    def get_objects_to_export(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        export_set_name = self.get_export_set_name()
        objects = maya_utils.filter_set_content(export_set_name)
        return objects

    def get_export_set_name(self):
        return self.SET_NAME


class MayaActorLayoutBaked(MayaAnimBaked):
    TYPENAME = 'ActorLayoutBaked'
    INGEST_PRIORITY = 230

    assets_linked = flow.Param("")

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        self.file.add_to_versioning()
        with open(self.file.path(), 'w'):
            pass

        source = self.main_source.get()

        worker.set_progress(0, 2, 'Opening Scene for Actor Layout Baked.')
        maya_utils.open_scene(source.get_direct_read_path(), self.get_maya_settings(), worker.message)

        worker.set_progress(1, 2, 'Exporting layout and gpu alembic.')
        self.export()

        worker.set_progress(2, 2, 'Publishing Bake.')
        self.file.do_publish(job.publish_message.get() or "Product Generation", True)

    def export(self):
        """
        Function executed in maya to bake
        """
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic as abc
        from smks_studio.flow.burrow.project.asset import MayaGPUActor
        from smks_studio.flow.burrow.project.asset import MayaLayoutActor
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_core.api.smks_studio import get_convention

        # Get all the namespace of Actor GPU/Layout
        namespaces = [task_input.namespace.get() for task_input in self._task.inputs.mapped_items()
                      if isinstance(task_input, AssetActorInput)
                      and isinstance(task_input.actor.get_actor(), (MayaLayoutActor, MayaGPUActor))]

        self.assets_linked.set(", ".join(namespaces))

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
        meshes = maya_utils.filter_objects(to_export, object_types=["mesh"])
        filepath = self.file_path()
        shot_range = self._task.get_shot().get_range_with_preroll()
        abc.export_alembic(filepath, objects_list=meshes, start=shot_range[0], end=shot_range[1])
