import os
import logging
import tempfile

from kabaret import flow
from smks_kabaret.flow import SmksAction, SmksRelative
from smks_kabaret.utils import find_closest_parent_of_type
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.burrow.work_files.maya.render import MayaRenderContext
from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import controller
from smks_studio.flow.common.dispatcher.submit.maya_submit import MayaRenderSubmitGroup
from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
from smks_studio.flow.burrow.project.asset.shading import MayaRenderActor, MayaProxyActor


class ConfoRenderAssemblyController(controller.KabaretAssemblyController):
    ACTORS = {
        MayaRenderActor.type_name(): MayaRenderActor,
        MayaProxyActor.type_name(): MayaProxyActor
    }

    def switch_actor(self, ref, actor_namespace, target_type):
        from kabaret import flow

        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.utils.file import make_smart_path
        input = self.get_input_from_namespace(actor_namespace)
        try:
            input.actor.set(target_type)
        except flow.MappedNameError:
            pass

        ref_transforms = utils.cmds.ls("{}:*".format(actor_namespace), type="transform")
        if not ref_transforms:
            original_parent = None
        else:
            original_parent = utils.roots_of([ref_transforms[0]])

        path = make_smart_path(input.actor.get_actor().get_direct_read_path())
        if path.replace('\\', '/') != utils.reference_path(ref).replace('\\', '/'):
            new_nodes = utils.change_reference(ref, path)
        else:
            return
        self._work.file.notify_dependency(path, input)

        new_nodes = utils.cmds.ls(new_nodes, type="transform")
        if not new_nodes or not original_parent:
            return

        ref_roots = utils.roots_of(new_nodes)
        for ref_root in ref_roots:
            ref_parent = utils.cmds.listRelatives(ref_root, p=True)

            if not ref_parent == original_parent[0]:
                try:
                    ref_root = utils.cmds.parent(ref_root, original_parent[0])
                except Exception:
                    pass
                else:
                    utils.clear_transforms(ref_root)

    def get_input_from_namespace(self, namespace):
        """
        Actor switching is only meant for Gpu alembics,
        so we raise an error here if the given namespace does not correspond to a Gpu
        """
        if namespace.startswith(":"):
            namespace = namespace[1:]
        if namespace.endswith(":"):
            namespace = namespace[:-1]

        if ":" in namespace:
            # It's a set
            try:
                set_namespace, namespace = namespace.split(":")
            except ValueError:
                raise RuntimeError("Namespace {} is not handled by the pipe".format(namespace))
            else:
                set_input = self._task.inputs.get_mapped(set_namespace)
                gpu_render_input = self.get_gpu_render_input(set_input.actors)

        else:
            gpu_render_input = self.get_gpu_render_input(self._task.inputs)

        return self.get_actor_from_gpu_render_input(gpu_render_input, namespace)

    def get_gpu_render_input(self, smks_map):
        from smks_studio.flow.supa_nexus.dpa.file.input import GpuRenderInput

        items = smks_map.mapped_items()
        for item in items:
            if type(item) is GpuRenderInput:
                return item

    def get_actor_from_gpu_render_input(self, gpu_render_input, namespace):
        if not gpu_render_input:
            raise RuntimeError("{} is not a gpu alembic".format(namespace))

        try:
            render_actor_input = gpu_render_input.actors.get_mapped(namespace)
        except flow.MappedNameError:
            raise RuntimeError("{} is not a gpu alembic".format(namespace))

        return render_actor_input


class LightingAssemblyController(ConfoRenderAssemblyController):
    _entity = flow.Parent(4)

    def get_input_from_namespace(self, namespace):
        """
        Actor switching is only meant for Gpu alembics,
        so we raise an error here if the given namespace does not correspond to a Gpu
        """
        from smks_studio.flow.burrow.project.shot.lighting import MayaConfoRenderTask
        if namespace.startswith(":"):
            namespace = namespace[1:]
        if namespace.endswith(":"):
            namespace = namespace[:-1]

        tasks = self._task._mng.parent._mng.parent
        task = tasks.get_task_of_type(MayaConfoRenderTask, create=True)

        if not namespace.startswith(MayaConfoRenderTask.TASK_SHORT_TYPE):
            raise RuntimeError("Namespace {} does not come from ConfoRender and is not handled by the pipe".format(namespace))

        namespace = namespace[len(MayaConfoRenderTask.TASK_SHORT_TYPE) + 1:]
        if ":" in namespace:
            # It's a set
            try:
                set_namespace, namespace = namespace.split(":")
            except ValueError:
                raise RuntimeError("Namespace {} is not handled by the pipe".format(namespace))
            else:
                set_input = task.inputs.get_mapped(set_namespace)
                gpu_render_input = self.get_gpu_render_input(set_input.actors)

        else:
            gpu_render_input = self.get_gpu_render_input(task.inputs)

        return self.get_actor_from_gpu_render_input(gpu_render_input, namespace)


class ShowConfoRenderActorsManager(SmksAction):
    ICON = "actor"

    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import launcher
        launcher.run(ConfoRenderAssemblyController(self._task, self._work))


class ShowLightingActorsManager(SmksAction):
    ICON = "actor"
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya.assemblies_toolbox import launcher
        launcher.run(LightingAssemblyController(self._task, self._work))


class ImportBifrostAction(SmksAction):
    ICON = "bifrost"
    _context = flow.Parent()

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask
        from smks_studio.flow.burrow.project.asset.shading import MayaBifrostActor
        if button == self.CANCEL:
            return

        casting_items = self._context.get_work().get_task().get_shot().casting.mapped_items()
        for item in casting_items:
            casted = item.casted.get()
            if not casted:
                continue
            shading_task = casted.get_task_of_type(MayaShadingTask)
            if not shading_task:
                continue
            bifrost_product = shading_task.get_product_of_type(MayaBifrostActor)
            if not bifrost_product:
                continue
            maya_utils.ensure_group_exists("|_bifrost_set_")
            maya_utils.import_file(
                bifrost_product.get_direct_read_path(),
                namespace=item.reference_id.get(),
                parent="_bifrost_set_"
            )

    def needs_dialog(self):
        return False


class MayaConfoRenderContext(MayaRenderContext):

    import_bifrost = flow.Child(ImportBifrostAction)
    actors_manager = flow.Child(ShowConfoRenderActorsManager)

    def on_maya_load(self):
        """
        Here we make sure the type of actors are correctly set,
        as reference of reference replacement can't be saved by maya,
        so we switch manually to the stored type in the ConfoRender inputs on scene startup
        """
        from smks_studio.flow.supa_nexus.dpa.file.input import SetRenderActorInput, GpuRenderInput

        try:
            self._parent.on_maya_load()
        except AttributeError:
            pass

        super(MayaConfoRenderContext, self).on_maya_load()
        gpu_inputs = [i for i in self.task_to_load_from().inputs.mapped_items() if isinstance(i, GpuRenderInput)]
        for ipt in gpu_inputs:
            self.load_actor_from_gpu_input(ipt)

        set_inputs = [i for i in self.task_to_load_from().inputs.mapped_items() if isinstance(i, SetRenderActorInput)]
        for set_input in set_inputs:
            for item in set_input.actors.mapped_items():
                if type(item) is not GpuRenderInput:
                    continue
                self.load_actor_from_gpu_input(item)

    def load_actor_from_gpu_input(self, ipt):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        actors_manager = self.actors_manager_type()(self.task_to_load_from(),
                                                    self.task_to_load_from().get_default_work())
        for actor in ipt.actors.mapped_items():
            actor_namespace = actor.namespace.get()
            ref_node = self.get_ref_node(actor_namespace)

            try:
                actors_manager.update_actor_ref_path(ref_node, actor_namespace)

            except Exception as e:
                import traceback
                traceback.print_exc()
                print("\tError when changing actor {}: {}".format(actor_namespace, e))
            else:
                try:
                    utils.load_reference(ref_node)
                except Exception as e:
                    self.logger.warning("\tError when loading {}: {}".format(ref_node, e))

    def on_maya_save(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        super().on_maya_save()
        references = utils.ls(rf=True)
        for ref in references:
            try:
                path = utils.reference_path(ref)
            except RuntimeError:
                continue
            try:
                namespace = utils.cmds.referenceQuery(ref, namespace=True)
            except RuntimeError:
                continue
            if namespace.startswith(':'):
                namespace = namespace[1:]
            actor_input = self.get_input_from_namespace(namespace)
            if not actor_input:
                continue
            actor_input.actor.set_from_path(path)

    def get_input_from_namespace(self, namespace):
        from smks_studio.flow.burrow.project.set.set_dress import SetActorInput
        inputs = self.task_to_load_from().inputs
        if ":" in namespace:
            try:
                set_namespace, asset_namespace = namespace.split(":")
            except ValueError:
                return

            if not inputs.has_mapped_name(set_namespace):
                return
            set_input = inputs.get_mapped(set_namespace)
            if not isinstance(set_input, SetActorInput):
                return
            if not set_input.actors.has_mapped_name(asset_namespace):
                return
            return set_input
        else:
            if not inputs.has_mapped_name(namespace):
                return
            return inputs.get_mapped(namespace)

    def task_to_load_from(self):
        return self.get_task()

    def actors_manager_type(self):
        return ConfoRenderAssemblyController

    def get_ref_node(self, namespace):
        return "{}RN".format(actor_namespace)


class MayaLightingContext(MayaConfoRenderContext):
    _entity = flow.Parent(5)
    actors_manager = flow.Child(ShowLightingActorsManager)

    def task_to_load_from(self):
        from smks_studio.flow.burrow.project.shot.lighting import MayaConfoRenderTask
        return self._entity.get_task_of_type(MayaConfoRenderTask, create=True)

    def get_ref_node(self, namespace):
        from smks_studio.flow.burrow.project.shot.lighting import MayaConfoRenderTask
        return "{}:{}RN".format(MayaConfoRenderTask.TASK_SHORT_TYPE, namespace)

    def get_input_from_namespace(self, namespace):
        from smks_studio.flow.burrow.project.set.set_dress import SetActorInput
        from smks_studio.flow.burrow.project.shot.lighting import MayaConfoRenderTask

        inputs = self.task_to_load_from().inputs
        if namespace.startswith(MayaConfoRenderTask.TASK_SHORT_TYPE):
            namespace = namespace[len(MayaConfoRenderTask.TASK_SHORT_TYPE) + 1:]
        if ":" in namespace:
            try:
                set_namespace, asset_namespace = namespace.split(":")
            except ValueError:
                return

            if not inputs.has_mapped_name(set_namespace):
                return
            set_input = inputs.get_mapped(set_namespace)
            if not isinstance(set_input, SetActorInput):
                return
            if not set_input.actors.has_mapped_name(asset_namespace):
                return
            return set_input
        else:
            if not inputs.has_mapped_name(namespace):
                return
            return inputs.get_mapped(namespace)


class MayaConfoRenderWork(MayaWork):
    """
    This Work will be referenced in the Lighting work
    We use it to be able to reinitialize the lighting without losing the lighting artist's work
    """
    _task = flow.Parent(2)
    _maya_context = flow.Child(MayaConfoRenderContext)

    def get_maya_settings(self):
        from smks_studio.flow.burrow.project.shot import Shot

        settings = self._task.get_settings().maya.as_dict()

        if find_closest_parent_of_type(self, Shot) is not None:
            first, last = self._task.get_shot().get_montage().get_scene_range()

            settings["start"] = first
            settings["end"] = last

        return settings

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    def pre_build_work(self):
        """
        Function called before the build method
        Used to get the inputs we need from anim, and the render actors
        """
        import os
        import logging
        from smks_studio.flow.burrow.project.shot.anim import AnimTask
        from smks_studio.flow.burrow.products.maya.baked import \
            MayaActorAnimBaked, MayaActorGPUBaked, MayaActorSetBaked, AdditionalAnimOutput
        from smks_studio.flow.burrow.project.set import Set, SetDressTask
        from smks_studio.flow.burrow.project.shot.fx import FXTask

        super().pre_build_work()
        # Determine if we are in a Set or in a Shot and choose the right input task type
        is_set = find_closest_parent_of_type(self, Set) is not None
        input_task_type = SetDressTask if is_set else AnimTask
        input_task = self._task._tasks.get_task_of_type(input_task_type)

        if not input_task:
            raise Exception("Can't build Confo Render because task of type {} does not exist".format(
                input_task_type.TYPENAME
            ))

        input_task_outputs = input_task.outputs

        for opt in input_task_outputs.mapped_items():
            if isinstance(opt, (MayaActorAnimBaked, MayaActorGPUBaked, MayaActorSetBaked)):
                self._task.add_render_input_from_product(opt)
            else:
                self._task.inputs.add_input_from_product(opt)
        # Add Fxs
        fx_task = self.get_task()._tasks.get_task_of_type(FXTask)
        if not fx_task:
            return
        for fx_work in fx_task.works.mapped_items():
            root = fx_work.cache.get_valid_read_path()
            if not os.path.isdir(root.replace("\\", "/")):
                continue

            for obj in os.listdir(root):
                object_path = os.path.normpath(os.path.join(root, obj))
                if os.path.isdir(object_path):
                    for file in os.listdir(object_path):
                        # Import the first vdb found
                        if not os.path.splitext(file)[1] == ".vdb":
                            continue
                        filepath = os.path.join(object_path, file)

                        self.get_task().inputs.add_input_from_file(filepath)
                        break

                else:
                    extension = os.path.splitext(object_path)[1]
                    if not extension == ".abc":
                        logging.getLogger("kabaret.smks_studio.blender").info(
                            "{} object not imported because '{}' not supported".format(object_path, extension))
                        continue
                    self.get_task().inputs.add_input_from_file(object_path)

    def _ingest_input(self, worker, main_source_path, input, is_update):

        from smks_studio.flow.supa_nexus.dpa.file.input import SetRenderActorInput

        if isinstance(input, ProductRefInput):
            product = input.product.get()
            self.ingest_product_ref_input(worker, product, input)

        elif isinstance(input, SetRenderActorInput):
            for ipt in input.actors.mapped_items():
                product = ipt.product.get()
                self.ingest_product_ref_input(worker, product, ipt)

        else:
            super()._ingest_input(worker, main_source_path, input, is_update)

    def ingest_product_ref_input(self, worker, product, input):
        from smks_studio.flow.burrow.products.maya.baked import MayaActorSetBaked, MayaActorGPUBaked, MayaActorAnimBaked

        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        if isinstance(product, MayaActorGPUBaked):
            self.ingest_actor_gpu_baked(product, worker)
        elif isinstance(product, MayaActorAnimBaked):
            parent = self.make_parent_object_from_product_input(input)
            self.ingest_actor_anim_baked(product, parent, worker)
        else:
            maya_utils.ensure_reference(
                product.get_direct_read_path(),
                namespace=input.namespace.get()
            )

    def ingest_actor_set_baked(self, product, worker):
        from smks_studio.flow.burrow.products.maya.baked import MayaSetActorAnimBaked
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        maya_utils.cmds.namespace(add=product.namespace.get())
        for set_alembic in product.set_alembics.mapped_items():
            if isinstance(set_alembic, MayaSetActorAnimBaked):
                parent = self.make_parent_object_from_set_alembic(set_alembic)
                self.ingest_actor_anim_baked(set_alembic, parent, worker)
            else:
                self.ingest_actor_gpu_baked(set_alembic, worker)

    def ingest_actor_anim_baked(self, product, parent, worker):
        import os
        from smks_studio.flow.burrow.project.asset import CameraAsset
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        namespace = product.namespace.get()

        product_path = product.get_direct_read_path().replace("\\", "/")
        # Check if a corresponding render actor exists in inputs

        asset = product.asset_from.get()

        if not isinstance(product.asset_from.get(), CameraAsset):
            render_actor = asset.get_render_actor()
            if not os.path.exists(render_actor.get_direct_read_path()):
                raise RuntimeError("Asset {} has no RenderActor".format(
                    asset.name())
                )
            # make sure the namespace exist in the scene,
            # as giving a nested namespace to a reference does not work if it does not already exist

            try:
                maya_utils.cmds.namespace(add=namespace)
            except RuntimeError:
                # Namespace already exist
                pass

            new_nodes = maya_utils.ensure_reference(
                render_actor.get_direct_read_path(),
                namespace=namespace,
                parent=parent
            )

            # Reset all transforms  of render actor before merging alembic,
            # as all the transforms (including hierarchy) will be applied by the alembic
            to_reset = maya_utils.cmds.ls(new_nodes, type="transform")

            if not to_reset:
                worker.warning("Cannot find any transforms in {}".format(render_actor.path_basename()))
                return

            maya_utils.cmds.makeIdentity(to_reset, t=True, r=True, s=True)

            # Get all objects from the namespace recursively (also gets children namespaces)
            maya_utils.cmds.namespace(setNamespace=namespace)
            maya_utils.cmds.namespace(relativeNames=True)

            objs = maya_utils.cmds.ls("*", recursive=True, type="mesh")
            objs = [maya_utils.cmds.listRelatives(obj, p=True)[0]
                    for obj in objs if maya_utils.cmds.listRelatives(obj, p=True)]
            objs = ["{}:{}".format(namespace, obj) for obj in objs]

            maya_utils.cmds.namespace(setNamespace=':')
            maya_utils.cmds.namespace(relativeNames=False)

            failures = maya_utils.merge_alembic(
                product_path,
                maya_utils.filter_objects(
                    objs,
                    object_types=["mesh"],
                    all_descendants=False,
                ),
                force_copy_vertices=product.force_copy_vertices.get(),
                worker=worker
            )

            for fail in failures:
                worker.warning(str(fail))

        else:
            maya_utils.ensure_reference(
                product.get_direct_read_path(),
                namespace=namespace,
                parent=parent)

    def ingest_actor_gpu_baked(self, product, worker):

        # Here we will parent the actor renders under the groups created by the gpu alembic
        # To do so, we use namespaces to match actor renders to their corresponding groups in the gpu alembic
        # The namespace is stored in the alembic, but if it does not exist yet in the scene, it will not add it
        # So we first import the render actors, that will also import their namespaces
        # Then we import the Gpu alembic, and namespaces should be added to their name
        # We use the AbcImport() and not the cmds.file(),
        # as this one does not add the namespace to the names for some reason
        # Then we parent the actor renders to their gpu alembic group and voila !

        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.products.maya.baked import MayaSetActorGPUBaked
        logger = logging.getLogger("kabaret.smks_studio")
        actor_roots_dict = {}
        for asset_ref in product.assets.mapped_items():
            proxy_actor = asset_ref.ref.get().get_proxy_actor()
            namespace = asset_ref.namespace.get()
            # make sure the namespace exist in the scene,
            # as giving a nested namespace to a reference does not work if it does not already exist

            try:
                maya_utils.cmds.namespace(add=namespace)
            except RuntimeError:
                # Namespace already exist
                pass
            if not os.path.exists(proxy_actor.get_direct_read_path()):
                logger.warning("Proxy Actor of {} does not exist".format(asset_ref.ref.get().name()))
                continue
            maya_utils.add_reference(proxy_actor.get_direct_read_path(), namespace=namespace)
            render_actor_roots = maya_utils.roots_of(
                maya_utils.cmds.ls("{}:*".format(namespace), type="transform"), reference=False
            )
            if isinstance(product, MayaSetActorGPUBaked):
                parent = self.make_parent_object_from_set_alembic(product)
            else:
                parent = self.make_parent_object_from_asset_ref(asset_ref)
            actor_roots_dict[namespace] = {"roots": set(render_actor_roots), "parent": parent}

        maya_utils.import_alembic(product.get_direct_read_path())

        for namespace, namespace_dict in actor_roots_dict.items():
            namespace_content = maya_utils.roots_of(
                maya_utils.cmds.ls("{}:*".format(namespace), type="transform"), reference=False
            )
            namespace_content = set(namespace_content)
            try:
                namespace_gpu_root = list(namespace_content - namespace_dict["roots"])[0]
            except IndexError:
                raise RuntimeError(
                    "An error occurred, please open the animation scene, "
                    "publish/validate it and redo the exports\n"
                    "If it persists, contact support.\n\n"
                    "Extra Info: {}: {} objects. roots: {}".format(
                        namespace, len(namespace_content), len(namespace_dict["roots"])
                    )
                )
            # Check if roots are empty, if it is, it means proxy actor is empty.
            # We cant just let the cmds.parent happen even if given objects is None,
            # as if None is given, it will parent selection instead and we don't want that

            if not namespace_dict["roots"]:
                logger.warning("Proxy Actor of {} is empty".format(product.get_asset()))
                if namespace_dict["parent"]:
                    maya_utils.cmds.parent(namespace_gpu_root, namespace_dict["parent"])
                continue

            maya_utils.cmds.parent(list(namespace_dict["roots"]), namespace_gpu_root, r=True)

            if namespace_dict["parent"]:
                maya_utils.cmds.parent(namespace_gpu_root, namespace_dict["parent"])


    def make_parent_object_from_asset_ref(self, asset_ref):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        asset = asset_ref.ref.get()
        group = ("ASSETS", asset.ASSET_SHORT_TYPE, asset.name())
        return maya_utils.make_transforms("|".join(group))

    def make_parent_object_from_set_alembic(self, set_alembic):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        asset = set_alembic._parent.asset_from.get()
        group = ("ASSETS", asset.ASSET_SHORT_TYPE, asset.name())

        return maya_utils.make_transforms("|".join(group))


class MayaLightingRenderSubmitGroup(MayaRenderSubmitGroup):
    _work = flow.Parent()

    def get_render_file_object(self):
        try:
            self._work.file.get_direct_read_path()
        except:
            raise RuntimeError("Cannot find valid version of %s" % self._work.file.path_basename())
        return self._work.file

    def get_task(self):
        return self._task

    def get_render_folders(self):
        """
        :return: task, let's task manage render folders
        """
        return self._task

    def get_dept(self):
        return "Lighting"

    def get_default_extension(self):
        return self.root().project().get_settings().rendering.extension.get()

    def get_environment(self, scene_object):
        return scene_object.maya_edit.get_environment()

    def get_project_path(self):
        return ''

    def get_on_render_start_callback_oid(self):
        return "{}/on_render_start".format(self._task.oid())

    def get_on_render_end_callback_oid(self):
        return "{}/on_render_end".format(self._task.oid())

    def get_job_prefix(self):
        return ""

    def get_job_path(self):
        from smks_studio.flow.burrow.project.shot import Shot
        entity = self.get_entity()
        job_path = [
                entity.get_film().name(),
                entity.name(),
                self.get_dept()
            ]

        # Entity is either Shot or Set, respectively Kitsu shot and asset. Asset is not part of a sequence.
        if type(entity) is Shot:
            job_path.insert(1, entity.get_sequence().name())

        return job_path


class MayaLightingWork(MayaConfoRenderWork):
    _shot = flow.Parent(4)  # type: smks_studio.flow.burrow.project.shot.Shot
    _task = flow.Parent(2)

    _maya_context = flow.Child(MayaLightingContext)
    dispatcher = flow.Child(MayaLightingRenderSubmitGroup)
    submit = SmksRelative(default_type=flow.Action)

    def get_child_relative_oid(self, relation):
        if relation is MayaLightingWork.submit:
            return self.dispatcher.submit.oid()
        return super(MayaLightingWork, self).get_child_relative_oid(relation)

    def get_maya_settings(self):
        from smks_studio.flow.burrow.project.shot import Shot

        settings = self._task.get_settings().maya.as_dict()

        shot = find_closest_parent_of_type(self, Shot)
        if shot is not None:
            first, last = shot.get_montage().get_scene_range()
            settings["start"] = first
            settings["end"] = last

        return settings

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    def pre_build_work(self):
        from smks_studio.flow.burrow.project.shot.lighting import MayaConfoRenderTask
        from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask, MayaBifrostActor
        for item in self._shot.get_casting().mapped_items():
            casted = item.casted.get()
            if not casted:
                continue
            shading_task = casted.get_task_of_type(MayaShadingTask)
            if not shading_task:
                continue
            bifrost_actor = shading_task.get_product_of_type(MayaBifrostActor)
            if not bifrost_actor:
                continue
            bifrost_input = self._task.inputs.add_input_from_product(bifrost_actor)
            bifrost_input.namespace.set(item.reference_id.get())

        # Get ConfoRender work
        pre_lighting_task = self._shot.get_task_of_type(MayaConfoRenderTask)
        if not pre_lighting_task:
            return

        pre_lighting_work = pre_lighting_task.get_work_of_type(MayaConfoRenderWork)
        if not pre_lighting_work:
            return

        pre_lighting_input = self._task.inputs.add_input_from_work(pre_lighting_work)
        pre_lighting_input.namespace.set(MayaConfoRenderTask.TASK_SHORT_TYPE)

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        super(MayaLightingWork, self).build(job, worker)

        maya_utils.save_scene()
        if job.do_publish.get():
            self.file.do_publish("", job.do_validate.get())

    def post_configure_scene(self, worker, is_update):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        project = self.root().project()
        aov_map = project.common_resources.aov_library
        render = project.common_resources.render_settings

        default_aov = aov_map.get_default()
        if default_aov:
            aov_path = aov_map.get_default().get_direct_read_path()
            if not os.path.exists(aov_path):
                worker.warning("Cannot load AOV settings from {}".format(aov_path))
            else:
                maya_utils.import_aovs(aov_path)
        default_render_settings = render.get_default()
        if default_render_settings:
            render_settings_path = render.get_default().get_direct_read_path()
            if not os.path.exists(render_settings_path):
                worker.warning("Cannot load Render settings from {}".format(render_settings_path))
            else:
                maya_utils.import_render_settings(render_settings_path)

    def make_parent_object_from_product_input(self, ipt):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.asset.shading import MayaBifrostActor

        product = ipt.product.get()
        if isinstance(product, MayaBifrostActor):
            group = ["_bifrost_set_"]
            return maya_utils.make_transforms("|".join(group))
        else:
            return super().make_parent_object_from_product_input(ipt)

    def _ingest_input(self, worker, main_source_path, input, is_update):
        from smks_studio.flow.burrow.project.asset.shading import MayaBifrostActor
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        if isinstance(input, ProductRefInput):
            product = input.product.get()
            if isinstance(product, MayaBifrostActor):
                parent = self.make_parent_object_from_product_input(input)
                maya_utils.import_file(
                    product.get_direct_read_path(),
                    namespace=input.namespace.get(),
                    parent=parent
                )
            else:
                super()._ingest_input(worker, main_source_path, input, is_update)
        else:
            super()._ingest_input(worker, main_source_path, input, is_update)

    def on_validate(self, file):
        super(MayaLightingWork, self).on_validate(file)
        return dict(next_action=self.dispatcher.submit.oid())

