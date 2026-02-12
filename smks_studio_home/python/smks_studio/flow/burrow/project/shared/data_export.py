from kabaret import flow
from smks_kabaret.flow import SmksAction, SmksObject

from smks_kabaret.values.choices import SmksMultiChoice
from smks_studio.flow.burrow.products.maya.baked import MayaActorGPUBaked, \
    MayaActorAnimBaked, MayaAnimBaked, MayaActorSetBaked, MayaSetActorAnimBaked
from smks_studio.flow.burrow.project.asset import MayaAnimActor, MayaGPUActor
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
from smks_studio.flow.common.jobs.local_job import SingleRunningJobs, MayaLocalJob, RunJobAction, PythonLocalJob


class BakeChoices(SmksMultiChoice):

    _task = flow.Parent(3)

    def unfiltered_choices(self):

        from smks_studio.flow.burrow.project.set.set_dress import MayaSetActor

        choices = set()
        for i in self._task.inputs.mapped_items():
            if isinstance(i, AssetActorInput):
                if not i.enabled.get():
                    continue
                actor_type = i.actor.get_actor_type()
                if actor_type is MayaAnimActor or actor_type is MayaSetActor:
                    choices.update([i.namespace.get()])
                elif actor_type is MayaGPUActor:
                    choices.update([MayaActorGPUBaked.TYPENAME])

        return list(choices)


class ExportData(SmksAction):
    _task = flow.Parent(1)
    _shot = flow.Parent(3)

    DEFAULT_MESSAGE = "Export bake and anim data ?"
    OK = "Export"
    FORCE = "Stop and Re-Run Export"

    def __init__(self, parent, name):
        super(ExportData, self).__init__(parent, name)
        self.process = None

    def get_buttons(self):
        if self.process and self.process.is_alive():
            self.set_warning_message("Cannot run a job when another is running")
            return [self.CANCEL, self.FORCE]
        else:
            self.message.set(self.DEFAULT_MESSAGE)
        return [self.CANCEL, self.OK]

    def run(self, button):
        import threading
        if button is self.CANCEL:
            return
        self._task.ensure_expected_folders_exist()
        self.process = threading.Thread(target=self.thread_process)
        self.process.start()

    def generate_bakes(self):
        job = self._task.actors_to_bake.jobs.create_job(force=True)
        self._task.actors_to_bake.submit._configure_job(job, SubmitBake.OK_ALL)
        job.submit()
        job.wait()

    def thread_process(self):
        self.generate_bakes()


class BakeJobs(SingleRunningJobs):

    @classmethod
    def mapped_type(cls):
        return BakeJob


class BakeJob(MayaLocalJob):
    _seq = flow.Parent(5)
    _task = flow.Parent(3)
    to_bake = flow.Param([]).ui(editable=False)
    rescale = flow.BoolParam().ui(editable=False)
    parallel = flow.BoolParam().ui(editable=False)

    def _load_actor(self, input, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.set.set_dress import MayaSetActor

        actor = input.actor.get_actor()
        input_path = input.file_path()
        if not input_path:
            worker.warning("Cannot find reference of {}".format(input.namespace.get()))
            return
        if isinstance(actor, MayaSetActor):
            maya_utils.load_reference(
                input.namespace.get(), loadReferenceDepth="topOnly", messager=worker.message
            )
        else:
            maya_utils.load_reference(
                input.namespace.get(), messager=worker.message
            )

    def _format_error(self, worker, product, exception):
        import traceback
        worker.log_debug(traceback.format_exc())
        error = str(exception).strip(" \t\n")
        if "|" in error:  # maya name objet
            error = error.rsplit("|", 1)[-1]

        product_name = product.name()
        try:
            product_name = product.namespace.get()
        except AttributeError:
            pass
        return "Cannot bake {}: {}".format(product_name, error)

    def run_job(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.set.set_dress import MayaSetActor

        worker.set_log_filename(self.get_log_filename())

        source = self._task.get_work_of_type(self._task.get_default_work_type(), create=True)

        max = 2 + len(self.to_bake.get())

        worker.set_progress(0, max, 'Opening Scene')
        maya_utils.open_scene(
            source.get_direct_read_path(), maya_settings=None, messager=worker.message,
            loadNoReferences=True
        )
        shot_range = self._task.get_shot().get_range_with_preroll()

        if self.parallel.get():
            maya_utils.switch_eval_mode("parallel")
        else:
            maya_utils.switch_eval_mode("dg")
        errors = []
        
        # Store inputs namespaces
        actor_inputs_namespaces = []
        for input in self._task.inputs.mapped_items():
            # Load actor type contained in input
            if isinstance(input, AssetActorInput):
                actor_inputs_namespaces.append(input.namespace.get())
                try:
                    self._load_actor(input, worker)
                except Exception as e:
                    worker.warning("Error when loading {}: {}".format(input.name(), e))
        # Remove any MayaAnimBaked in outputs that has a namespace
        # that is not contained in the actor_inputs_namespaces
        for output in self._task.outputs.mapped_items():
            if isinstance(output, MayaAnimBaked):
                if not output.namespace.get() in actor_inputs_namespaces:
                    print(f"Removing {output.name()}: Namespace '{output.namespace.get()}' is not contained in {actor_inputs_namespaces}")
                    self._task.outputs.remove(output.name())

        source.get_context_node().on_maya_load()
        self.pre_configure_scene()

        products = list()
        for n, namespace in enumerate(self.to_bake.get()):

            # INITIALIZE PRODUCT

            if namespace == MayaActorGPUBaked.TYPENAME:
                product_type = MayaActorGPUBaked
                product_name = self._seq.files_prefix()

            else:
                ipt = self._task.inputs.get_mapped(namespace)
                actor_type = ipt.actor.get_actor_type()
                if actor_type is MayaSetActor:
                    product = self.ensure_product_from_set(source, namespace)
                    products.append(product)
                    continue

                else:
                    product_type = MayaActorAnimBaked
                    product_name = "{}_{}".format(
                        self._seq.files_prefix(),
                        namespace
                    )
            product_already_exists = True
            product_mapped_name = self._task.outputs.get_product_mapped_name(product_name, product_type)
            if product_mapped_name not in [opt.name() for opt in self._task.outputs.mapped_items()]:
                product_already_exists = False

            product = self.ensure_product(product_name, product_type, source, namespace)
            if not product_already_exists:
                if product_type is MayaActorAnimBaked:
                    copy_vertex_value = self.root().project().settings.global_settings.force_copy_vertices.get()
                    product.force_copy_vertices.set(copy_vertex_value)

            products.append(product)

        # BAKE VISIBILITY
        worker.set_progress(1, max, "Baking Visibility")
        self.bake_visibility(products)

        for i, product in enumerate(products):
            # EXPORT ABC
            worker.set_progress(
                2 + i, max,
                "Exporting alembic {} from {} to {}.".format(product.name(), shot_range[0], shot_range[1])
            )
            try:
                product.export()
            except Exception as e:
                errors.append(self._format_error(worker, product, e))
            if not isinstance(product, MayaActorSetBaked):
                product.do_publish("Product Generation", True)

        if errors:
            raise RuntimeError("These objects cannot be exported:\n-{}".format(
                '\n - '.join(errors)
            ))

    def pre_configure_scene(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        # Reap references to allow renaming of object
        utils.reap_references(rmv_namespace=False)
        utils.clean_shape_names()
        utils.match_shapes_namespaces_with_transforms()

    def bake_visibility(self, products):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.burrow.project.asset import CameraAsset
        meshes = []
        for product in products:
            if not isinstance(product, MayaActorAnimBaked):
                continue
            product.link_to_asset()
            if isinstance(product.asset_from.get(), CameraAsset):
                continue
            meshes.extend(product.get_objects_to_export())

        shot_range = self._task.get_shot().get_range_with_preroll()
        maya_utils.bake_visibility(meshes, shot_range[0], shot_range[1])

    def ensure_product(self, product_name, product_type, source, namespace):
        product_mapped_name = self._task.outputs.get_product_mapped_name(product_name, product_type)
        if product_mapped_name in [opt.name() for opt in self._task.outputs.mapped_items()]:
            product = self._task.outputs.get_mapped(product_mapped_name)

        else:
            product = self._task.outputs.add(product_name, object_type=product_type)

        product.main_source.set(source)
        product.namespace.set(namespace)
        product.file.add_to_versioning()

        return product

    def ensure_product_from_set(self, source, namespace):
        product_name = "{}_{}".format(
            self._seq.files_prefix(),
            namespace
        )
        product_mapped_name = self._task.outputs.get_product_mapped_name(product_name, MayaActorSetBaked)

        if product_mapped_name in [opt.name() for opt in self._task.outputs.mapped_items()]:
            product = self._task.outputs.get_mapped(product_mapped_name)
            existing_products = product.set_alembics.mapped_names()
        else:
            product = self._task.outputs.add(product_name, object_type=MayaActorSetBaked)
            existing_products = []
        product.main_source.set(source)
        product.namespace.set(namespace)
        product.pre_make_product()
        force_copy_vertices_value = self.root().project().settings.global_settings.force_copy_vertices.get()
        # Set force copy vertices param from project param, only if product did not already exist
        for set_alembic in product.set_alembics.mapped_items():
            if type(set_alembic) is MayaSetActorAnimBaked:
                if set_alembic.name() in existing_products:
                    continue
                set_alembic.force_copy_vertices.set(force_copy_vertices_value)
        return product


class SubmitBake(RunJobAction):

    _task = flow.Parent(2)
    to_bake = flow.Param([], BakeChoices)
    rescale = flow.BoolParam(True).ui(hidden=True)
    parallel = flow.BoolParam(False).ui(hidden=True)

    CANCEL, OK, OK_ALL = 'Cancel', 'Run', 'All'

    def __init__(self, parent, name):
        super(SubmitBake, self).__init__(parent, name)
        self.to_bake.set(self.to_bake.unfiltered_choices())

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def _configure_job(self, job, button):

        job.rescale.set(self.rescale.get())
        job.parallel.set(self.parallel.get())

        if button == self.OK:
            job.to_bake.set(self.to_bake.get())
        if button == self.OK_ALL:
            job.to_bake.set(self.to_bake.unfiltered_choices())


class BakeGroup(SmksObject):
    ICON = 'job'
    _task = flow.Parent()
    submit = flow.Child(SubmitBake)
    jobs = flow.Child(BakeJobs).ui(sort_by="Date", sort_order="desc", expanded=True)

    def get_task(self):
        return self._task


class ExportDataJob(PythonLocalJob):
    _task = flow.Parent(2)
    _shot = flow.Parent(4)

    def run_job(self, worker):
        worker.set_log_filename(self.get_log_filename())
        self._task.outputs.clear()
        STEPS = 10

        worker.set_progress(7, STEPS, "Generate Asset Bakes")
        self.generate_bakes()

        worker.set_progress(STEPS, STEPS, "Data Exported")

    def generate_bakes(self):
        job = self._task.actors_to_bake.jobs.create_job()
        self._task.actors_to_bake.submit._configure_job(job, SubmitBake.OK_ALL)
        job.submit()
        job.wait()


class SubmitExportDataJob(RunJobAction):
    _task = flow.Parent(2)
    _jobs = flow.Parent()

    CANCEL, OK, OK_ALL = 'Cancel', 'Run', 'All'

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def _configure_job(self, job, button):
        pass

    def _get_jobs(self, button):
        return self._jobs


class ExportDataJobs(SingleRunningJobs):
    submit = flow.Child(SubmitExportDataJob)

    @classmethod
    def mapped_type(cls):
        return ExportDataJob
