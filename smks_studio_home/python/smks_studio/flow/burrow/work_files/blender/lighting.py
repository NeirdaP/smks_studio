# """
#  .. codeauthor:: Florentin LUCE <https://gitlab.com/florentinluce>
# """

import os
import logging

from kabaret import flow
from kabaret.flow import MappedNameError
from smks_kabaret.flow import SmksAction, SmksRelative

from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput

from smks_studio.flow.burrow.work_files.blender import BlenderWork
from smks_studio.flow.common.action.blender import BlenderContext
from smks_studio.flow.burrow.work_files.blender.muster import SubmitBlenderRenderMirror, ConfoAnimContextMusterGroup, \
    ConfoAnimMusterGroup, LightingContextMusterGroup, LightingMusterGroup
from smks_studio.flow.burrow.project.asset.actors import BlenderActorRenderHI, BlenderActorRenderMD,\
    BlenderActorRenderLO, BlenderActorRenderProxy, BlenderActor, SceneDescriptionActor

from smks_studio.flow.burrow.products.scene_description import SceneDescriptionJson
from smks_studio.flow.burrow.products.scene_description.blender import BlenderSceneDescription
from smks_studio.flow.burrow.products.maya.baked import MayaActorLayoutBaked, MayaActorAnimBaked, CameraBaked
from smks_studio.flow.burrow.products.maya.attributes_json import ActorsAttributesJsonProduct, \
    CameraDistanceJsonProduct, CameraAttributesJsonProduct
from smks_studio.flow.burrow.work_files.blender.cache import FXCacheWork
from smks_studio.flow.burrow.products.blender.attributes_json import BlenderActorsAttributesJsonProduct


class ExcludeAsset(flow.Action):

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.blender import utils
        utils.exclude_selected_assets()


class SelectAsset(flow.Action):

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.blender import utils
        utils.select_all_asset_objects_from_selection()

    def needs_dialog(self):
        return False


class UpdateInputsAction(SmksAction):
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    DEFAULT_MESSAGE = "Import asset that are not in the scene and update all assets"
    # selected_assets = flow.BoolParam(False)
    # only_missing = flow.BoolParam(True)
    # extra_attributes = flow.BoolParam(False)
    # camera = flow.BoolParam(False)
    # apply_set_dress = flow.BoolParam(False)
    # alembic = flow.BoolParam(False)

    def needs_dialog(self):
        return True

    def run(self, button):

        if button == self.CANCEL:
            return

        logger = logging.getLogger("kabaret.smks_studio.blender")

        self._work.update(only_missing=True,
                          extra_attributes=True,
                          camera=True,
                          scene_description=False,
                          selected_assets=False,
                          alembic=False)

        logger.info("Update Ended")


class SynchronizeCasting(flow.Action):
    _work = flow.Parent(2)

    def needs_dialog(self):
        return False

    def get_objects(self):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils

        assets_collections = [c for c in utils.find_collections("*:MODEL.*") if not c.library]
        assets_instances_col = [obj for obj in bpy.data.objects if obj.is_instancer and ":MODEL" in obj.name]

        return assets_collections + assets_instances_col

    def run(self, button):
        from bpy.types import Collection
        from smks_studio.flow.common.dcc_scripts.blender import utils
        shot = self._work._shot
        assets_collections = self.get_objects()

        existing = set(shot.casting.mapped_names())
        added = []
        removed = []

        logger = logging.getLogger("kabaret.smks_studio.blender")

        for asset_col in assets_collections:

            namespace = asset_col.get("reference_id")
            if not namespace:
                asset_name = asset_col.name.split('_', 1)[-1].split(':')[0]
                id = int(asset_col.name.rsplit('.', 1)[-1])
                namespace = "%s_id%d" % (asset_name, id)

            asset_name = namespace.split("_id")[0]
            id = int(namespace.split("_id")[-1])

            casted = shot.casting.find(asset_name, id)

            if not casted:
                try:
                    sub_asset = self.root().project().assets.get_mapped(asset_name)
                except Exception as e:
                    print(e)
                else:
                    print("Not Found, add %s" % sub_asset)
                    shot.casting.add(sub_asset, id,
                                          origin="Synchro Casting of %s" % self._work.file.path_basename())
                    added.append(dict(asset=sub_asset, cast_id=id))

            if casted:
                print("Found %s" % casted.reference_id.get())
                if isinstance(asset_col, Collection) and utils.find_layer_collection(asset_col.name).exclude:
                    continue
                elif casted.name() in existing:
                    existing.remove(casted.name())

        for name in existing:
            print("Remove %s" % name)
            removed.append(name)
            shot.casting.remove(name)

        if removed:
            shot.casting.notify_modification(removed, 'remove')
        if added:
            shot.casting.notify_modification(added, 'add')
        self._work._task.inputs.update_from_casting()

        logger.info("Synchronize Ended")
        print("\nSynchronize Ended\n\n")


class UpdateAlembicAction(flow.Action):
    """
    This action change the alembic's version from the VALID to the last one
    to update it properly.
    It add to the "save_pre" handler event a function that change again the alembic's version to the VALID one.
    """

    def __init__(self, parent, name):
        super(UpdateAlembicAction, self).__init__(parent, name)
        self.list_changed_elements = []

    def get_back_changed_alembic_to_valid(self, scene, variables):
        from smks_studio.flow.common.dcc_scripts.blender.alembic import set_back_alembic_to_valid

        set_back_alembic_to_valid(self.list_changed_elements)

    def run(self, button):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender.alembic import forced_update_alembic

        self.list_changed_elements.append(forced_update_alembic(bpy.context.object))
        if self.get_back_changed_alembic_to_valid not in bpy.app.handlers.save_pre:
            bpy.app.handlers.save_pre.append(self.get_back_changed_alembic_to_valid)

    def needs_dialog(self):
        return False


class ExcludeFromViewLayerAction(flow.Action):

    master = flow.BoolParam(True)
    fx = flow.BoolParam(True)
    glass = flow.BoolParam(True)
    holo = flow.BoolParam(True)

    def needs_dialog(self):
        return True

    def run(self, button):
        layers = []
        layers_name = ["Master", "FX", "Glass", "Holo"]
        for layer, layer_name in zip((self.master, self.fx, self.glass, self.holo), layers_name):
            if layer.get():
                layers.append(layer_name)
        from smks_studio.flow.common.dcc_scripts.blender import utils
        utils.exclude_from_view_layers(layers)


class UpdateViewLayersAction(flow.Action):
    _work = flow.Parent(3)

    def needs_dialog(self):
        return False

    def run(self, button):
        logger = logging.getLogger("kabaret.smks_studio.blender")
        self._work.create_view_layers()
        logger.info("Update Ended")


class CorrectSmokeAction(flow.Action):
    """
    This action set good parameters to the Smoke, delete drivers that are linked and baked the animation if the option
    is selected.
    """
    velocity_normal = flow.FloatParam(0.02)
    object_velocity = flow.FloatParam(0)
    number_emission = flow.IntParam(8000)
    lifetime = flow.FloatParam(71.8)
    object_aligned_X = flow.FloatParam(0)
    object_aligned_Y = flow.FloatParam(0)
    object_aligned_Z = flow.FloatParam(30)

    randomize = flow.FloatParam(5.690).ui(tooltip="Set the random factor parameter")  # Parameter see on Gontran's scene
    scale_particle_size = flow.FloatParam(0.869)
    # multiply_number = flow.FloatParam(70).ui(tooltip="Set number to (start_frame*end_frame)*multiply_number")
    bake_animation = flow.BoolParam(False).ui(tooltip="Check the first and latest frame of any emission and bake the animation")

    def run(self, button):
        import bpy
        from math import ceil

        frame_start_emission_min = None
        frame_end_emission_max = None

        #Check all the smoke in the scene
        for collection in bpy.data.collections:
            # Check if Smoke in the collection name
            if "Smoke" in collection.name:
                print(collection.name)
                for obj in collection.all_objects:
                    # Get the emitter MSH
                    if "Emitter" in obj.name:
                        print(obj.name)
                        settings = obj.particle_systems['ParticleSettings'].settings

                        # Set de maximum and the minimum frame of emission
                        emission_frame_end = settings.frame_end
                        emission_frame_start = settings.frame_start

                        if frame_end_emission_max != None:
                            if emission_frame_end > frame_end_emission_max:
                                frame_end_emission_max = emission_frame_end
                        else:
                            frame_end_emission_max = emission_frame_end

                        if frame_start_emission_min != None:
                            if emission_frame_start < frame_start_emission_min:
                                frame_start_emission_min = emission_frame_start
                        else:
                            frame_start_emission_min = emission_frame_start

                        # Remove all the driver
                        settings.driver_remove("lifetime")
                        settings.driver_remove("normal_factor")
                        settings.driver_remove("object_align_factor")
                        settings.driver_remove("particle_size")
                        settings.driver_remove("normal_factor")

                        # Set the settings correctly
                        # Velocity > Normal
                                # Force to cast because the normal_factor want a float not a FloatType
                        settings.normal_factor = self.velocity_normal.get()
                        # Velocity > Object Aligned X,Y,Z
                        settings.object_align_factor[0] = self.object_aligned_X.get()
                        settings.object_align_factor[1] = self.object_aligned_Y.get()
                        settings.object_align_factor[2] = self.object_aligned_Z.get()
                        # Velocity > Randomize
                        settings.factor_random = self.randomize.get()
                        # Velocity > Objet Velocity
                        settings.object_factor = self.object_velocity.get()
                        # Render > Scale
                        settings.particle_size = self.scale_particle_size.get()

                        # Emission > Number
                        #settings.count = (emission_frame_end - emission_frame_start) * self.multiply_number
                        settings.count = self.number_emission.get()

                        #settings.lifetime = (emission_frame_end - emission_frame_start)
                        settings.lifetime = self.lifetime.get()

                        # Emission > Frame Start
                        # settings.frame_start = settings.frame_start - ceil(settings.lifetime)

        # Option for baking the animation of the smoke
        if self.bake_animation.get():
            # Bake animation
            bpy.context.scene.render.simplify_subdivision = 0

            # Take de minimum and maximum end
            # Make sure emission start and end frame are not null
            if not (frame_start_emission_min or frame_end_emission_max):
                frame_start_emission_min = bpy.context.scene.frame_start
                frame_end_emission_max = bpy.context.scene.frame_end

            print("Bake the animation from ", str(int(frame_start_emission_min)), " to ", str(int(frame_end_emission_max)) )
            bpy.ops.nla.bake(frame_start=frame_start_emission_min, frame_end=frame_end_emission_max, visual_keying=True, clear_constraints=True, clear_parents=True, bake_types={'OBJECT'})


class CreateCtrlForAnimLight(flow.Action):

    def create_rig_add(self):
        import bpy
        """
        Create c_rigAdd named empty, and add it to ASSETS collection.
        """
        if bpy.context.scene.objects.get('rigAdd'):
            bpy.data.objects['rigAdd'].select_set(True)
            bpy.context.view_layer.objects.active = bpy.data.objects['rigAdd']
        else:
            empty = bpy.ops.object.empty_add()
            bpy.context.selected_objects[0].name = "rigAdd"

        obj = bpy.context.active_object
        bpy.ops.collection.objects_remove_all()
        bpy.data.collections['ASSETS'].objects.link(obj)

        return obj

    def connect_attributes(self, driven_obj, driver_obj, attribute):
        import bpy
        drv = driven_obj.driver_add('["%s"]' % attribute, -1)
        if len(drv.driver.variables) > 0:
            var = drv.driver.variables[0]
        else:
            var = drv.driver.variables.new()

        drv.driver.expression = 'var'
        var.targets[0].id = driver_obj
        var.targets[0].data_path = '["%s"]' % attribute

    def run(self, button):
        import bpy
        obj = self.create_rig_add()

        material_list = ['ArchiNeons', 'ArchiNeonsEmissif', 'Nebulous_EmmissifNoLight']
        attributes_list = ['Switch_Colo', 'Switch_OnOff']

        for material in bpy.data.materials:
            if not any(str(mat) in str(material.name) for mat in material_list):
                continue

            material_attributes = material.keys()

            for attr in attributes_list:
                obj[attr] = 1
                drv = self.connect_attributes(material, obj, attr)


class RemoveEmptyViewLayersAction(flow.Action):
    _work = flow.Parent(3)

    def needs_dialog(self):
        return False

    def run(self, button):
        import bpy

        view_layers = bpy.context.scene.view_layers
        collections = bpy.data.collections

        for view_layer in view_layers:
            if view_layer.name == "All":
                continue

            col = collections.get(view_layer.name)
            if not col:
                view_layers.remove(view_layer)
            elif not col.all_objects:
                view_layers.remove(view_layer)
                collections.remove(col)


class SelectionToViewLayerAction(flow.Action):
    _work = flow.Parent(3)

    def get_target_collection(self):
        raise NotImplementedError()

    def needs_dialog(self):
        return False

    def run(self, button):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender.lighting import create_view_layer

        create_view_layer(self.get_target_collection())
        root_col = blender_utils.create_collection(self._work.view_layers_collection_name(), suffix=False)

        for obj in bpy.context.selected_objects:
            target_col = blender_utils.create_collection(self.get_target_collection(), suffix=False, parent=root_col)

            for col in obj.users_collection:
                if col.name in [view_layer.name for view_layer in bpy.context.scene.view_layers]:
                    col.objects.unlink(obj)

            target_col.objects.link(obj)


class SelectionToMaster(SelectionToViewLayerAction):
    def get_target_collection(self):
        return "Master"


class SelectionToGlass(SelectionToViewLayerAction):
    def get_target_collection(self):
        return "Glass"


class SelectionToHolo(SelectionToViewLayerAction):
    def get_target_collection(self):
        return "Holo"


class SelectionToCustom(SelectionToViewLayerAction):
    _group = flow.Parent(1)

    def get_target_collection(self):
        return self._group.custom_name.get()


class ViewLayerManager(flow.Object):
    with flow.group("View Layer Manager"):
        update_view_layers = flow.Child(UpdateViewLayersAction)  # type: UpdateViewLayersAction
        remove_empty = flow.Child(RemoveEmptyViewLayersAction)  # type: RemoveEmptyViewLayersAction
        exclude_from_view_layer = flow.Child(ExcludeFromViewLayerAction)  # type: ExcludeFromViewLayerAction
    with flow.group("Selection to"):
        master = flow.Child(SelectionToMaster)  # type: SelectionToMaster
        glass = flow.Child(SelectionToGlass)  # type: SelectionToGlass
        holo = flow.Child(SelectionToHolo)  # type: SelectionToHolo
    with flow.group("Selection to custom"):
        custom_name = flow.Param("")
        custom = flow.Child(SelectionToCustom)  # type: SelectionToCustom


class SwitchActorAction(flow.Action):
    _group = flow.Parent()
    _work = flow.Parent(3)

    def get_actor_resolution(self):
        raise NotImplementedError()

    def needs_dialog(self):
        return False

    def run(self, button):

        import bpy
        from smks_studio.flow.common.dcc_scripts.blender.utils import replace_linked_collection

        actor_choose = self.get_actor_resolution()

        if self._work.selected_asset.get():
            objects = bpy.context.selected_objects
        else:
            objects = bpy.data.objects

        asset_collections = set()
        for obj in objects:
            asset_collections.update(obj.users_collection)

        for collection in asset_collections:
            if not "reference_id" in collection.keys():
                continue

            input = self._work._task.inputs.get_mapped(collection["reference_id"])
            input.actor.set(actor_choose)
            new_filepath = input.actor.get_actor().get_direct_read_path()
            replace_linked_collection(collection.all_objects, new_filepath)

            collection["actor_resolution"] = actor_choose


class SwitchToActorHigh(SwitchActorAction):
    def get_actor_resolution(self):
        return BlenderActorRenderHI.type_name()


class SwitchToActorMid(SwitchActorAction):
    def get_actor_resolution(self):
        return BlenderActorRenderMD.type_name()


class SwitchToActorLow(SwitchActorAction):
    def get_actor_resolution(self):
        return BlenderActorRenderLO.type_name()


class SwitchToActorProxy(SwitchActorAction):
    def get_actor_resolution(self):
        return BlenderActorRenderProxy.type_name()


class ImportFxAction(SmksAction):
    """
    This action imports all found FX (only .vdb within sub-directories/ .abc within the root) in the valid cache folder
    of the 'read-only' server.
    """

    _shot = flow.Parent(6)

    DEFAULT_MESSAGE = "Import .vdb and .abc from valid cache folder"

    def import_all_fx(self):

        from smks_studio.flow.burrow.project.shot.fx import FXTask
        from smks_studio.flow.common.dcc_scripts.blender.utils import find_collection, select_collection
        from smks_studio.flow.common.dcc_scripts.blender.alembic import create_cache_file
        import bpy

        fx_task = self._shot.get_task_of_type(FXTask)
        fx_work = fx_task.get_default_work()
        root = fx_work.cache.get_valid_read_path()

        bpy.ops.outliner.orphans_purge()

        # Create collection FX
        if not find_collection("FX"):
            fx_collection = bpy.data.collections.new("FX")
            bpy.context.scene.collection.children.link(fx_collection)

        # Select FX collection
        select_collection("FX")

        for object in os.listdir(root):
            object_path = os.path.normpath(os.path.join(root, object))  # Blender needs normpath for reading
            if os.path.isdir(object_path):
                for file in os.listdir(object_path):
                    # Import the first vdb found
                    if not os.path.splitext(file)[1] == ".vdb":
                        continue
                    filepath = os.path.join(object_path, file)

                    bpy.ops.object.volume_import(filepath=filepath, directory=object_path,
                                                 relative_path=False, align='WORLD', location=(0, 0, 0),
                                                 scale=(1, 1, 1), rotation=(0, 0, 0))
                    bpy.context.selected_objects[0].data.is_sequence = True
                    bpy.context.selected_objects[0].data.frame_duration = len(
                        os.listdir(object_path))  # Not important if there are too much frame
                    break

            else:
                extension = os.path.splitext(object_path)[1]
                if not extension == ".abc":
                    logging.getLogger("kabaret.smks_studio.blender").info(
                        "{} object not imported because '{}' not supported".format(object_path, extension))
                    continue
                bpy.ops.wm.alembic_import(filepath=object_path, as_background_job=False)

                split_name = os.path.splitext(object)
                bpy.context.object.name = split_name[0]
                bpy.context.object.data.name = split_name[0]

    def run(self, button):
        import threading

        if button == self.CANCEL:
            return

        threading.Thread(target=self.import_all_fx()).start()


class ShowActorsManager(flow.Object):

    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    with flow.group("Switch actor"):
        # from_camera_distance = flow.Child(UpdateActorFromCamera)  # type: UpdateActorFromCamera
        selected_asset = flow.BoolParam(True)
        switch_to_high = flow.Child(SwitchToActorHigh)  # type: SwitchToActorHigh
        switch_to_mid = flow.Child(SwitchToActorMid)  # type: SwitchToActorMid
        switch_to_low = flow.Child(SwitchToActorLow)  # type: SwitchToActorLow
        switch_to_proxy = flow.Child(SwitchToActorProxy)  # type: SwitchToActorProxy


class ConstraintsObjectAction(SmksAction):
    """
    Action which creates a duplication of the selected object and set to edit mode automatically.
    And then create an empty that are constraint to the select vertices. This is useful when the
    selected object have some Transform Cache constraint or Mesh Sequence Cache modifier because it
    permit to select vertices in an easier way.
    """

    FIRST_STEP, SECOND_STEP = "1.Select Mode", "2.Apply Constraint"

    main_info = flow.StringParam("Select an object and press 'Select Mode' then ").ui(editor="label")
    main_info2 = flow.StringParam("select 1 or 3 points and press 'Apply Constraint' "
                                  "to create the Empty").ui(editor="label")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.FIRST_STEP, self.SECOND_STEP, self.CANCEL]

    @staticmethod
    def select_mode():
        import bpy
        logger = logging.getLogger("kabaret.smks_studio.blender")
        original_obj = bpy.context.object

        if not original_obj.type == 'MESH':
            logger.warning("Selected object isn't a mesh")
            return
        if bpy.context.mode == 'EDIT_MESH':
            logger.warning("You are already in Edit mode, please select a mesh in object mode")
            return
        bpy.ops.object.duplicate_move()
        duplicate_obj = bpy.context.object
        duplicate_obj['original_name'] = original_obj.name

        # Blender will crash if it haven't a constraint or mesh sequence cache to apply (Blender 3.0.0)
        # See https://developer.blender.org/T96032 for more info => Will be resolve for futur Blender versions
        try:
            bpy.context.object.modifiers['MeshSequenceCache']
        except KeyError:
            pass
        else:
            bpy.ops.object.modifier_apply(modifier="MeshSequenceCache")

        try:
            bpy.context.object.constraints['Transform Cache']
        except KeyError:
            pass
        else:
            bpy.ops.constraint.apply(constraint="Transform Cache")
        bpy.ops.object.mode_set(mode='EDIT')

    def create_empty(self, parent_mesh_name, offset_position=(0, 0, 0)):
        """
        Create empty named : Empty_[Original_Mesh_Name]  and its custom properties.
        :param offset_position:
        :param (str) parent_mesh_name: Name of the parent mesh
        :return: Name of the empty
        :rtype: (str)
        """
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender.utils import find_object_unique_name

        bpy.ops.object.empty_add(type='PLAIN_AXES', align='WORLD', location=offset_position,
                                 rotation=(0, 0, 0))

        empty = bpy.context.object

        # Scale cannot be create with scale : https://developer.blender.org/T93288 ,it will be change in Blender 3.1
        empty.scale = (0.1, 0.1, 0.1)

        base_name = 'Empty_{}'.format(parent_mesh_name)
        empty_name = find_object_unique_name(base_name, add_first_increment=True)

        empty.name = empty_name
        empty["parent_mesh"] = parent_mesh_name
        return empty_name

    def apply_constraint(self):
        import bpy
        import bmesh
        from smks_studio.flow.common.dcc_scripts.blender.utils import select_vertices, compute_vectors_mean
        logger = logging.getLogger("kabaret.smks_studio.blender")

        bpy.ops.object.mode_set(mode='OBJECT')
        selected_vertices = set()

        for vertex in bpy.context.object.data.vertices:
            if vertex.select:
                selected_vertices.add(vertex)

        if not (len(selected_vertices) == 1 or len(selected_vertices) == 3):
            logger.warning("Number of vertices must be 1 or 3")
            bpy.ops.object.mode_set(mode='EDIT')
            return

        original_name = bpy.context.object['original_name']
        bpy.ops.object.delete()

        bpy.context.view_layer.objects.active = bpy.data.objects[original_name]
        selected_index_vertices = select_vertices(bpy.context.object.data, selected_vertices)

        vertices_position = [vertex.co for vertex in bpy.context.object.data.vertices
                             if vertex.index in selected_index_vertices]

        mean_vector_position = compute_vectors_mean(vertices_position)

        self.create_empty(original_name, offset_position=mean_vector_position)  # Empty is now selected

        bpy.context.view_layer.objects.active = bpy.data.objects[original_name]

        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.object.vertex_parent_set()  # Empty is already selected and the mesh is active
        bpy.ops.object.mode_set(mode='OBJECT')

    def run(self, button):
        if button == self.CANCEL:
            return
        elif button == self.FIRST_STEP:
            self.select_mode()
            return self.get_result(close=False)
        elif button == self.SECOND_STEP:
            self.apply_constraint()
            return self.get_result(close=False)


class LockAssetForExport(SmksAction):

    OK_BTN, DEL_BTN, CANCEL_BTN = "Set", "Remove", "Cancel"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        # Create list
        self.message.set('Add or Remove Custom Property "Lock"')
        button = [self.OK_BTN, self.DEL_BTN, self.CANCEL_BTN]
        return button

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.blender.utils import get_root_from_reference
        from smks_studio.flow.common.dcc_scripts.blender import utils
        import logging

        logger = logging.getLogger("kabaret.smks_studio.blender")

        asset_obj_lists = set()

        if not utils.selected_objects():
            logger.warning("You don't have selected object")
        else:
            for obj in utils.selected_objects():
                asset_col = next(col for col in utils.get_collections_hierarchy(obj) if col.get("reference_id"))
                asset_obj_lists.add(asset_col)

                if button == 'Cancel':
                    return

                for asset_obj in asset_obj_lists:
                    namespace = asset_obj.get('reference_id')
                    root_name = get_root_from_reference(namespace)
                    if button == 'Set':
                        root_name['lock_asset'] = True
                    elif button == 'Remove':
                        del root_name['lock_asset']
            logger.info("Update Custom property Ended")


class FixCanopyDamaged(flow.Action):

    ALL_BTN, SELECTION_BTN, CANCEL_BTN = "All", "Selection", "Cancel"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        # Create list
        self.message.set('Add Weight Normal Modifier in "*MSH_BrkGlass*"')
        button = [self.ALL_BTN, self.SELECTION_BTN, self.CANCEL_BTN]
        return button

    def run(self, button):
        import bpy
        import logging
        logger = logging.getLogger("kabaret.smks_studio.blender")

        if button == self.ALL_BTN:
            for obj in bpy.context.scene.objects:
                if 'PR_Nebulous_Canopy_Shards:Shard' in obj.name:
                    if not any([m for m in obj.modifiers if m.type == 'WEIGHTED_NORMAL']):
                        print('WEIGHTED_NORMAL : ' + str(obj.name))
                        obj.modifiers.new(name='FixDamage', type='WEIGHTED_NORMAL')
            logger.info("End of process for all 'PR_Nebulous_Canopy_Shards:Shard' in the scene")

        elif button == self.SELECTION_BTN:
            for obj in bpy.context.selected_objects:
                if not any([m for m in obj.modifiers if m.type == 'WEIGHTED_NORMAL']):
                    print('WEIGHTED_NORMAL : ' + str(obj.name))
                    obj.modifiers.new(name='FixDamage', type='WEIGHTED_NORMAL')
            logger.info("End of process")

        elif button == self.CANCEL_BTN:
            return


class AddDisplacement(flow.Action):
    ALL_BTN, SELECTION_BTN, CANCEL_BTN = "All-LB_Nebulous_Hall_Archi", "Selection-LB_Nebulous_Hall_Archi", "Cancel"

    def needs_dialog(self):
        return True

    def get_buttons(self):
        button = [self.ALL_BTN, self.SELECTION_BTN, self.CANCEL_BTN]
        return button

    def add_displace_modifier(self, obj, strength):
        if not any([m for m in obj.modifiers if m.type == 'DISPLACE']):
            obj.modifiers.new(name='FixDisplacement', type='DISPLACE')
            obj.modifiers["FixDisplacement"].strength = strength

    def run(self, button):
        import bpy
        import logging
        logger = logging.getLogger("kabaret.smks_studio.blender")
        logger.info("Begin the process")

        if button == self.ALL_BTN:
            for obj in bpy.context.scene.objects:
                if 'LB_Nebulous_Hall_Archi' in obj.name:
                    if 'MSH_FloorBlueDecals.001' in obj.name:
                        self.add_displace_modifier(obj, 0.006)
                    elif 'MSH_WhiteBlueDecals.001' in obj.name:
                        self.add_displace_modifier(obj, 0.008)
                    elif 'MSH_YellowDecals.001' in obj.name:
                        self.add_displace_modifier(obj, 0.010)

        elif button == self.SELECTION_BTN:
            for obj in bpy.context.selected_objects:
                if 'LB_Nebulous_Hall_Archi' in obj.name:
                    self.add_displace_modifier(obj, 0.006)
                elif 'MSH_WhiteBlueDecals.001' in obj.name:
                    self.add_displace_modifier(obj, 0.008)
                elif 'MSH_YellowDecals.001' in obj.name:
                    self.add_displace_modifier(obj, 0.010)

        elif button == self.CANCEL_BTN:
            return

        logger.info("End of process")


class RenderSettingJsonExport(flow.Action):

    EXPORT_JSON_RENDER_SETTINGS, IMPORT_JSON_RENDER_SETTINGS, CANCEL = "Copy", "Import", "Cancel"
    i = []

    path_destination = flow.Param(r"C:\my_render_settings.json")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        button = [self.EXPORT_JSON_RENDER_SETTINGS, self.IMPORT_JSON_RENDER_SETTINGS, self.CANCEL]
        return button

    def export_render_setting(self):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils

        scene = bpy.context.scene
        scn_render = bpy.context.scene.render
        settings_render = inspect.getmembers(scn_render, lambda option_render: not (inspect.isroutine(option_render))) # get the current scene for RENDER settings
        native_types = {int, str, float, bool}

        settings = dict(
            scene=dict(),
            render=dict(),
            layers=dict()
        )



        # Writing Json File
        setting = dict()
        setting["output"] = new_setting_output
        setting["render"] = new_setting_render
        with open(self.path_destination.get(), 'w', encoding='utf-8') as f:
            json.dump(setting, f, ensure_ascii=False, indent=4)

    def import_render_setting(self):
        import json
        import bpy
        with open(self.path_destination.get()) as f:
            data = json.load(f)

        for section, value in data['output'].items():
            setattr(bpy.context.scene, section, value)

        for section, value in data['render'].items():
            setattr(bpy.context.scene.render, section, value)

    def run(self, button):
        if button == self.EXPORT_JSON_RENDER_SETTINGS:
            self.export_render_setting()
        elif button == self.IMPORT_JSON_RENDER_SETTINGS:
            self.import_render_setting()
        elif button == self.CANCEL:
            return


class RenderLayersIOAction(SmksAction):

    DEFAULT_MESSAGE = "Export or Import layers from project settings\n" \
                      "It checks all FileOutput nodes from the compositing or" \
                      "create them\n" \
                      "Layers file:{}"
    EXPORT, IMPORT = "Export Layers", "Import Layers"

    def get_buttons(self):
        render_layers = self.root().project().common_resources.render_layers
        self.message.set(self.DEFAULT_MESSAGE.format(render_layers.path()))
        return [self.CANCEL, self.EXPORT, self.IMPORT]

    def export_layers(self):
        import json
        from smks_studio.flow.common.dcc_scripts.blender import utils
        file_outputs = utils.get_file_outputs_as_dict()
        render_layers = self.root().project().common_resources.render_layers
        render_layers.add_to_versioning()
        with open(render_layers.path(), 'w') as layers_file:
            json.dump(file_outputs, layers_file, indent=4)
        render_layers.publish.publish_message.set(
            "Exported from {}".format(utils.get_current_scene_path())
        )
        return self.get_result(next_action=render_layers.publish.oid())

    def import_layers(self):
        import json
        from smks_studio.flow.common.dcc_scripts.blender.utils import set_file_outputs_from_dict
        render_layers = self.root().project().common_resources.render_layers

        with open(render_layers.get_direct_read_path(), 'r') as layers_file:
            file_outputs = json.load(layers_file)

        set_file_outputs_from_dict(file_outputs)

    def run(self, button):
        if button == self.CANCEL:
            return
        if button == self.EXPORT:
            return self.export_layers()
        else:
            return self.import_layers()


class InitSettingsAction(SmksAction):

    _work = flow.Parent(2)

    def run(self, button):
        import logging
        self._work.configure_blender()
        logging.getLogger("kabaret.smks_studio.blender").info("Settings applied !")


class ImportLightingKeyshot(SmksAction):
    """
    Action which get the Keyshot lighting (that can be specify manually)
    """

    _shot = flow.Parent(6)
    _task = flow.Parent(4)

    OK = "Import collection LT from Keyshot"

    main_info = flow.StringParam("Import the collection 'LT' (Lighting) from keyshot").ui(editor="label")

    with flow.group("Search option"):
        info_one = flow.StringParam("Search keyshot with the nomenclature bellow :").ui(editor="label")
        info_two = flow.StringParam("SHOT or SEQ:SHOT or FILM:SEQ:SHOT").ui(editor="label")  # See with Lam if it's correct
        keyshot_name = flow.Param("")

    def needs_dialog(self):
        return True

    @classmethod
    def find_relative_shot(cls, shot, relative_shot_name):
        """
        Search for a shot relatively to a given one using the nomenclature "SHOT_NAME" or "SEQUENCE_NAME:SHOT_NAME" or
        "FILM_NAME:SEQUENCE_NAME:SHOT_NAME".
        e.g: For an original shot in the project RR, in a film called Mission
        :param shot:  Original shot object
        :type shot: smks_studio.flow.burrow.project.shot.Shot
        :param str relative_shot_name:  Relative shot name with the nomenclature above
        :return: The relative shot
        :rtype: `smks_studio.flow.burrow.project.shot.Shot`
        """
        relative_shot_split_name = relative_shot_name.split(":")
        logger = logging.getLogger('kabaret.smks_studio.blender')
        if len(relative_shot_split_name) == 1:  # Search in the current sequence
            try:
                relative_shot = shot._sequence.shots.get_mapped(relative_shot_name)
            except MappedNameError:
                logger.info("{} not found in sequence {}".format(relative_shot_name, shot._sequence.name()))
                return

        elif len(relative_shot_split_name) == 2:  # Search in the current film (e.g: SEQUENCE:SHOT)
            try:
                keyshot_sequence = shot._film.sequences.get_mapped(relative_shot_split_name[0])
            except MappedNameError:
                logger.info("{} sequence not found in film {}".format(relative_shot_split_name[0], shot._film.name()))
                return
            try:
                relative_shot = keyshot_sequence.shots.get_mapped(relative_shot_name.split(":")[1])
            except MappedNameError:
                logger.info("{} not found in sequence {}".format(relative_shot_split_name[1], keyshot_sequence.name()))
                return

        elif len(relative_shot_split_name) == 3:  # Search in the current film (e.g: FILM:SEQUENCE:SHOT)
            try:
                relative_shot_film = shot.root().project().films.get_mapped(relative_shot_split_name[0])
            except MappedNameError:
                logger.info("{} film not found in project {}".format(relative_shot_split_name[0], shot.root().project().name()))
                return
            try:
                relative_shot_sequence = relative_shot_film.sequences.get_mapped(relative_shot_split_name[1])
            except MappedNameError:
                logger.info("{} sequence not found in film {}".format(relative_shot_split_name[1], relative_shot_film.name()))
                return
            try:
                relative_shot = relative_shot_sequence.shots.get_mapped(relative_shot_split_name[2])
            except MappedNameError:
                logger.info("{} not found in sequence {}".format(relative_shot_split_name[2], relative_shot_sequence.name()))
                return

        return relative_shot


    def run(self, button):

        if button == self.CANCEL:
            return

        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        logger = logging.getLogger('kabaret.smks_studio.blender')

        if blender_utils.find_collection("LT"):
            logger.info("Collection LT already exists in your scene. Skip adding LT collection from keyshot {}. ".format(keyshot.name()))
            return

        # If old objects was named similarly, we need to clean orphan for avoiding automatic name increment
        bpy.ops.outliner.orphans_purge()
        keyshot_name = self.keyshot_name.get()
        if not keyshot_name:
            keyshot = self._shot.get_keyshot()
            if keyshot is self._shot:
                logger.info("Please specify a shot name, this shot has no master except himself")
        else:
            keyshot = self.find_relative_shot(self._shot, keyshot_name)
            if keyshot is None:
                return
        try:
            keyshot_task = keyshot.get_task(self._task.name())  # Or hardcode "Lighting"
        except MappedNameError:
            logger.info("{} task not find in keyshot {}-{}-{}".format(
                self._task.name(), keyshot._film.name(), keyshot._sequence.name(), keyshot.name()))
            return

        work = keyshot_task.default_work()
        work_file = work.get_direct_read_path()

        blender_utils.append_blender_objects(work_file, collection_pattern="LT", suffix=False)

class UseFxLocallyAction(SmksAction):
    """
    Action that permit to use FX locally. It will pull all the FX locally and change the path of each of them.
    If the users save the scene, the path will switch to server and switch again locally.
    """

    _context = flow.Parent()
    _work = flow.Parent(2)
    _sequence = flow.Parent(8)
    _shot = flow.Parent(6)

    def changed_fx_to_server_path(self, scene, variables):
        """
        Change all fx stored in fx_changed_list in server mode
        :param scene: *We needed for save_pre and save_post blender API function*
        :param variables: *We needed for save_pre and save_post blender API function*
        """

        for key, value in self._context._fx_changed_list.items():
            if not value[3]:  # Fx already in server mode
                continue
            value[0].filepath = value[1]
            value[3] = False

    def changed_fx_to_local_path(self, scene, variables):
        """
        Change all fx stored in fx_changed_list in local mode
        :param scene: *We needed for save_pre and save_post blender API function*
        :param variables: *We needed for save_pre and save_post blender API function*
        """
        for key, value in self._context._fx_changed_list.items():
            if value[3]:  # Fx already in local mode
                continue
            value[0].filepath = value[2]
            value[3] = True

    def needs_dialog(self):
        # Todo verify update
        return False

    def launch_fx_copy_process(self, fx_write_server_path, fx_destination_path):
        import subprocess
        import smks_studio.utils.python.copy_tree_process as copy_tree_process

        qt_env = os.environ.copy()
        python_path = os.path.join(os.getenv("PYTHONDIR"), "python")

        process = subprocess.Popen([python_path, copy_tree_process.__file__, fx_write_server_path, fx_destination_path],
                                   env=qt_env,
                                   stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE)
        # out, err = process.communicate() # Useful for debug the copy_tree_process
        process.wait()

    def run(self, button):
        import bpy
        from smks_studio.flow.burrow.project.shot.fx import FXTask
        logger = logging.getLogger('kabaret.smks_studio.blender')


        try:
            fx_col = bpy.data.collections['FX']
        except KeyError:
            logger.info("There is no 'FX' collection")
            return

        fx_task = self._shot.get_task_of_type(FXTask)
        fx_work = fx_task.get_default_work()
        fx_write_server_path = fx_work.cache.get_valid_write_path()
        fx_read_server_path = fx_work.cache.get_valid_read_path()
        fx_destination_path = os.path.normpath(r'C:\Local_FX_Lighting\{}\{}\{}'.format(self._shot._film.name(),
                                                                                       self._sequence.name(),
                                                                                       self._shot.name()))

        self.launch_fx_copy_process(fx_write_server_path, fx_destination_path)

        # Switching all path of vdb volumes and abc to local
        for vdb in bpy.data.volumes:
            original_vdb_path = vdb.filepath

            try:
                is_local = self._context._fx_changed_list[vdb.name][3]
            except KeyError:
                vdb.filepath = original_vdb_path.replace(fx_read_server_path, fx_destination_path)
                self._context._fx_changed_list[vdb.name] = [vdb, original_vdb_path, vdb.filepath, True]
            else:
                if is_local:
                    continue
                vdb.filepath = original_vdb_path.replace(fx_read_server_path, fx_destination_path)
                self._context._fx_changed_list[vdb.name] = [vdb, original_vdb_path, vdb.filepath, True]

        for obj in fx_col.all_objects:
            try:
                fx_cache = obj.modifiers["MeshSequenceCache"].cache_file
            except KeyError:  # Probably a VDB, maybe check it to warn a problem
                pass
            else:
                original_abc_path = os.path.normpath(fx_cache.filepath)
                destination_abc_path = original_abc_path.replace(fx_read_server_path, fx_destination_path)

                try:
                    is_local = self._context._fx_changed_list[obj.name][3]
                except KeyError:
                    fx_cache.filepath = destination_abc_path
                    self._context._fx_changed_list[obj.name] = [fx_cache, original_abc_path, destination_abc_path, True]
                else:
                    if is_local:
                        continue
                    fx_cache.filepath = destination_abc_path
                    self._context._fx_changed_list[obj.name] = [fx_cache, original_abc_path, destination_abc_path, True]

        # For switch to server path before saving
        if self.changed_fx_to_server_path not in bpy.app.handlers.save_pre:
            bpy.app.handlers.save_pre.append(self.changed_fx_to_server_path)

        # For switching again to local path after saving
        if self.changed_fx_to_local_path not in bpy.app.handlers.save_post:
            bpy.app.handlers.save_post.append(self.changed_fx_to_local_path)


class LightingContext(BlenderContext):

    _work = flow.Parent()
    _shot = flow.Parent(2)

    update_inputs = flow.Child(UpdateInputsAction)  # type: UpdateInputsAction
    synchro_casting = flow.Child(SynchronizeCasting)  # type: SynchronizeCasting
    view_layer_manager = flow.Child(ViewLayerManager)  # type: ViewLayerManager
    import_lighting_keyshot = flow.Child(ImportLightingKeyshot)  # type: ImportLightingKeyshot

    with flow.group("FX"):
        import_fx = flow.Child(ImportFxAction)  # type: ImportFxAction
        use_fx_locally = flow.Child(UseFxLocallyAction)  # type: UseFxLocallyAction

    with flow.group("Muster"):
        muster = flow.Child(LightingContextMusterGroup)  # type: LightingContextMusterGroup
        submit_muster = flow.Child(SubmitBlenderRenderMirror)  # type: SubmitBlenderRenderMirror

    with flow.group("Utils"):
        switch_actors = flow.Child(ShowActorsManager)  # type: ShowActorsManager
        constraints_objects = flow.Child(ConstraintsObjectAction)  # type: ConstraintsObjectAction
        # lock_asset_for_export = flow.Child(LockAssetForExport)  # check if relevant

    with flow.group("Settings"):
        init_settings = flow.Child(InitSettingsAction)  # type: InitSettingsAction
        render_settings_json_export = flow.Child(RenderSettingJsonExport)  # type: RenderSettingJsonExport
        render_layers_settings = flow.Child(RenderLayersIOAction)  # type: RenderLayersIOAction

    def __init__(self, parent, name):
        super(LightingContext, self).__init__(parent, name)
        self.file = self._work.file
        self._fx_changed_list = dict()

    def print_render_config(self, scene):
        import bpy
        cprefs = bpy.context.preferences.addons['cycles'].preferences
        print("RENDER CONFIG\n\tEngine", scene.render.engine,
              "\n\tDevice", scene.cycles.device,
              "\n\tGPU", cprefs.compute_device_type,
              [device for device in cprefs.devices if device.use])

    def render_handler(self, scene):
        import sys
        print("\n" * 4, "RENDER INIT {}".format(scene))
        if os.environ.get("SMKS_BLENDER_USE_SCENE_SETTINGS", "True") == "True":
            self._work.configure_compo_outputs(scene)
        else:
            self._work.configure_blender_render_from_project(scene)
        self.print_render_config(scene)
        print("\n" * 4)
        sys.stdout.flush()

    def load(self):
        import bpy
        from bpy.app.handlers import persistent
        super(LightingContext, self).load()

        if not bpy.app.background:
            self.render_handler(bpy.context.scene)
        else:
            @persistent
            def render_handler(scene):
                self.render_handler(scene)

            bpy.app.handlers.render_init.append(render_handler)

        if not bpy.app.background:
            session = self.root().session()
            session.create_view(bl_space_type="VIEW_3D")


class ConfoAnimLocalBlastAction(SmksAction):

    _asset = flow.Parent(6)
    _task = flow.Parent(4)
    _work = flow.Parent(2)

    render_now = flow.BoolParam(False)
    send_to_prod_tracker = flow.BoolParam(True)

    DEFAULT_MESSAGE = "Configure Blast"
    OK = 'Power Rander !'

    def __init__(self, parent, name):
        super(ConfoAnimLocalBlastAction, self).__init__(parent, name)
        self._render_end_handler = None

    def watch_render(self, source, render_movie):
        import time
        from smks_studio.utils.file import file_modification_date, file_size
        from smks_studio.flow.common.action.video import ConvertVideo

        init_time = file_modification_date(source)
        i = 0
        while i < 2000:
            time.sleep(2)
            if file_modification_date(source) > init_time and ConvertVideo.is_valid_video(source):
                break
            i += 1
        self._send_movie(source, render_movie)

    def _send_movie(self, source, render_movie, *args):
        import bpy
        import shutil
        import time
        time.sleep(5)

        logger = logging.getLogger("kabaret.smks_studio.blender")

        logger.info("RENDER END")
        destination = render_movie.path()

        shutil.copyfile(source, destination)
        render_movie.do_publish("Confo Anim Blast", True)

        if self.send_to_prod_tracker.get():
            prod_tracker_id = self._task._prod_tracker_id.get()
            project = self.root().project()
            prod_tracker = project.production_tracker_client()
            prod_tracker.add_preview(prod_tracker_id, render_movie.get_direct_read_path())
            logger.info("Images sent to Prod Tracker")

    def run(self, button):
        import tempfile
        import bpy
        import functools
        import threading
        from smks_studio.flow.common.dcc_scripts.blender import utils
        from smks_studio.flow.burrow.products.blender.blast import BlenderBlastProduct

        if button is self.CANCEL:
            return

        render = self._task.get_product_of_type(BlenderBlastProduct, create=True)
        render.main_source.set(None)
        render_movie = render.movie

        destination = render_movie.path()
        tmp_destination = tempfile.NamedTemporaryFile(prefix=os.path.basename(destination), suffix='.mp4',
                                                      delete=False).name

        if self.render_now.get():
            try:
                os.makedirs(os.path.dirname(render_movie.path()))
            except OSError:
                pass
            with open(render_movie.path(), 'w'):
                pass
            bpy.context.scene.render.filepath = tmp_destination
        else:
            bpy.context.scene.render.filepath = destination

        bpy.context.scene.render.image_settings.file_format = 'FFMPEG'
        bpy.context.scene.render.ffmpeg.format = 'MPEG4'
        bpy.context.scene.render.ffmpeg.gopsize = 1
        bpy.context.scene.render.use_stamp_frame_range = True
        bpy.context.scene.render.use_stamp_memory = True
        bpy.context.scene.render.use_stamp_hostname = True
        bpy.context.scene.render.use_stamp_lens = True
        bpy.context.scene.render.use_stamp_marker = True

        if self.render_now.get():
            camera = utils.get_camera([bpy.data.cameras[0].name])
            print("CAMERA", camera, bpy.data.cameras[0].name)

            for scene in bpy.data.scenes:
                scene.camera = camera

            for window in bpy.context.window_manager.windows:
                screen = window.screen
                for area in screen.areas:
                    if area.type == 'VIEW_3D':
                        utils.select([camera])

                        for space in area.spaces:
                            space.shading.type = 'RENDERED'
                            space.show_gizmo = False
                            space.overlay.show_overlays = False
                            space.shading.use_scene_lights = False
                            space.shading.use_scene_world = False
                            space.shading.use_scene_lights_render = False
                            space.shading.use_scene_world_render = False
                            space.region_3d.view_perspective = 'CAMERA'
                            space.camera = camera

                        override = {'window': window, 'scontcreen': screen, 'area': area, 'camera': camera}
                        bpy.ops.render.opengl(override, 'INVOKE_DEFAULT', animation=True, view_context=True)
                        break
            threading.Thread(target=self.watch_render, args=[tmp_destination, render_movie]).start()


class MakeInstanceRealAction(SmksAction):

    def run(self, button):
        import bpy
        import re
        from smks_studio.flow.common.dcc_scripts.blender import utils
        assets_obj = set()
        print("Make Instance Real !")
        for object in utils.selected_objects():
            if object.instance_collection:
                assets_obj.add(object)

        for asset_obj in assets_obj:
            utils.select([asset_obj])
            namespace = asset_obj['reference_id']

            current_col = asset_obj.users_collection[0]

            bpy.ops.object.duplicates_make_real(use_base_parent=True, use_hierarchy=True)

            objects = utils.selected_objects()
            utils.replace_drivers(objects, namespace)

            int_id = utils.get_id(namespace)
            for obj in objects:
                obj.name = re.sub(r"\.\d+$", ".%03d" % int_id, obj.name)

            # TODO linked objects into asset collection
            #  beware if id=1 the collection already exists as the one linked for instances
            """
            asset_col = utils.create_collection(asset_obj.name, parent=current_col)
            utils.switch_collection(objects, current_col, asset_col)
            """


class ConfoAnimContext(LightingContext):

    with flow.group("Utils"):
        select_assets = flow.Child(SelectAsset)  # type: SelectAsset
        exclude_assets = flow.Child(ExcludeAsset)  # type: ExcludeAsset
        make_instance_real = flow.Child(MakeInstanceRealAction)  # type: MakeInstanceRealAction
        update_alembic = flow.Child(UpdateAlembicAction)  # type: UpdateAlembicAction
        correct_smoke = flow.Child(CorrectSmokeAction)  # type: CorrectSmokeAction
        hall_anim_lights_ctrl = flow.Child(CreateCtrlForAnimLight)  # type: CreateCtrlForAnimLight

    muster = flow.Child(ConfoAnimContextMusterGroup)  # type: ConfoAnimContextMusterGroup
    local_blast = flow.Child(ConfoAnimLocalBlastAction)  # type: ConfoAnimLocalBlastAction


class AddBlenderCache(SmksAction):
    DEFAULT_MESSAGE = 'create blender cache'

    _work = flow.Parent()
    _works = flow.Parent(2)

    def run(self, button):
        if button == self.CANCEL:
            return

        else:
            fx_cache_name = self._work.file.path_basename()
            fx_cache_name = 'blendcache_%s' % fx_cache_name.split('.')[0]
            self._works.add(fx_cache_name, FXCacheWork)
            self._work.file.add_to_versioning()
            self._work.touch()
            self._works.touch()


class BlenderLightingWork(BlenderWork):
    """
    TODO: check ingest input of Actor Attributes
    """

    _shot = flow.Parent(4)
    _task = flow.Parent(2)
    _context = flow.Child(LightingContext)  # type: LightingContext
    muster = flow.Child(LightingMusterGroup)  # type: LightingMusterGroup

    # add_blender_cache = flow.Child(AddBlenderCache)  # type: AddBlenderCache
    muster_submit = SmksRelative(default_type=flow.Action)

    def __init__(self, parent, name):
        super(BlenderLightingWork, self).__init__(parent, name)
        self.list_changed_elements = []

    def get_child_relative_oid(self, relation):
        if relation is BlenderLightingWork.muster_submit:
            return self.muster.submit.oid()
        return None

    def on_validate(self, file):
        super(BlenderLightingWork, self).on_validate(file)
        return dict(next_action=self.muster.submit.oid())
    
    def pre_build_work(self):
        super(BlenderLightingWork, self).pre_build_work()
        anim_task = None

    def get_context_node(self):
        return self._context

    def get_casting_info(self):
        return self._shot.get_casting_info()

    def get_shots_info(self):
        return self._shot.get_shots_info()

    def set_shots_info(self, info):
        return self._shot.set_shots_info(info)

    def default_collection_name(self):
        return "ASSETS"

    def view_layers_collection_name(self):
        return "VIEW_LAYERS"

    def get_default_actor_resolution(self):
        return "Actor Render MD"

    def get_back_changed_alembic_to_valid(self, scene, variables):
        from smks_studio.flow.common.dcc_scripts.blender.alembic import set_back_alembic_to_valid

        set_back_alembic_to_valid(self.list_changed_elements)

    def check_n_configure_contraints_empty(self):
        """
        Check all the empty with the custom attribute "parent_mesh" and
         reconnect the vertex parent if it is not the case.
        :param worker: Worker function
        """
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender.utils import select_vertices

        for object in bpy.data.objects:
            if object.type == "EMPTY":

                try:
                    # Custom attribute of class `ConstraintsObjectAction`
                    connected_mesh_name = object["parent_mesh"]
                except KeyError:
                    continue

                if object.parent.name == connected_mesh_name:
                    continue  # Empty already had his parent

                selected_vertices = set()
                for vertex in object.parent_vertices:
                    # Parent_vertices will have 3 index. So when it's not used it's 0 by default.
                    # It will be a problem for the zeroth vertex is selected.
                    if vertex == 0:
                        continue
                    selected_vertices.add(vertex)

                bpy.context.view_layer.objects.active = bpy.data.objects[connected_mesh_name]
                currently_selected_index_vertices = select_vertices(bpy.context.object.data, selected_vertices)

                if len(currently_selected_index_vertices) < len(selected_vertices):
                    logging.getLogger("kabaret.smks_studio.blender").warning("Problem occured with the mesh {}. Some vertices hasn't been found to "
                                "parent the empty {}", connected_mesh_name, object.name)
                    continue

                bpy.ops.object.mode_set(mode='EDIT')
                bpy.data.objects[object.name].select_set(True)
                bpy.ops.object.vertex_parent_set()  # Parent the selection to the selected vertices of the active object
                bpy.ops.object.mode_set(mode='OBJECT')

    def build(self, job, worker):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        import bpy

        self._task.inputs.update_from_casting()

        if type(self) is BlenderLightingWork:
            # Add Keyshot to the inputs
            keyshot_product = self._shot.get_keyshot_task_product(self._task)
            if keyshot_product:
                self._task.inputs.add_input_from_product(keyshot_product)
                self._task.inputs.touch()

        is_update = job.update.get()
        self.file.add_to_versioning()

        work_path = self.file.working_path()
        main_source = self.main_source.get()
        source_path = ''
        if main_source:
            source_path = main_source.file_path()

        self.pre_configure_scene(job, worker, source_path, work_path, is_update)

        if not is_update:
            self.configure_scene(job, worker, source_path)

        # ingest inputs
        worker.set_progress(0, 100, "Initialize")

        if not is_update or not os.path.isfile(work_path):
            blender_utils.remove_all()
            if os.path.isfile(source_path) and source_path.endswith('.blend'):
                bpy.ops.wm.open_mainfile(filepath=source_path)
            self._init_blender_settings()
        else:
            bpy.ops.wm.open_mainfile(filepath=work_path)

        blender_utils.create_collection(self.default_collection_name(), suffix=False)

        max_inputs = len(self._task.inputs)
        for i, ipt in enumerate(self._task.inputs.mapped_items()):
            worker.set_progress((i / max_inputs) * 75, 100, "Handle input {} {}/{}".format(
                ipt.file_path(), i, max_inputs))
            try:
                self._ingest_input(worker, source_path, ipt, is_update)
            except Exception as e:
                import traceback
                traceback.print_exc()
                raise RuntimeError("Input %s is not valid: %s" % (ipt.name(), e))

        self.post_configure_scene(job, worker)

        job.set_progress(80, 100, "Saving")
        blender_utils.save_scene(work_path)

        if job.do_publish.get():
            job.set_progress(90, 100, "Publishing")
            self.file.do_publish(job.publish_message.get() or "Build Work", job.do_validate.get())

    def update(self, **kwargs):
        """
        Update the scene.
        Kwargs can be :
            only_missing, extra_attributes, camera, scene_description, selected_assets, alembic
        :param kwargs:
        :return:
        """
        from smks_studio.flow.common.dcc_scripts.blender.alembic import update_if_has_alembic
        logger = logging.getLogger("kabaret.smks_studio.blender")
        try:
            import bpy
        except:
            in_blender_gui = False
        else:
            in_blender_gui = (bpy.app.background is not None) and not bpy.app.background

        if in_blender_gui:
            from smks_studio.flow.common.dcc_scripts.blender import utils
            from smks_studio.flow.burrow.work_files.blender import FakeBlenderWorker

            main_source = self.main_source.get()
            source_path = ''
            if main_source:
                source_path = main_source.file_path()

            self._task.inputs.update_from_casting()

            if type(self) is BlenderLightingWork:
                # Add Keyshot to the inputs
                keyshot_product = self._shot.get_keyshot_task_product(self._task)
                if keyshot_product:
                    self._task.inputs.add_input_from_product(keyshot_product)
                    self._task.inputs.touch()

            missing_assets = []
            to_update = []
            asset_col_lists = set()
            if kwargs.get("selected_assets"):
                for obj in utils.selected_objects():
                    asset_col = next(col for col in utils.get_collections_hierarchy(obj) if col.get("reference_id"))
                    asset_col_lists.add(asset_col)

                for asset_col in asset_col_lists:
                    missing_assets.append(asset_col.get("reference_id"))
                    utils.remove_all_in_collection(asset_col)

            bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)

            errors = []
            for obj_input in self._task.inputs.mapped_items():

                namespace = obj_input.namespace.get()

                # Get Product
                if isinstance(obj_input, AssetActorInput):
                    product = obj_input.actor.get_actor()
                elif isinstance(obj_input, ProductRefInput):
                    product = obj_input.product.get()
                else:
                    continue

                if (kwargs.get("extra_attributes") and isinstance(product, (ActorsAttributesJsonProduct,
                                                                            BlenderActorsAttributesJsonProduct))):
                    to_update.append(obj_input)
                elif kwargs.get("scene_description") and isinstance(product, SceneDescriptionJson):
                    to_update.append(obj_input)
                elif kwargs.get("camera") and isinstance(product, (CameraBaked, CameraAttributesJsonProduct)):
                    to_update.append(obj_input)

                if kwargs.get("only_missing"):
                    if isinstance(product, BlenderActor) and not utils.get_root_from_reference(namespace, get_type="object"):
                        missing_assets.append(namespace)
                    elif namespace == "keyshot":
                        missing_assets.append(namespace)

                if missing_assets:
                    if "," in namespace and \
                            any(sub_namespace in list(namespace.split(", ")) for sub_namespace in missing_assets):
                        to_update.append(obj_input)
                    elif namespace in missing_assets:
                        to_update.append(obj_input)
            for obj_input in to_update:
                try:
                    self._ingest_input(FakeBlenderWorker(), source_path, obj_input, True)
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    errors.append("%s -> %s" % (obj_input, e))

                # Checking if this asset object are locked what ever the asset type
                namespace = obj_input.namespace.get()
                root_name = utils.get_root_from_reference(namespace)

                # Get Product
                if isinstance(obj_input, AssetActorInput):
                    product = obj_input.actor.get_actor()
                elif isinstance(obj_input, ProductRefInput):
                    product = obj_input.product.get()
                else:
                    logger.info("Input object {} isn't an AssetActor or a ProductRef".format(obj_input))
                    continue

                if not root_name:
                    logger.debug('No root founded for input object {}'.format(obj_input))
                    continue
                try:
                    if root_name['lock_asset'] == 1 and \
                            (isinstance(product, MayaActorAnimBaked) or isinstance(product, MayaActorLayoutBaked)):
                        logger.info('Input object {} is locked and cannot be modified'.format(obj_input))
                        continue
                except KeyError:
                    logger.debug('Input object {} has no root attribute lock_asset'.format(obj_input))
                    continue

                if kwargs.get("alembic"):
                    namespace = input.namespace.get()
                    assets_collections = utils.find_collections("*:MODEL.*")
                    for asset in assets_collections:
                        sub_namespace = asset.get('reference_id')
                        if sub_namespace in list(namespace.split(',')):
                            self.list_changed_elements.append(update_if_has_alembic(asset))

                    if self.get_back_changed_alembic_to_valid not in bpy.app.handlers.save_pre:
                        bpy.app.handlers.save_pre.append(self.get_back_changed_alembic_to_valid)

            self.check_n_configure_contraints_empty()

            if errors:
                logging.getLogger("kabaret.smks_studio.blender").info("Errors happened during input update:\n-%s" %
                                                                       "\n-".join(errors))
        else:
            super(BlenderWork, self).update(**kwargs)

    def _ingest_input(self, worker, main_source_path, input, is_update):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender import fx as blender_fx

        print("\n")

        if not input.enabled.get():
            return

        namespace = input.namespace.get()

        # Get product
        if isinstance(input, AssetActorInput):
            product = input.actor.get_actor()
        elif isinstance(input, ProductRefInput):
            product = input.product.get()
        else:
            return

        worker.message("Ingesting input {} {} {}".format(input, input.namespace.get(), product))

        if product is None:
            self._task.inputs.remove(input.name())

        elif isinstance(product, BlenderActor):
            if not isinstance(product, BlenderSceneDescription):
                self.ingest_actor_render(input, worker)

        elif isinstance(product, SceneDescriptionJson):
            product.read_and_apply(BlenderSceneDescription,
                                 sd_version=input.version.get(),
                                 asset_visitor=None,
                                 id_matching=self._shot.scene_description_id_matching())

        elif isinstance(product, MayaActorAnimBaked):
            self.ingest_anim_baked(input, worker)

        elif isinstance(product, MayaActorLayoutBaked):
            self.ingest_layout_baked(input, worker)

        elif isinstance(product, CameraBaked):
            self.ingest_camera(input, worker, is_update=is_update)

        elif isinstance(product, ActorsAttributesJsonProduct) or \
                isinstance(product, BlenderActorsAttributesJsonProduct):
            product.read_and_apply(messager=worker.message)

            # particles set
            for col in bpy.data.collections:
                if not "reference_id" in col.keys():
                    continue

                ctrl = [obj for obj in col.all_objects if "rigAdd" in obj.name]
                emitters = [obj for obj in col.all_objects if obj.particle_systems]
                if emitters:
                    if not ctrl:
                        worker.warning("%s : no c_rigAdd found to bake particles" % namespace)
                    else:
                        blender_fx.set_attributes_on_particles(ctrl[0], objects=emitters)
                        blender_fx.bake_particles(emitters)

        elif os.path.splitext(product.get_direct_read_path())[-1] == ".blend"\
                and not self._shot.name() in product.get_direct_read_path():
            self.ingest_keyshot(worker, input=input)

        """
        elif isinstance(product, CameraDistanceJsonProduct) and not is_update:
            actors = [act for act in self._task.inputs.mapped_items() if isinstance(act, AssetActorInput)]
            camera_json = next(ipt.product.get() for ipt in self._task.inputs.mapped_items() if isinstance(ipt, ProductRefInput)
                              and isinstance(ipt.product.get(), CameraAttributesJsonProduct))

            focal_animation = camera_json.get_value("focalLength")
            max_focal = max(focal_animation.values())

            #product.read_and_apply(worker, actors, focal=max_focal, blender=True)
        """

    def pre_configure_scene(self, job, worker, source_path, work_path, is_update=None):
        pass

    def configure_scene(self, job, worker, source_path):
        job.set_progress(60, 100, "Configure scene")
        super(BlenderLightingWork, self).configure_scene(worker, source_path)
        self.create_view_layers()  # Maybe wrong name for this function

    def post_configure_scene(self, job, worker):
        import json
        from smks_studio.flow.common.dcc_scripts.blender.utils import set_file_outputs_from_dict
        render_layers = self.root().project().common_resources.render_layers
        render_layers_path = render_layers.get_direct_read_path()

        if not render_layers_path or not os.path.isfile(render_layers_path):
            worker.warning("Cannot apply file outputs, cannot find Render Layers JSON")
            return
        worker.message("Apply file outputs from {}".format(render_layers.path()))
        with open(render_layers_path, 'r') as layers_file:
            file_outputs = json.load(layers_file)

        set_file_outputs_from_dict(file_outputs)

    def configure_blender(self, scene=None):
        """
        configure render settings from the project render settings within CommonResource
        :param bpy.types.Scene scene: blender scene to configure
        """
        import bpy

        from smks_studio.flow.common.dcc_scripts.blender.lighting \
            import apply_render_settings_from_json_file
        super(BlenderLightingWork, self).configure_blender()

        first, last = self._shot.montage.get_scene_range()

        if not scene:
            scene = bpy.context.scene

        scene.view_layers[0].name = "All"
        scene.frame_start = first
        scene.frame_end = last

        scene.frame_set(first)

        project = self.root().project()
        json_file = self._task.inputs.add_input_from_file(project.common_resources.render_settings)
        apply_render_settings_from_json_file(json_file.path(), create_comp_tree=False)

    def is_actor_anim(self, namespace):
        """
        :param namespace: Namespace of the object
        :return: True if the actor is an Actor Anim, False if it is a GPU/Layout Actor or the namespace isn't found
        :rtype: bool
        """
        from smks_studio.flow.burrow.project.asset.actors import MayaAnimActor
        from smks_studio.flow.burrow.project.shot.anim import AnimTask

        anim_inputs = self._shot.get_task_of_type(AnimTask).inputs
        try:
            # Get in "hard code" the type of the actor in the input of the Animation task
            return anim_inputs.get_mapped(namespace).actor.get() == MayaAnimActor.type_name()
        except flow.MappedNameError:
            raise RuntimeError("Namespace {} isn't found in the AnimTask inputs".format(namespace))

    def ingest_actor_render(self, input, worker):
        from smks_studio.flow.burrow.project.asset import MattePaintingTask
        from smks_studio.flow.common.dcc_scripts.blender.utils import create_collection, append_blender_objects, \
            import_external_scene, get_root_from_reference, find_layer_collection, replace_drivers
        logger = logging.getLogger("kabaret.smks_studio.blender")
        namespace = input.namespace.get()
        actor_res = input.actor.get()
        worker.message("%s : ingest actor render" % namespace)

        actor_input = input.actor.get_actor()
        asset = input.asset.get()
        if asset.ASSET_SHORT_TYPE == MattePaintingTask.ASSET_SHORT_TYPE:
            input.actor.set(BlenderActorRenderHI.type_name())

        root_col = create_collection(self.default_collection_name(), suffix=False)
        asset_type_col = create_collection(asset.ASSET_SHORT_TYPE, suffix=False, parent=root_col)
        asset_col_pattern = '*_%s:MODEL.*' % asset.name()
        actor_filepath = actor_input.get_direct_read_path()

        if not os.path.isfile(actor_filepath):
            worker.warning("%s : invalid filepath" % namespace)
            return

        try:
            is_anim = self.is_actor_anim(namespace)
        except RuntimeError:
            worker.warning("Cannot find anim for {}".format(namespace))
            is_anim = False
        try:
            import_external_scene(actor_filepath,
                                  id=namespace,
                                  instanciate=not is_anim,
                                  link=not is_anim,
                                  collection_pattern=asset_col_pattern,
                                  destination=asset_type_col)
        except OSError as e:
            logger.warning(e)
            return
        asset_col = get_root_from_reference(namespace, get_type="collection")
        print("Found collection of {} {}".format(namespace, asset_col))
        if is_anim:
            if not asset_col:
                worker.warning(
                    "Import of %s failed: cannot find neither root nor collection" % namespace
                )
                return
            asset_col["reference_id"] = namespace
            asset_col["actor_resolution"] = actor_res

            referenced = []
            for asset_object in asset_col.all_objects:
                if not asset_object.parent:
                    referenced.append(asset_object.name)
                    asset_object["reference_id"] = namespace

            if len(referenced) > 5:
                worker.message("{} roots have been imported".format(len(referenced)))
            else:
                worker.message("{} have been imported".format(', '.join(referenced)))
        else:
            asset_root = get_root_from_reference(namespace, get_type="object")
            if asset_root:
                asset_root["reference_id"] = namespace
                asset_root["actor_resolution"] = actor_res

    def ingest_anim_baked(self, input, worker):
        from smks_studio.flow.common.dcc_scripts.blender.utils import get_root_from_reference
        from smks_studio.flow.common.dcc_scripts.blender.alembic import assign_alembic_to_objects, have_alembic

        namespace = input.namespace.get()
        product = input.product.get()

        asset_collection = get_root_from_reference(namespace, get_type="collection")
        abc_filepath = product.get_direct_read_path()

        if not asset_collection:
            worker.warning("%s : cannot find collection" % namespace)
            return

        if not self.is_actor_anim(namespace):
            return

        worker.message("%s : apply ActorAnimBaked into %s" % (namespace, asset_collection))

        def matching_func(obj, abc_obj_path):
            from fnmatch import fnmatch

            # e.g /ROOT1/Entrance_id1:PR_BB_King_socle_msh/PR_BB_King_socle_mshShapeDeformed
            # we want to check Entrance_id1:PR_BB_King_socle_msh
            path = abc_obj_path.path
            path = path.rsplit('/', 2)

            if len(path) < 2:
                return False

            path = path[-2]
            if ':' not in path:
                return False
            obj_namespace, path = path.split(':', 1)
            if obj_namespace != namespace:
                return False

            maya_name = "%s" % obj["maya_name"].lower().replace("_", "").replace("-", "")
            path = path.lower().replace("_", "").replace("-", "")
            return fnmatch(path, maya_name)

        obj_to_assign = [obj for obj in asset_collection.all_objects if obj.type in ("CURVE", "MESH")]

        assign_alembic_to_objects(
            obj_to_assign,
            abc_filepath,
            is_match=matching_func,
            mode="modifier",
            read_data={"VERT"}
        )
        assign_alembic_to_objects(
            obj_to_assign,
            abc_filepath,
            is_match=matching_func,
            mode="constraint")

    def ingest_layout_baked(self, input, worker):
        from smks_studio.flow.common.dcc_scripts.blender.utils import get_root_from_reference
        from smks_studio.flow.common.dcc_scripts.blender.alembic import assign_alembic_to_objects, have_alembic

        namespace = input.namespace.get()
        product = input.product.get()

        abc_filepath = product.get_direct_read_path()

        asset_roots = []
        for sub_namespace in list(namespace.split(", ")):
            root = get_root_from_reference(sub_namespace, get_type="object")

            if root:
                worker.message("%s : apply actorLayoutBaked" % sub_namespace)
                if not self.is_actor_anim(sub_namespace):
                    asset_roots.append(root)
            else:
                worker.warning("Sub namespace %s : Cannot find root for ingest layout baked" % sub_namespace)

        def match(obj, abc_obj_path):
            return abc_obj_path.path == "/%s:locator" % obj["reference_id"]

        assign_alembic_to_objects(
            asset_roots,
            abc_filepath,
            is_match=match,
            mode="constraint",
            scale=1
        )

    def ingest_camera(self, input, worker, is_update=False):
        from smks_studio.flow.burrow.products.maya.attributes_json import CameraAttributesJsonProduct
        from smks_studio.flow.common.dcc_scripts.blender.alembic import import_alembic, SKIP_IF_EXISTS
        from smks_studio.flow.common.dcc_scripts.blender.utils import get_camera, create_collection,\
            set_active_collection, get_user_cameras
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        import bpy

        if is_update:
            try:
                old_cam = blender_utils.get_camera(self._shot.get_cameras())
            except ValueError as error:
                worker.info(error)
            else:
                old_cam.name = "old_cam"
                bpy.ops.outliner.orphans_purge()  # Delete camera cache file

        product = input.product.get()

        root_col = create_collection(self.default_collection_name(), suffix=False)
        cam_col = create_collection("CM", suffix=False, parent=root_col)
        set_active_collection(cam_col.name)
        import_alembic(product.get_direct_read_path(), "", SKIP_IF_EXISTS,
                       set_frame_range=False)

        camera_json = next(ipt for ipt in self._task.inputs.mapped_items() if isinstance(ipt, ProductRefInput)
                       and isinstance(ipt.product.get(), CameraAttributesJsonProduct))

        if camera_json:
            product = camera_json.product.get()
            try:
                camera = get_camera(self._shot.get_cameras())
            except ValueError:
                camera = get_user_cameras()[0]
            product.read_and_apply(camera)

        if is_update:
            cam = bpy.context.object
            cam.data = old_cam.data
            bpy.data.objects.remove(old_cam)

            return cam

    def ingest_keyshot(self, worker, input=None):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils

        product = None

        if not input:
            for input in self._task.inputs.mapped_items():
                if isinstance(input, ProductRefInput):
                    if input.product.get() is None:
                        self._task.inputs.remove(input.name())

                    elif os.path.splitext(input.product.get().get_direct_read_path())[-1] == ".blend" \
                            and not self._shot.name() in input.product.get().get_direct_read_path():
                        # Could be better
                        product = input.product.get()
        else:
            product = input.product.get()

        if not product:
            worker.warning("KeyShot not found in inputs")
            return

        for col_name in ("MT", "LT"):  # Matte Painting and Lighting collection
            if blender_utils.find_collection(col_name):
                worker.message("Skip adding {} collection from keyshot. (Collection already exists)".format(col_name))
                continue

            root_col = blender_utils.create_collection(self.default_collection_name(), suffix=False)
            blender_utils.append_blender_objects(product.get_direct_read_path(),
                                                 collection_pattern=col_name,
                                                 suffix=False,
                                                 destination=root_col)

    def create_view_layers(self):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender.lighting import set_layer_collection_visibility

        root_col = blender_utils.create_collection(self.view_layers_collection_name(), suffix=False)

        root_col_names = [self.default_collection_name(), self.view_layers_collection_name()]
        lighting_col_names = ["CM", "LT", "MT"]
        protected_col_names = root_col_names + lighting_col_names

        view_layers = bpy.context.scene.view_layers
        view_layers_name = set(v.name for v in view_layers)
        main_view_layer = view_layers.get("All")

        for view_layer in view_layers:
            if view_layer == main_view_layer:
                continue

            new_col = blender_utils.create_collection(view_layer.name, suffix=False, parent=root_col)

            if view_layer.name == "Master":
                master_col = new_col

                try:
                    all_objects = blender_utils.find_collection(self.default_collection_name()).all_objects
                except AttributeError:
                    pass
                else:
                    for obj in all_objects:
                        # get only meshes and instances
                        if obj.type != "MESH" and not (obj.type == 'EMPTY' and obj.is_instancer):
                            continue
                        # do not evaluated object in viewLayers or in lighting_col
                        hierarchy_collections = blender_utils.get_collections_hierarchy(obj)
                        hierarchy_collections_name = set(col.name for col in hierarchy_collections)

                        if any(col_name in hierarchy_collections_name for col_name in lighting_col_names) or \
                                any(col_name in hierarchy_collections_name for col_name in view_layers_name):
                            continue

                        for used_col in obj.users_collection:
                            try:
                                if not blender_utils.find_layer_collection(used_col.name,
                                                                           view_layer=main_view_layer).exclude:
                                    master_col.objects.link(obj)
                            except:
                                pass

            elif view_layer.name == "Glass":
                glass_col = new_col
                glass_obj = [obj for obj in bpy.data.objects if obj.get("Glass")]
                try:
                    blender_utils.switch_collection(glass_obj, master_col, glass_col)
                except:
                    pass

            elif view_layer.name == "FX":
                fx_col = new_col
                fx_obj = [obj for obj in fx_col.all_objects if obj.type == "MESH"]
                try:
                    root_col.children.link(fx_col)
                    blender_utils.switch_collection(fx_obj, master_col, fx_col)
                except:
                    pass

        for view_layer in view_layers:
            if view_layer == main_view_layer:
                continue

            protected_col_names.append(view_layer.name)
            to_affect_col = [vl.name for vl in view_layers if vl.name != view_layer.name]

            main_layers_col = [layer for root_layer in view_layer.layer_collection.children for layer in root_layer.children]

            for layer_col in main_layers_col:

                if layer_col.name not in protected_col_names:
                    set_layer_collection_visibility(layer_col, "exclude", view_layer=view_layer)

                if view_layer.name == "Master" and layer_col.name in to_affect_col:
                    set_layer_collection_visibility(layer_col, "indirect_only", view_layer=view_layer)

                elif layer_col.name in to_affect_col:
                    set_layer_collection_visibility(layer_col, "holdout", view_layer=view_layer)

                if view_layer.name == "Glass" and layer_col.name in to_affect_col:
                    set_layer_collection_visibility(layer_col, "indirect_only", view_layer=view_layer)

    def remove_confo_environment(self):
        """
        Remove "MT" collection if there are no Actor Anim asset inside it. And remove all worlds
        """
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender.utils import remove_all_in_collection

        for world in bpy.data.worlds:
            bpy.data.worlds.remove(world)

        # Remove MT collection if is not actor anim
        mt_col = bpy.data.collections.get("MT")
        if mt_col:
            keep = False
            for child in mt_col.children:
                namespace = child.get("reference_id")  # Check the root of each Asset
                if self.is_actor_anim(namespace):
                    keep = True
                else:
                    remove_all_in_collection(child)
            if not keep:
                remove_all_in_collection(mt_col)


class BlenderConfoAnimWork(BlenderLightingWork):
    _context = flow.Child(ConfoAnimContext)  # type: ConfoAnimContext
    muster = flow.Child(ConfoAnimMusterGroup)  # type: ConfoAnimMusterGroup

    def get_default_actor_resolution(self):
        return "Actor Render MD"

    def configure_scene(self, job, worker, source_path):
        job.set_progress(70, 100, "Configure scene")
        self.configure_blender()

        """
        from smks_studio.flow.burrow.products.images.render import BlenderRenderProduct
        import bpy
        render_product = self._task.get_product_of_type(BlenderRenderProduct, create=True)
        vs_system = self.root().project().versioning_system()
        render_product.ensure_version_exists(version, in_repo=True)
        bpy.data.scene.render.filepath = render_product.folder.path_basename() + ".####"
        """

    def render_blast(self, job, worker):
        import bpy
        from smks_studio.flow.burrow.products.images.render import BlenderRenderProduct

        render_product = self._task.get_product_of_type(BlenderRenderProduct, create=True)
        bpy.context.scene.render.filepath = render_product.folder.path() + ".####"

        bpy.ops.render.render(animation=True)

    def build(self, job, worker):
        super(BlenderConfoAnimWork, self).build(job, worker)
        # self.render_blast(job, worker)

    def configure_blender(self, scene=None):
        super(BlenderConfoAnimWork, self).configure_blender()
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils

        if not scene:
            scene = bpy.context.scene

        scene.render.engine = 'BLENDER_EEVEE'

        scene.eevee.taa_render_samples = 8
        scene.eevee.taa_samples = 8
        scene.eevee.use_gtao = True
        scene.eevee.gtao_distance = 0.2
        scene.eevee.gtao_factor = 1.5
        scene.eevee.gtao_quality = 0.5
        scene.eevee.use_gtao_bent_normals = False

        scene.render.use_simplify = True
        scene.render.simplify_subdivision = 3

        try:
            camera = blender_utils.get_camera(self._shot.get_cameras())
        except ValueError:
            #camera = blender_utils.get_user_cameras()[0]
            camera = None
        if camera:
            blender_utils.set_active_camera(camera)
            camera.data.dof.use_dof = False
            camera.data.passepartout_alpha = 0.95

        for world in bpy.data.worlds:
            node_tree = world.node_tree
            sky_node = node_tree.nodes.new("ShaderNodeTexSky")
            bg = node_tree.nodes.get("Background")
            if bg:
                node_tree.links.new(sky_node.outputs[0], bg.inputs[0])

    def on_validate(self, file):
        # Keep it, avoid to call render submit action
        super(BlenderLightingWork, self).on_validate(file)
