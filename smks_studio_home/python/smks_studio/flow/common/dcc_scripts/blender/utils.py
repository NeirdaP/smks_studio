import os
import logging
import re
import json

try:
    import bpy
except ImportError:
    logging.getLogger("kabaret.smks_studio.blender").warning("Cannot import bpy ! You should use this module in Blender")
    bpy = None

logger = logging.getLogger('kabaret.smks_studio.blender')


def print_message(text, *args):
    logger.info(text, *args)


IMG_EXTS = ['.tiff', '.tif', '.exr', '.jpeg', '.jpg', '.png']
blender_id_suffix_regex = re.compile(r"\.(\d{3})$")


def get_pattern_from_sequence_directory(source_path):
    pattern = ''
    start_number, end_number = -1, -1
    if os.path.isdir(source_path):
        files = os.listdir(source_path)
    elif os.path.isfile(source_path):
        files = [os.path.basename(source_path)]
    else:
        return ""
    for file in files:
        if any((file.endswith(ext) for ext in IMG_EXTS)):
            for i in range(len(file) - 1, 0, -1):
                if file[i].isdigit():
                    end_number = start_number = i
                    while file[start_number].isdigit():
                        start_number = start_number - 1
                    break
            if start_number > 0:
                pattern = file[:start_number + 1] + '%' + '0%dd' % (end_number - start_number) + file[end_number + 1:]
            break
    return pattern


def load_images_clip(seqs, source_path, start, end, name="Seq", position=0, metadata=None):
    if os.path.isfile(source_path):
        directory = os.path.dirname(source_path)
    else:
        directory = source_path
    if not metadata:
        metadata = dict()

    pattern = get_pattern_from_sequence_directory(source_path)
    if not pattern:
        return None
    image_seq = seqs.new_image(name=name,
                               filepath=os.path.abspath(os.path.join(directory, pattern % start)), channel=2,
                               frame_start=position)
    image_seq.frame_final_duration = 1
    for i in range(int(start) + 1, int(end) + 1):
        image_seq.elements.append(pattern % i)
    image_seq.blend_type = 'ALPHA_OVER'
    color_space = metadata.get('color_space')
    if color_space:
        image_seq.colorspace_settings.name = color_space

    return image_seq


def set_render_settings(gpu=True, cpu=False, tile_size=256):
    """
    https://blender.stackexchange.com/questions/187962/blender-2-82-does-not-appear-to-be-using-gpu
    """


    preferences = bpy.context.preferences
    cycles_preferences = preferences.addons["cycles"].preferences
    cuda_devices, opencl_devices = cycles_preferences.get_devices()

    devices = cuda_devices

    activated = []

    for device in devices:
        if device.type == "CPU":
            device.use = cpu
        else:
            device.use = gpu
        if device.use:
            activated.append(device.name)

    cycles_preferences.compute_device_type = "CUDA"

    for scene in bpy.data.scenes:
        scene.render.tile_x = tile_size
        scene.render.tile_y = tile_size
        scene.render.engine = 'CYCLES'
        scene.cycles.tile_order = 'CENTER'
        scene.cycles.device = 'GPU'
    return activated


def apply_settings(settings):

    for scene in bpy.data.scenes:
        scene.render.engine = 'CYCLES'
        scene.render.fps = settings.get('frame_rate', 25)
        scene.render.resolution_x = settings.get('width', 960)
        scene.render.resolution_y = settings.get('height', 540)
        scene.render.image_settings.file_format = 'FFMPEG'
        scene.render.image_settings.color_mode = 'RGB'
        scene.render.use_placeholder = True
        scene.render.ffmpeg.format = 'QUICKTIME'
        try:  # Writing to ID classes in this context is not allowed, ¯\_(-.-)_/¯
            scene.render.ffmpeg.codec = 'H264'
            scene.render.ffmpeg.audio_codec = 'MP3'
        except AttributeError as e:
            print(e)


def import_media(images, proxy_res=(50, 100,), notify_progress=None):

    import time

    if not notify_progress:
        notify_progress = lambda message, progress: None

    frame_end = 0
    seqs = bpy.context.scene.sequence_editor.sequences
    i = 0
    for path, start, end, name, position, metadata in images:
        notify_progress("Importing images %s" % path, 5 + 95 * i / len(images))
        clip = load_images_clip(seqs, path, start, end, name, position, metadata)
        if clip:
            clip.use_proxy = True
            clip.proxy.build_25 = 25 in proxy_res
            clip.proxy.build_50 = 50 in proxy_res
            clip.proxy.build_75 = 75 in proxy_res
            clip.proxy.build_100 = 100 in proxy_res
            frame_end = max(frame_end, end)
            time.sleep(0.05)
        i = i + 1

    bpy.context.scene.frame_end = frame_end
    notify_progress("Images Imported", 100)


def list_dependencies_path():

    dependencies = []
    for library in bpy.data.libraries:
        dependencies.append(library.filepath)

    for image in bpy.data.images:
        dependencies.append(image.filepath)
    return dependencies


def replace_path_everywhere(old_path, new_path):

    for library in bpy.data.libraries:
        if old_path in library.filepath:
            library.filepath = library.filepath.replace(old_path, new_path)

    for image in bpy.data.images:
        if old_path in image.filepath:
            image.filepath = image.filepath.replace(old_path, new_path)


def add_images(texture_folder):
    from smks_studio.utils.file import is_image

    for root, folders, files in os.walk(texture_folder):
        for file in files:
            if is_image(file):
                file_path = os.path.join(root, file).replace('\\', '/')
                name = file.split('.')[0]
                try:
                    texture = bpy.data.textures[name]
                except KeyError:
                    texture = bpy.data.textures.new(name, 'IMAGE')
                texture.image = bpy.data.images.load(file_path)
                texture.image.filepath = os.path.abspath(file_path)
                texture.use_fake_user = True


def add_image(file_path):
    name = os.path.basename(file_path).split('.')[0]
    try:
        texture = bpy.data.textures[name]
    except KeyError:
        texture = bpy.data.textures.new(name, 'IMAGE')
    texture.image = bpy.data.images.load(file_path)
    texture.image.filepath = os.path.abspath(file_path)
    texture.use_fake_user = True


def libraries_path():
    return [
        os.path.abspath(lib.filepath)
        for lib in bpy.data.libraries if any(obj.users > 1 for obj in lib.users_id)
    ]


def get_collection_parent(collection, data=None):
    if not data:
        data = bpy.data
    for parent in data.collections:
        if collection.name in parent.children.keys():
            return parent
    return None


def link_external_scene(blender_path, collection_pattern='*', destination_scene=None, messager=None):
    import fnmatch

    if not messager:
        messager = print_message

    messager("Reference %s" % blender_path)
    with bpy.data.libraries.load(filepath=blender_path, link=True) as (data_src, data_dst):
        data_dst.collections = [col for col in data_src.collections if fnmatch.fnmatch(col, collection_pattern)]

    if not destination_scene:
        destination_scene = bpy.data.scenes[0]

    imported = []

    for col in data_dst.collections:
        if get_collection_parent(col, data_dst):
            continue
        set_active_collection(col.name)

        destination_scene.collection.children.link(col)
        try:
            imported += col.all_objects
        except ReferenceError:
            pass

    return imported


def reference_external_scene(blender_path, library_override=False,
                             collection_pattern='*', id=None, destination_scene=None, messager=None):
    import fnmatch
    import re
    if not messager:
        messager = print_message

    messager("Reference %s" % blender_path)
    with bpy.data.libraries.load(filepath=blender_path, link=True) as (data_src, data_dst):
        data_dst.collections = [col for col in data_src.collections if fnmatch.fnmatch(col, collection_pattern)]
        print(data_dst.collections)

    if not destination_scene:
        destination_scene = bpy.context.scene
        destination_collection = bpy.context.collection

    imported = []

    cols = set()
    for col in data_dst.collections:
        print("reference", col)
        if get_collection_parent(col, data_dst):
            continue
        unselect_all()
        instance = None

        if not id:
            id = col.name

        int_id = 1
        try:
            int_id = int(re.match(r"\d+").groups())
        except Exception as e:
            print("Cannot find id number: %s" % int_id)
        collection_name = col.name.rsplit('.', 1)[0] + ".%03d" % int_id
        print("Search for %s" % collection_name)
        try:
            instance = bpy.data.objects[collection_name]
        except KeyError:
            pass

        if not instance:
            for object in bpy.data.objects:
                if object.instance_type != "COLLECTION":
                    continue
                try:
                    if object["reference_id"] == id:
                        instance = object
                except KeyError:
                    pass

        if not instance or instance.instance_type != "COLLECTION":
            instance = bpy.data.objects.new(col.name, None)
            instance.instance_type = "COLLECTION"

        try:
            existing_collection = bpy.data.collections[col.name]
        except KeyError:
            pass
        else:
            if existing_collection.library is None:
                root = [object for object in existing_collection.objects if "ROOT" in object.name]
                if root and root[0].location.length > 1:
                    instance.location = root[0].location
                    instance.rotation_quaternion = root[0].rotation_quaternion

        instance.instance_collection = col
        instance["reference_id"] = id
        try:
            print(destination_scene, destination_scene.collection)
            destination_scene.collection.objects.link(instance)
        except RuntimeError as e:
            print(e)
        cols.add(instance)

    for col in cols:
        if library_override:
            unselect_all()
            col.select_set(state=True)
            bpy.context.view_layer.objects.active = col
            bpy.ops.object.make_override_library()
        try:
            imported += col.instance_collection.all_objects
        except ReferenceError:
            pass

    return imported


def append_blender_objects(blender_path, collection_pattern='*', destination_scene=None,
                           messager=None):
    import fnmatch
    if not messager:
        messager = print_message

    messager("Import %s" % blender_path)
    with bpy.data.libraries.load(filepath=blender_path, link=False) as (data_src, data_dst):
        data_dst.collections = [col for col in data_src.collections if fnmatch.fnmatch(col, collection_pattern)]

    if not destination_scene:
        destination_scene = bpy.data.scenes[0]

    imported = []

    for col in data_dst.collections:
        if get_collection_parent(col, data_dst):
            continue
        destination_scene.collection.children.link(col)
        imported += col.all_objects

    return imported


def load_external_scene_markers(blender_path, destination_scene=None):
    with bpy.data.libraries.load(blender_path, link=True) as (data_src, data_dst):
        data_dst.cameras = data_src.cameras
        data_dst.scenes = data_src.scenes

    if not destination_scene:
        destination_scene = bpy.data.scenes[0]

    for scene in data_dst.scenes:
        for marker in scene.timeline_markers:
            new_marker = destination_scene.timeline_markers.new(marker.name, frame=marker.frame)
            if not marker.camera:
                for camera in bpy.data.cameras:
                    if new_marker.name in camera:
                        new_marker.camera = camera
                        break
            else:
                try:
                    new_marker.camera = bpy.data.objects[marker.camera.name]
                except KeyError as e:
                    print(e)


def import_alembic(alembic_path, namespace=""):
    if namespace:
        collection = create_collection(namespace)
        set_active_collection(collection.name)
        bpy.ops.wm.alembic_import(filepath=alembic_path, relative_path=False)
    else:
        collection = bpy.context.collection
    bpy.ops.wm.alembic_import(filepath=alembic_path, relative_path=False)
    return collection.all_objects


def create_collection(collectionName, parent=None, objects=None):
    """
    Create a collection if doesn't exists

    Args:
        collectionName (str): the collection name to create.
        parent (blender object): a collection to link inside
    Returns:
        blender object: the collection
    """
    if not collectionName.rsplit('.', 1)[-1].startswith('0'):
        collectionName += '.001'
    try:
        collection = bpy.data.collections[collectionName]
    except KeyError:
        collection = bpy.data.collections.new(collectionName)
        if parent:
            parent.children.link(collection)
        else:
            bpy.context.scene.collection.children.link(collection)
    if objects:
        for object in objects:
            collection.objects.link(object)
    return collection


def find_collection(collection_pattern, data=None):
    import fnmatch

    if not data:
        data = bpy.data
    for collection in data.collections:
        if fnmatch.fnmatch(collection.name, collection_pattern):
            return collection
    return None


def find_layer_collection(col_name, layer_col=None):
    """find recursively layer collection by collection

    Args:
        col_name (str): collection name
        layer_col (layerCollection, optional): the layer collection to start
            research. Defaults to None.
    Returns:
        layerCollection: the layer collection found
    """
    if not layer_col:
        for scene in bpy.data.scenes:
            for view_layer in scene.view_layers:
                layer_col = find_layer_collection(col_name, view_layer.layer_collection)
                if layer_col:
                    return layer_col
        return None

    if layer_col.name == col_name:
        return layer_col

    for layer in layer_col.children:
        col = find_layer_collection(col_name, layer_col=layer)
        if col:
            return col
    return None


def set_active_collection(colName, layer_col=None):
    """Set active collection

    Args:
        colName (str): the collection name to set active.
    Returns:
        blender object: the collection or None if failed.
    """
    layer_col = find_layer_collection(colName, layer_col)
    if layer_col:
        bpy.context.view_layer.active_layer_collection = layer_col
    return layer_col


def link_obj_to_collection(objName, collectionName):
    """
    simply link object [objName] to collection [collectionName]

    Args:
        objName (str): object name
        collectionName (str) : collection name
    """
    collectionName.objects.link(objName)


def list_meshes(collection_pattern='*', get_hierarchy=False):
    """
    List all meshes in scene to meshList, except the ones from the lookdev base scene
    """
    import fnmatch
    meshList = []

    for collection in bpy.data.collections:
        if not fnmatch.fnmatch(collection.name, collection_pattern):
            continue
        for object in collection.all_objects:
            if object.instance_type == "COLLECTION":
                meshList.append(object)
            elif object.type == 'MESH':
                if 'CAM_LOOKDEV_TURN' in str(object):
                    continue
                meshList.append(object)
            elif object.name == 'WORLD':
                meshList.append(object)
    if get_hierarchy:
        for o in meshList:
            if o.parent and o.parent not in meshList:
                meshList.append(o.parent)
    return meshList


def find_objects(pattern):
    import fnmatch
    objList = []

    for obj in bpy.data.objects:
        if fnmatch.fnmatch(obj.name, pattern):
            objList.append(obj)

    return objList


def save_scene(filepath=None, messager=None):
    """
    save scene as new version.
    save as .v000 if does not exists
    """
    if messager:
        messager("Save %s" % (filepath or bpy.data.libraries[0].filepath))
    bpy.context.preferences.filepaths.use_relative_paths = False
    bpy.ops.file.make_paths_absolute()

    if filepath:
        bpy.ops.wm.save_as_mainfile(filepath=filepath, relative_remap=False)
    else:
        bpy.ops.wm.save_mainfile(relative_remap=False)


def set_object_as_current(obj):
    """
    set current object as active and force its selection
    """
    if bpy.context.view_layer.objects.active:
        bpy.context.view_layer.objects.active.select_set(state=False)
    if obj.name in bpy.context.view_layer.objects:
        activeObject = bpy.context.view_layer.objects.active = obj
        activeObject.select_set(state=True)


def select(objects, replace=True):
    object = None
    if replace:
        unselect_all()
    for object in objects:
        object.hide_select = False
        try:
            object.select_set(state=True)
            if object.instance_type == "COLLECTION" and object.instance_collection:
                object.instance_collection.hide_select = False
                # select(object.instance_collection.all_objects, False)
                object.instance_collection.select_set(state=True)
        except Exception as e:
            print(e)
    if object:
        set_object_as_current(object)


def unselect_all():
    bpy.context.view_layer.objects.active = None
    for object in bpy.data.objects:
        object.select_set(state=False)


def selected_objects():
    return [object for object in bpy.data.objects if object.select_get()]


def reset_transforms():
    """
    reset selected object translate, rotate and scale transforms
    """
    bpy.ops.object.location_clear(clear_delta=False)
    bpy.ops.object.rotation_clear(clear_delta=False)
    bpy.ops.object.scale_clear(clear_delta=False)


def remove_all():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    for collection in list(bpy.data.collections):
        bpy.data.collections.remove(collection)


def get_root_object():
    root = bpy.data.objects[0]
    while root.parent and root.parent.name:
        root = root.parent
    return root


def conform_names(objects):
    for object in objects:
        object.name = object.name.rsplit(':', 1)[-1]
        if object.name.endswith(".001"):
            object.name = object.name[:-4]
        match = blender_id_suffix_regex.match(object.name)
        if match is not None:
            id = int(match.group(1))
            object.name = "%s_%02d" % (object[:-4], id)
        object.name = object.name.replace('.', '_')


def export_alembic(destination_file, objects_to_export, start=-1, end=-1, export_hierarchy=True, scale=1.0):
    if export_hierarchy:
        for o in objects_to_export:
            if o.parent and o.parent not in objects_to_export:
                objects_to_export.append(o.parent)

    objects_to_export = set(objects_to_export)
    conform_names(objects_to_export)

    if start < 0:
        start = bpy.context.scene.frame_start
    if end < 0:
        end = bpy.context.scene.frame_end

    select(objects_to_export)

    bpy.ops.wm.alembic_export(filepath=destination_file, global_scale=scale, start=start,
                              end=end, selected=True)


def export_fbx(destination_file, objects_to_export, export_hierarchy=True, scale=0.01):
    if export_hierarchy:
        for o in objects_to_export:
            if o.parent and o.parent not in objects_to_export:
                objects_to_export.append(o.parent)

    conform_names(set(objects_to_export))

    select(objects_to_export)
    bpy.ops.export_scene.fbx(filepath=destination_file,
                             global_scale=scale,
                             use_selection=True,
                             use_custom_props=True,
                             bake_anim=False)


def list_controllers(collection_pattern='*', get_hierarchy=False):
    """
    List all meshes in scene to meshList, except the ones from the lookdev base scene
    """
    import fnmatch
    controllers = []

    for collection in bpy.data.collections:
        if not fnmatch.fnmatch(collection.name, collection_pattern):
            continue
        for object in collection.all_objects:
            if object.type in ('CURVE', 'ARMATURE', 'EMPTY') and 'CTRL' in object.name:
                controllers.append(object)

    if get_hierarchy:
        for o in controllers:
            if o.parent and o.parent not in controllers:
                controllers.append(o.parent)

    return controllers


def set_maya_name_attribute(meshes):
    from ..maya.utils import conform_object_name
    for mesh in meshes:
        maya_name = conform_object_name(mesh.name.rsplit(':', 1)[-1].split('.', 1)[0])
        mesh["initial_name"] = maya_name
        mesh["maya_name"] = mesh["initial_name"]


def remove_all_modifiers(meshes):
    for mesh in meshes:
        for modifier in list(mesh.modifiers):
            mesh.modifiers.remove(modifier)


def all_children(object):
    children = object.children
    for child in object.children:
        children += all_children(child)
    return children


def reset_normals(objects):
    normals = []
    for object in objects:
        if not object.data:
            continue
        for v in object.data.vertices:
            normals.append(v.normal)

        object.data.normals_split_custom_set_from_vertices(normals)


def create_cache_file(filepath):
    """
    create an alembic file cache object

    Args:
        filepath (str): alembic filepath

    Returns:
        file_cache object: the created cache file
    """

    if os.path.splitext(filepath)[-1] != ".abc":
        print("filepath is not an alembic")
        return

    # check if exists
    for cache_file in bpy.data.cache_files:
        if bpy.path.abspath(cache_file.filepath) == filepath:
            return cache_file

    bpy.ops.cachefile.open(filepath=filepath)
    cache_file = bpy.data.cache_files.get(os.path.basename(filepath))

    # Init cache file for listing objects path
    obj = bpy.data.objects.get('abc')
    if not obj:
        obj = bpy.data.objects.new('abc', None)
    c = obj.constraints.new('TRANSFORM_CACHE')
    c.cache_file = cache_file
    bpy.context.view_layer.update()
    bpy.data.objects.remove(obj)

    return cache_file


def assign_alembic_to_objects(obj_list, alembic_filepath, is_match,
                              read_data={"VERT", "POLY", "UV", "COLOR"}):
    """
    assign an alembic to a list of objects

    Args:
        obj_list (list): a list of blender object on which apply the mesh sequence cache
        alembic_filepath (string): alembic filepath
        is_match (function): the function to see if alembic object path match with the current object
        read_data (dict): which data will be used by alembic The value can be VERT, POLY, UV and COLOR
            (Default is {"VERT", "POLY", "UV", "COLOR"})

    Returns:
        bool: true if succeeded
    """

    cache_file = create_cache_file(alembic_filepath)
    if not cache_file:
        return False

    for obj in obj_list:
        if obj.type not in ("MESH", "CURVE"):
            continue

        obj_path = next(abc_obj_path for abc_obj_path in cache_file.object_paths if is_match(obj, abc_obj_path))

        modifier = obj.modifiers.new(name="MeshSequenceCache",
                                     type='MESH_SEQUENCE_CACHE')

        modifier.cache_file = cache_file
        modifier.object_path = obj_path.path
        modifier.read_data = read_data

        # move modifier to top
        for i in range(len(obj.modifiers)-1):
            bpy.ops.object.modifier_move_up({"object":obj}, modifier=modifier.name)

    return True


def create_aov(aov_name, objects=[], aov_library_file=None):
    """
    create a custom aov

    Args:
        aov_name (string): the name of the custom AOV to create and get from a library file
        objects (list): list of blender objects that need the AOV shader
        aov_library_file (string): the .blend where the AOV shader's node_tree is stocked
    """

    if bpy.context.scene.render.engine != 'CYCLES':
        raise ValueError("Render engine must be Cycles")

    for view_layer in bpy.context.scene.view_layers:
        aov = view_layer.cycles.aovs.add()
        aov.name = aov_name

    if not aov_name in [nd_grp.name for nd_grp in bpy.data.node_groups]:
        with bpy.data.libraries.load(filepath=aov_library_file, link=False) as (data_src, data_dst):
            data_dst.node_groups = [mat for mat in data_src.node_groups if aov_name in aov_name]

    if objects:
        materials_to_aov = [slot.material for obj in objects for slot in obj.material_slots]
    else:
        materials_to_aov = bpy.data.materials

    for mat in materials_to_aov:
        node_tree = mat.node_tree

        if not node_tree:
            continue

        # create the node group
        aov_node_group = node_tree.nodes.new("ShaderNodeGroup")
        aov_node_group.node_tree = bpy.data.node_groups.get(aov_name)

        # create the output aov node
        aov_output = node_tree.nodes.new("ShaderNodeOutputAOV")
        aov_output.name = aov_name

        node_tree.links.new(aov_node_group.outputs[0], aov_output.inputs[0])


def get_nodes(node_tree, attr=None, value=None):
    """
    get all nodes you want

    Args:
        node_tree (blender node tree): the node tree where you want to search for nodes
        attr (str): the attribute used to search
        value (str): the value the attribute have to match

    Returns:
        list or node obj: all nodes found
    """

    if not hasattr(node_tree.nodes[0], attr):
        raise ValueError("this attribute %s does not exist for node object" % attr)

    all_nodes = [node for node in node_tree.nodes if getattr(node, attr) == value]

    if len(all_nodes) == 1:
        return all_nodes[0]

    return all_nodes


def apply_render_settings(json_path):
    """
   use a json file to set render setting, aov, etc.

   Args:
       json_path (string): filepath of the json containing all attributes to set
   """

    with open(json_path) as settings_file:
        data = json.load(settings_file)

    for attr in data["settings"].keys():
        root_attr = getattr(bpy.context.scene, attr)

        if attr in ("view_layers"):
            for view_layer in root_attr.values():
                set_attr(view_layer, data["settings"][attr])
        else:
            set_attr(root_attr, data["settings"][attr])

    if data.get("passes"):
        create_output_tree(data["passes"])


def create_output_tree(data_passes):

    scene = bpy.context.scene
    scene.use_nodes = True

    node_tree = scene.node_tree

    node_layers = get_nodes(node_tree, attr="type", value="R_LAYERS")
    if not node_layers:
        node_layers = node_tree.nodes.new("CompositorNodeRLayers")

    node_outputs = get_nodes(node_tree, attr="type", value="OUTPUT_FILE")
    if not node_outputs:
        node_outputs = node_tree.nodes.new("CompositorNodeOutputFile")

    for passe, settings in data_passes.items():

        for view_layer in scene.view_layers.values():

            if settings.get("attr"):
                set_attr(view_layer, {settings["attr"]: settings["used"]})

            input = node_outputs.file_slots.get(settings["output_name"])
            if not input:
                input = node_outputs.file_slots.new(settings["output_name"])

            node_tree.links.new(node_layers.outputs[passe], input)


def set_attr(root, data):
    """
    set an attribute from a dict with recursivity

    Args:
        root (object instance): the blender instance to start
        data (dict): a dict as {'attr': 'value'}
    """

    for attr, value in data.items():

        if isinstance(value, dict):
            set_attr(attr, value)

        elif "." in attr:
            attr_splitted = attr.split(".")
            for n in range(len(attr_splitted) - 1):
                sub_attr = getattr(root, attr_splitted[n])

            attr = attr_splitted[-1]
            setattr(sub_attr, attr, value)

        else:
            setattr(root, attr, value)
