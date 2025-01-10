# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import glob
import logging
import os
from collections import OrderedDict

from kabaret import flow

from smks_kabaret.flow import SmksAction
from smks_studio.flow.burrow.products.images import TexturesFolder
from smks_studio.flow.burrow.products.maya import MayaProduct
from smks_studio.flow.burrow.products.scene_description import SceneDescriptionJson
from smks_studio.flow.burrow.project.asset.asset_task import AssetInputs
from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.jobs.local_job import (
    PythonLocalJob, RunJobAction, SingleRunningJobs, ShowWarning, ShowFormattedLog
)
from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
from smks_studio.flow.supa_nexus.dpa.file.product import Product
from .asset_task import AssetProductTask


class MayaActor(MayaProduct):

    def pre_make_product(self):
        if not self.main_source.get():
            work = self.get_task().get_default_work()
            self.main_source.set(work)

    def get_environment_namespace(self):
        return "Anim"

    def pre_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from third_party.smks_core.api.smks_studio import remove_all_anim_curves
        super(MayaActor, self)._apply_open_hooks()

        utils.remove_smooth_preview()
        if self.should_reap_references():
            self.reap_references(worker)
        remove_all_anim_curves()

        gpu_set_name = self.get_asset().get_gpu_controller_set_name()
        if len(utils.cmds.ls(gpu_set_name)) > 0:
            utils.cmds.delete(gpu_set_name)

    def reap_references(self, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        if not self.get_task().inputs.mapped_items():
            # In case work was injected
            utils.reap_references(rmv_namespace=True, messager=worker.message)
        else:
            utils.reap_references(rmv_namespace=False, messager=worker.message)
            # Remove namespaces coming from this asset

            for ipt in self.get_task().inputs.mapped_items():
                if isinstance(ipt, AssetActorInput):
                    asset = ipt.asset.get()
                else:
                    product = ipt.product.get()
                    if product:
                        asset = product.get_asset()
                    else:
                        continue
                if asset is self.get_asset():
                    namespace = ipt.namespace.get()
                    if not namespace:
                        namespace = ipt.name()
                    if utils.cmds.namespace(exists=namespace):
                        utils.cmds.namespace(removeNamespace=namespace, mergeNamespaceWithRoot=True)

    def freeze_bake_output_content(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        objects = utils.list_set_content(self.get_asset().get_bake_output_set_name())
        utils.freeze_vertices_transforms(objects)
        utils.apply_transforms(objects)

    def should_reap_references(self):
        return True

    def repath_to_low(self, path):
        path = path.replace('\\', '/')

        if 'OUTPUTS' in path:  # Tweak to get valid folder, depend of versioning, should not be here
            new_path = path
            if 'VERSIONS' not in new_path:
                new_path = new_path.replace('OUTPUTS', 'OUTPUTS/VERSIONS')
            output_folder = new_path.split('VERSIONS/')[-1].split('/')[0]
            if 'VALID' not in output_folder:
                new_path = new_path.replace(output_folder, "%s.VALID" % output_folder)
            if os.path.exists(os.path.dirname(new_path)):
                path = new_path

        new_path = path.replace("/{}/".format(TexturesFolder.HIGH_DIR),
                                "/{}/".format(TexturesFolder.LOW_DIR))
        if not os.path.exists(new_path):
            dir_path = os.path.dirname(new_path)
            if os.path.isdir(dir_path):
                basename = os.path.splitext(os.path.basename(new_path))[0]
                for element in os.listdir(dir_path):
                    if os.path.splitext(element)[0] == basename:
                        path = os.path.join(dir_path, element)
        else:
            path = new_path
        return path

    def repath_textures_to_low(self, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import shading
        from smks_studio.utils.file import compute_smart_path, make_smart_path

        textures_path_cache = dict()
        for texture_attr, path in shading.textures_path():
            path = compute_smart_path(path)
            if not os.path.exists(path):
                try:
                    path = self.find_texture_path(path, textures_path_cache, worker.message) or path
                except ValueError as e:
                    worker.message(str(e))
            path = self.repath_to_low(path)
            cmds.setAttr(texture_attr, make_smart_path(path), type="string")

    def find_texture_path(self, original_path, textures_path_cache, messager):
        """
        :param original_path:
        :param textures_path_cache: dict storing textures already found according to theirs basenames
        :return:
        """
        from smks_studio.utils.python.string import titlelized
        from .texturing import TexturingTask

        basename = os.path.basename(original_path)

        if basename in textures_path_cache:
            return textures_path_cache[basename]

        asset_path = original_path.split('assets/', 1)[-1]
        try:
            type, name, texture_path = asset_path.split('/', 2)
        except ValueError:
            messager("Cannot determine new path, %s (%s) does not correspond to scripted rules"
                     % (asset_path, original_path))
            return
        name = titlelized(name)
        new_path = ''
        try:
            asset = self.root().project().assets.get_mapped(name)
        except flow.MappedNameError:
            pass
        else:
            texturing = asset.get_task_of_type(TexturingTask)
            if texturing:
                for output in texturing.outputs.mapped_items():
                    output_path = output.file.path()
                    if not os.path.isdir(output_path):
                        continue
                    for root, folders, files in os.walk(output_path):
                        for file in files:
                            textures_path_cache[file] = os.path.join(root, file)
            if basename in textures_path_cache:
                return textures_path_cache[basename]
        return new_path

    def set_shaders_color_for_meshes(self, meshes, attribute, color, force_disconnect=True):
        import maya.cmds as cmds
        from third_party.smks_core.api.smks_studio import get_assigned_shaders

        shaders = set()
        for object in cmds.ls(meshes, shapes=True):
            object_shaders = get_assigned_shaders(object)
            if object_shaders:
                shaders.add(str(object_shaders[0]))

        for shader in shaders:
            shader_attr = "%s.%s" % (shader, attribute)
            if cmds.objExists(shader_attr):
                if force_disconnect:
                    connection = cmds.connectionInfo(shader_attr, sourceFromDestination=True)
                    if connection:
                        cmds.disconnectAttr(connection, shader_attr)
                cmds.setAttr(shader_attr, *color, type="double3")

    def clean_eyes(self):
        # clean specular of eyes meshes
        self.set_shaders_color_for_meshes(["msh_eyeball*", "msh_iris*", "msh_pupil*", "msh_cornea*"],
                                          "specularColor", [0, 0, 0])

        # clean transparency of msh_specu*
        self.set_shaders_color_for_meshes(["msh_specu*"],
                                          "transparency", [0, 0, 0])

    def fix_broken_textures(self):
        import maya.cmds as cmds
        from smks_studio.utils.file import compute_smart_path, make_smart_path
        from .texturing import TexturingTask

        available_textures = dict()
        texturing = self._asset.get_task_of_type(TexturingTask)
        if not texturing:
            return
        for output in texturing.outputs.mapped_items():
            output_valid_path = output.get_direct_read_path()
            if output_valid_path and os.path.isdir(output_valid_path):
                for image in os.listdir(output_valid_path):
                    available_textures[image.rsplit('.', 1)[0].lower().replace('_', '')] = os.path.join(
                        output_valid_path, image)

        for node in cmds.ls(type='file'):
            path = cmds.getAttr("%s.fileTextureName" % node)
            if not os.path.exists(compute_smart_path(path)):
                basename = os.path.basename(path).rsplit('.', 1)[0]
                print("%s does not exists" % basename)
                basename = basename.lower().replace('_', '')
                if basename in available_textures:
                    cmds.setAttr("%s.fileTextureName" % node,
                                 make_smart_path(available_textures[basename]), type="string")

    def post_configure_scene(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.burrow.project.asset import Asset

        self.fix_broken_textures()
        utils.fix_broken_shader()
        utils.unload_useless_plugins()
        self.clean_eyes()
        if self.should_reap_references():
            utils.clean_shape_names()
        utils.match_shapes_namespaces_with_transforms()

        renamed = utils.search_and_replace("_mshShape", "_msh")
        if renamed:
            worker.warning("These transforms has been renamed: {}".format(', '.join(renamed)))

        if isinstance(self._asset, Asset):
            posing_output_set_name = utils.find_backward_compatible_set(self._asset.get_posing_output_set_name())
            # Remove Pose Output content
            utils.cmds.delete(utils.list_set_content(
                posing_output_set_name)
            )
        super(MayaActor, self).post_configure_scene(job, worker)

    def get_export_content(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        export_content = []
        if self.export_set_name():
            export_content = utils.list_set_content(
                self.export_set_name()
            )
        return export_content

    def export_all_when_no_content(self):
        return True

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        super(MayaProduct, self).build(job, worker)
        main_source = self.main_source.get()
        self.file.trash_local()

        job.set_progress(0, 100, "Initialize")
        utils.open_new_scene(self.file.path(), self.get_maya_settings(), messager=worker.message)

        worker.set_progress(10, 100, "Open {}".format(main_source))
        if main_source:
            utils.import_file(main_source.get_direct_read_path())
            if main_source.get_direct_read_path().endswith(".abc"):
                utils.apply_transforms(utils.ls("|*"))
                utils.remove_transforms(utils.ls("*"))
                utils.apply_transforms(utils.ls("*"))
                utils.conform_objects_names(messager=worker.message)
        else:
            raise RuntimeError("No setup source found")

        worker.set_progress(30, 100, "Pre Configure")
        self.pre_configure_scene(job, worker)

        worker.set_progress(70, 100, "Post Configure")
        self.post_configure_scene(job, worker)
        export_content = self.get_export_content()

        worker.set_progress(90, 100, "Save")
        if export_content:
            utils.export_scene(
                self.file.path(),
                export_content
            )
        else:
            if not self.export_all_when_no_content():
                utils.cmds.file(new=True, force=True)
            utils.save_scene(self.file.path())

        if job.do_publish.get():
            worker.set_progress(95, 100, "Publish")
            try:
                message = job.publish_message.get()
            except AttributeError:
                message = ""
            if not message:
                message = "Initialize Product From {}:{}".format(main_source, main_source.get_valid_versions())
            self.file.do_publish(message, job.do_validate.get())
            self.file.touch()

    def export_set_name(self):
        """
        Implement this by returning the name of a set you want the content to be exported
        If None is returned, will export the whole scene
        :return: Name of the set
        :rtype: str or None
        """
        return None


class MayaGeoActor(MayaActor):
    TYPENAME = 'ActorGEO'

    @classmethod
    def type_name(cls):
        return "Maya GEO Actor"

    def pre_configure_scene(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        from smks_studio.flow.common.dcc_scripts.maya.generate_alembic import unlockChildrenOf, unlock_assets_from_list

        super(MayaGeoActor, self).pre_configure_scene(job, worker)

        meshes = utils.filter_set_content(get_bksn_name(self._asset.name()))
        unlock_assets_from_list(meshes)
        unlockChildrenOf("ALL", ["msh_specu"])

        to_keep = set()
        for mesh in cmds.ls(meshes, transforms=True):
            to_keep.update(cmds.parent(mesh, world=True))

        for o in list(to_keep):
            to_keep.update(utils.get_relatives(o))

        utils.delete_all_leaves(to_keep=to_keep)
        utils.clean_unsed_transforms(to_keep=to_keep)


class MayaAssemblyActor(MayaActor):
    TYPENAME = 'ActorAssembly'

    @classmethod
    def type_name(cls):
        return "Maya Assembly"

    def pre_make_product(self):
        from .rig import RigTask, MayaAlembicBaked
        rig_task = self._asset.get_task_of_type(RigTask)

        if rig_task is None:
            return

        product = rig_task.get_product_of_type(MayaAlembicBaked)
        if product:
            self._task.inputs.add_input_from_product(product)

    def build(self, job, worker):
        import maya.cmds as cmds
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
        from .rig import MayaAlembicBaked

        super(MayaProduct, self).build(job, worker)
        job.set_progress(0, 100, "Initialize")
        self.pre_configure_scene(job, worker)

        cmds.loadPlugin('sceneAssembly.mll')
        assembly = cmds.assembly(type="assemblyDefinition", name="%s_Assembly" % self._asset.name())
        cmds.assembly(assembly, edit=True, createRepresentation='Locator', repName="Locator")
        products = self._products.mapped_items()
        products += [input.product.get() for input in self._task.inputs.mapped_items()
                     if isinstance(input, ProductRefInput)]

        for product in products:
            if isinstance(product, MayaGeoActor):
                cmds.assembly(assembly, edit=True, createRepresentation='Scene',
                              repName=product.name(), input=product.get_direct_read_path())
                cmds.assembly(assembly, edit=True, repLabel=product.name(),
                              newRepLabel='Layout')
            elif isinstance(product, MayaAlembicBaked):
                cmds.assembly(assembly, edit=True, createRepresentation='Cache',
                              repName=product.name(), repLabel="GPU",
                              input=product.get_direct_read_path())
                cmds.assembly(assembly, edit=True, repLabel=product.name(),
                              newRepLabel='GPU')

        self.save_and_publish(worker, job)


class ActorsChoices(flow.values.MultiChoiceValue):

    def __init__(self, parent, name):
        from .rig import MayaLayoutActor, MayaAnimActor, MayaGPUActor, MayaGPUCacheActor
        from .shading import MayaRenderActor

        super(ActorsChoices, self).__init__(parent, name)
        self.choices_dict = OrderedDict([
            (MayaAnimActor.type_name(), MayaAnimActor),
            (MayaLayoutActor.type_name(), MayaLayoutActor),
            (MayaGPUCacheActor.type_name(), MayaGPUCacheActor),
            (MayaGPUActor.type_name(), MayaGPUActor),
            (MayaAssemblyActor.type_name(), MayaAssemblyActor)
        ])

        render_settings = self.root().project().settings.rendering

        self.choices_dict.update({MayaRenderActor.type_name(): MayaRenderActor})

    def choices(self):

        return list(self.choices_dict.keys())

    def get_actors_type(self):
        return [self.choices_dict[key] for key in self.get()]

    def get_available_types(self):
        return list(self.choices_dict.values())


class AddActorsAction(SmksAction):
    ICON = "actor"

    _task = flow.Parent()

    actors = flow.Param([], ActorsChoices)

    DEFAULT_MESSAGE = "Add Actors:"
    OK = "Add"

    def __init__(self, parent, name):
        super(AddActorsAction, self).__init__(parent, name)
        self._thread = None

    def run(self, button):
        if button is self.CANCEL:
            return
        self._task.add_actors(self.actors.get_actors_type(), build=True)


class ExistingActorsChoices(flow.values.MultiChoiceValue):
    """
    Actor types choices, use the existing outputs as list of choices
    Set a default value to None to get all actors as default
    """

    STRICT_CHOICES = False
    _task = flow.Parent(2)

    def __init__(self, parent, name):
        super(ExistingActorsChoices, self).__init__(parent, name)

    def choices(self):
        choices = self._task.outputs.mapped_names()
        self.set_default_value(choices)
        if choices and super(ExistingActorsChoices, self).get() is None:
            self.set(choices)
        return choices

    def get(self):
        return super(ExistingActorsChoices, self).get() or []

    def get_actors(self):
        """
        :rtype: list[MayaActor]
        """
        return [self._task.outputs.get_mapped(name) for name in self.get()]


class GenerateActorsAction(SmksAction):
    """
    Submit several Actors generations.

    Select which actors to generate.
    """

    ICON = "actor"

    _task = flow.Parent()

    actors = flow.Param(None, ExistingActorsChoices)  # type: ExistingActorsChoices
    force = flow.BoolParam(True)

    DEFAULT_MESSAGE = "Build Actors:"
    OK = "Build"

    def __init__(self, parent, name):
        super(GenerateActorsAction, self).__init__(parent, name)
        self._thread = None

    def process(self, actors, force):
        import time

        logger = logging.getLogger("kabaret.smks_studio.actors")
        for actor in actors:
            time.sleep(1)
            if not self._thread:
                break
            try:
                actor.generate(do_publish=True, do_validate=True, force=force).wait(2)
            except RuntimeError as e:
                logger.error("Cannot Generate {}:{}".format(actor.name(), e))

    def run(self, button):
        import threading
        if button is self.CANCEL:
            return
        if self._thread:
            thread = self._thread
            self._thread = None
            thread.join()
        self._thread = threading.Thread(target=self.process, args=[
            self.actors.get_actors(), self.force.get()
        ])
        self._thread.start()


class ActorInputs(AssetInputs):

    def reference_actor(self, actor):
        ipt_name = actor.name()
        if self.has_mapped_name(ipt_name):
            ref = self.get_mapped(ipt_name)
        else:
            ref = self.add(actor.name(), ProductRefInput)
        ref.product.set(actor)
        return ref

    def columns(self):
        return ["Name", "Type", "Task", "Summary", "Date"]

    def _fill_row_cells(self, row, item):
        from smks_studio.utils.file import file_modification_date
        import datetime
        actor = item.product.get()
        row["Name"] = item.name()
        file = item.get_file()
        date = 0
        if file:
            date = file.last_modification.get()
        else:
            date = file_modification_date(item.path())

        row["Type"] = actor.type_name()
        row["Task"] = actor.get_task().TYPENAME
        row["Summary"] = actor.summary()

        if date:
            row["Date"] = datetime.datetime.fromtimestamp(date).strftime('%Y/%m/%d %Hh%M')
        else:
            row["Date"] = "?"


class ActorSanityCheckJob(PythonLocalJob):
    _actor = flow.Parent(2)
    show_warnings = flow.Child(ShowWarning)
    show_formatted_log = flow.Child(ShowFormattedLog)

    def run_job(self, worker):
        import time
        from smks_studio.utils.color import VALID_COLOR, WARNING_COLOR

        delta = time.time() - self._actor._last_check.get()
        asset = self._actor._asset

        worker.set_log_filename(self.get_log_filename())
        warnings = self._actor.check_actors()
        self.write_formatted_log(self._jobs.report.path())

        logger = logging.getLogger("kabaret.smks_studio.actors")

        """
        try:
            asset.update_from_prod_tracker()
        except RuntimeError:
            import traceback
            logger.error(traceback.format_exc())
            worker.warning("Cannot update prod tracker ! (See logs for more information)")
            return
        """
        try:
            deliver_task = asset.get_task("Assets_Deliver")
        except flow.MappedNameError:
            logger.debug("No task Assets_Deliver in %s !" % asset.name())
            return

        if warnings:
            if deliver_task and (delta > 60 or 'VALID' in self._actor.last_status.get()):
                deliver_task.add_comment("Sanity Check met some errors !"
                                         "\nPlease check %s" % self._jobs.report.path(),
                                         status="Retake Technique ou Interne")
            self._actor.last_status.set("<h3><font color='%s'>This asset has some errors</font></h3>" % WARNING_COLOR)
        else:
            if deliver_task and (delta > 60 or 'errors' in self._actor.last_status.get()):
                deliver_task.add_comment("Sanity Check has been passed !", status="Approval")
            self._actor.last_status.set("<h3><font color='%s'>VALID</font></h3>" % VALID_COLOR)


class SubmitSanityCheck(RunJobAction):
    _jobs = flow.Parent()

    def _configure_job(self, job, button):
        pass

    def _get_jobs(self, button):
        return self._jobs


class HTMLFile(File):

    def path_extension(self):
        return "html"


class ActorSanityCheckJobs(SingleRunningJobs):
    _actor = flow.Parent()

    submit = flow.Child(SubmitSanityCheck)
    report = flow.Child(HTMLFile)

    @classmethod
    def mapped_type(cls):
        return ActorSanityCheckJob

    def path(self):
        return self._actor.path()

