import os
import logging
import re
import fnmatch

try:
    import bpy
    from bpy_types import Collection
except ImportError:
    import traceback
    logging.getLogger("kabaret.smks_studio.blender").debug(traceback.format_exc())
    logging.getLogger("kabaret.smks_studio.blender").warning("Cannot import bpy ! "
                                                             "You should use this module in Blender")
    bpy = None

logger = logging.getLogger('kabaret.smks_studio.blender')


def print_message(text, *args):
    logger.debug(text, *args)


ADDON_FOLDER = 'T:\TOOLZ\SCRIPT\Blender\Addon'
IMG_EXTS = ['.tiff', '.tif', '.exr', '.jpeg', '.jpg', '.png']
blender_id_suffix_regex = re.compile(r"\.(\d{3})$")


REPLACE_IF_EXISTS = 1
UPDATE_IF_EXISTS = 2
RENAME_IF_EXISTS = 3
SKIP_IF_EXISTS = 4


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
        try:
            scene.render.tile_x = tile_size
            scene.render.tile_y = tile_size
            scene.cycles.tile_order = 'CENTER'
        except AttributeError:  # Blender 3.0 does not use tiles anymore
            pass
        scene.render.engine = 'CYCLES'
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
        scene.render.use_placeholder = False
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


def find_object_unique_name(object_name, add_first_increment=False):
    """
    Find a unique object name by incrementing it if already exists.
    This function imitate the behavior of Blender with 3 digits. (001, 002, etc.)
    :param object_name: Original basic basename
    :param add_first_increment:
    :return:
    """
    import bpy
    unique_name = object_name

    if add_first_increment:
        num = 1
        unique_name = '{}.{:03d}'.format(object_name, num)
    else:
        num = 0

    try:
        bpy.data.objects[unique_name]
    except KeyError:
        return unique_name

    while True:
        num += 1
        unique_name = '{}.{:03d}'.format(object_name, num)
        try:
            bpy.data.objects[unique_name]
        except KeyError:
            return unique_name


def compute_vectors_mean(vector_list):
    """
    :param vector_list: List of Vector in 3 dimension. Each vector need to have attributes x, y and z.
    :return: Tuple of the mean vector from all the vector list : (x,y,z)
    :rtype: (float, float, float)
    """
    import mathutils
    result = sum((v for v in vector_list), start=mathutils.Vector())  # Start with vector (0, 0, 0)
    return result / len(vector_list)


def select_vertices(mesh, vertices_list):
    """
    Select all vertices with similar index of a mesh with a given vertices list.
    Warning : It will also deselect previous selection
    :param mesh: mesh object
    :param vertices_list: list of vertices or list of index [int]
    :return: list of  selected index vertices
    :rtype: (list)
    """
    import bpy
    import bmesh
    selected_vertices = []
    # Here we use BMesh because data.vertices not allow to really select index.
    bm = bmesh.new()  # Create an empty BMesh
    bm.from_mesh(mesh)

    # To deselect vertices you need to deselect faces(polygons) and edges at first
    for edge in bm.edges:
        edge.select = False
    for face in bm.faces:
        face.select = False

    for vertex in bm.verts:
        vertex.select = False
        for selected_vertex in vertices_list:

            # Handle different types of given list
            if type(selected_vertex) == int:
                selected_vertex_index = selected_vertex
            else:
                selected_vertex_index = selected_vertex.index

            if vertex.index == selected_vertex_index:
                vertex.select = True
                selected_vertices.append(vertex.index)
                break

    bm.to_mesh(bpy.context.object.data)
    return selected_vertices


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

    if isinstance(collection, str):
        collection = data.collections.get(collection)

    col_stack = list(data.collections)
    while col_stack:
        collection_parent = col_stack.pop(0)
        if collection.name in collection_parent.children.keys():
            return collection_parent
        col_stack += list(collection_parent.children.values())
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


def get_id(id):
    import re

    int_id = 1

    try:
        int_id = int(re.findall(r"\d+$", id)[0])
    except Exception as e:
        print("Cannot find id number in {}: {}".format(id, e))

    return int_id


def kill_instances():
    """
    Make all collection/objects local ,select it and then make real instance
    Todo: check this function and document it properly
    """
    try:
        bpy.ops.object.mode_set(mode='OBJECT')  # Operators needs to be in object mode
    except RuntimeError:
        logging.getLogger('kabaret.smks_studio.blender').debug("Context already in object mode")
    for col in bpy.data.collections:
        col.make_local()
        select(col.objects)
        bpy.ops.object.make_local(type='SELECT_OBDATA')

    select(bpy.data.objects)
    bpy.ops.object.make_local(type='SELECT_OBDATA')
    select(bpy.data.objects)
    bpy.ops.object.duplicates_make_real(use_base_parent=True, use_hierarchy=True)
    select(bpy.data.objects)
    bpy.ops.object.make_single_user(type='SELECTED_OBJECTS', object=True, obdata=True)


def get_library(filepath):
    filepath = os.path.normpath(filepath)
    for library in bpy.data.libraries:
        if os.path.normpath(library.filepath) == os.path.normpath(filepath):
            return library
    return None


def get_current_scene_path():
    return bpy.data.filepath


def make_images_local(lib):
    for user in lib.users_id:
        if not isinstance(user, bpy.types.Image):
            continue

        user.user_remap(user.copy())


def clone_collection(collection):
    """
    return a copy of the collection and copy all subs collection
    :param bpy.types.Collection collection:
    """
    collection = collection.copy()
    for child in list(collection.children):
        if isinstance(child, bpy.types.Collection):
            cloned = clone_collection(child)
        else:
            cloned = child.copy()
        collection.children.unlink(child)
        collection.children.link(cloned)
    for child in list(collection.objects):
        cloned = child.copy()
        collection.objects.unlink(child)
        collection.objects.link(cloned)
    return collection


def create_empty(empty_name, children=None, translate=(0, 0, 0),
                 rotation=(0,0,0), scale=(1, 1, 1)):
    """
    Create an "Empty" (similar to "Transform" in Maya)
    :param str empty_name: name of the empty
    :param list children: blender objects to put under the new empty
    :param tuple[float, float, float] translate: translate value of the new empty
    :param tuple[float, float, float] rotation: translate value of the new empty
    :param tuple[float, float, float] scale: translate value of the new empty
    :return: the new blender empty object
    """
    import math
    empty = bpy.data.objects.new(empty_name, None)  # Create new empty object
    bpy.context.collection.objects.link(empty)
    empty.name = empty_name
    empty.empty_display_type = 'PLAIN_AXES'
    empty.location = translate
    empty.rotation_euler = [r*math.pi/180.0 for r in rotation]
    empty.scale = scale
    if children:
        for child in children:
            child.parent = empty
    return empty


def import_external_scene(filepath, collection_pattern, id=None, link=True,
                          instanciate=True, destination=None, with_worlds=False):
    """
        Import external collection

        Args:
            filepath (str): Blender filepath to import
            collection_pattern (str): the collection to link (Default is "*")
            link (bool): to import as link or as append (Default is Trye)
            instanciate (bool): to import a collection instance (Default is Trye)
            id (str): the id of the collection, usefull to numerotate (Default is None)
            destination (blender scene or collection): the scene to link the collection (Default is None)
            with_worlds (bool): Also imports blender's worlds objects
        Returns:
            list: all collections or collection instances imported
        """
    if not destination:
        destination = bpy.context.scene.collection

    # if lib already exists for instance collection, use the already linked collection
    current_lib = get_library(filepath)
    if current_lib:
        external_cols = [user for user in current_lib.users_id if isinstance(user, bpy.types.Collection) if fnmatch.fnmatch(user.name, collection_pattern)]
        if not link:
            external_cols = [clone_collection(col) for col in external_cols]

    external_worlds = None

    #  External cols can be empty because orphan_purge can clean things inside the unused library but keeping it
    if not current_lib or not external_cols:
        with bpy.data.libraries.load(filepath=filepath, link=link) as (data_src, data_dst):
            data_dst.collections = [col for col in data_src.collections if fnmatch.fnmatch(col, collection_pattern)]
            data_dst.worlds = data_src.worlds

        current_lib = get_library(filepath)
        external_worlds = data_dst.worlds
        external_cols = data_dst.collections

    imported = []
    for col in external_cols:
        # Don't import the collection if it's inside another collection
        # (as it will already be imported with the parent collection)
        if get_collection_parent(col):
            continue
        if not id:
            id = col.name
        int_id = get_id(id)
        collection_name = col.name.rsplit('.', 1)[0] + ".%03d" % int_id
        if instanciate:
            instance = bpy.data.objects.new(collection_name, None)
            instance.instance_type = "COLLECTION"
            instance.instance_collection = col
            destination.objects.link(instance)
            imported.append(instance)
        else:
            destination.children.link(col)
            col.name = collection_name
            imported.append(col)
            for child in col.children:
                child.make_local()
                child.name = child.name.rsplit('.', 1)[0] + ".%03d" % int_id
                child["reference_id"] = id
                imported.append(child)

            # make local object and drived materials + rename by id
            if not link:
                if not current_lib:
                    current_lib = get_library(filepath)

                for obj in col.all_objects:
                    obj.select_set(True)
                bpy.ops.object.make_local(type='SELECT_OBDATA_MATERIAL')
                unselect_all()

                make_images_local(current_lib)

            for obj in col.all_objects:
                obj.name = re.sub(r"\.\d+$", ".%03d" % int_id, obj.name)

    if with_worlds:
        bpy.context.scene.world = external_worlds[0]

    # Remove_corresponding lib if not used
    if current_lib and not current_lib.users_id:
        bpy.data.libraries.remove(current_lib)
    return imported




def reference_external_scene(blender_path, library_override=False, collection_pattern='*',
                             instanciate=True, id=None, destination=None, messager=None):
    """
    Link an external collection

    Args:
        blender_path (str): Blender filepath to link
        library_override (bool): (Default is False)
        collection_pattern (str): the collection to link (Default is "*")
        instanciate (bool): to import a collection instance (Default is False)
        id (str): the id of the collection, usefull to numerotate (Default is None)
        destination (blender scene or collection): the scene to link the collection (Default is None)

    Returns:
        list: all collections or collection instances imported
    """

    import fnmatch
    import os

    if not messager:
        messager = print_message

    bpy.data.orphans_purge()

    messager("Reference %s" % blender_path)
    if not os.path.isfile(blender_path):
        messager("ERROR: Wrong filepath %s" % blender_path)
        return

    cols = set()
    imported = []

    existing_collections = set(col.name for col in bpy.data.collections if not col.library)

    if not destination:
        destination = bpy.context.scene.collection

    # if lib already exists for instance collection, use the already linked collection
    if instanciate and blender_path in [lib.filepath for lib in bpy.data.libraries if lib.users_id]:
        lib = bpy.data.libraries.get(os.path.basename(blender_path))

        external_cols = [user for user in lib.users_id if isinstance(user, Collection) if
                            fnmatch.fnmatch(user.name, collection_pattern)]
    else:
        with bpy.data.libraries.load(filepath=blender_path, link=True) as (data_src, data_dst):
            data_dst.collections = [col for col in data_src.collections if fnmatch.fnmatch(col, collection_pattern)]

        if instanciate:
            external_cols = [col for col in data_dst.collections if not get_collection_parent(col, data_dst)]
        else:
            external_cols = data_dst.collections

    for col in external_cols:
        print("reference", col)

        unselect_all()
        instance = None

        # Set the id number to the collection name
        if not id:
            id = col.name
        int_id = get_id(id)
        original_name = col.name
        collection_name = col.name.rsplit('.', 1)[0] + ".%03d" % int_id

        if collection_name in existing_collections:
            messager("Collection {} already exists".format(collection_name))
            continue

        if instanciate:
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
                            break
                    except KeyError:
                        pass
            else:
                print("FOUND {}".format(instance))

            print("INSTANTIATE {} with {}".format(collection_name, col.name))
            if not instance or instance.instance_type != "COLLECTION":
                instance = bpy.data.objects.new(collection_name, None)
                instance.instance_type = "COLLECTION"

            try:
                existing_collection = bpy.data.collections[collection_name]
            except KeyError:
                pass
            else:
                if existing_collection.library is None:
                    root = [object for object in existing_collection.objects if "ROOT" in object.name]
                    if root and root[0].location.length > 1:
                        instance.location = root[0].location
                        instance.rotation_quaternion = root[0].rotation_quaternion

            instance.instance_collection = col
            instance["original_name"] = original_name
            instance["reference_id"] = id

            try:
                destination.objects.link(instance)
            except RuntimeError as e:
                print(e)

            cols.add(instance)

        else:
            col.name = collection_name
            print("LINK Collection {}".format(col))
            destination.children.link(col)

            col.make_local()

            for child in col.children:
                child.make_local()
                child.name = child.name.rsplit('.', 1)[0] + ".%03d" % int_id
                child["reference_id"] = id

            # make local object and drived materials + rename by id
            for obj in col.all_objects:
                obj.select_set(True)
            bpy.ops.object.make_local(type='SELECT_OBJECT')
            unselect_all()

            for obj in col.all_objects:
                from .lighting import switch_material_slot
                obj.name = re.sub(r"\.\d+$", ".%03d" % int_id, obj.name)

            cols.add(col)

    for col in cols:
        if library_override:
            unselect_all()
            col.select_set(state=True)
            bpy.context.view_layer.objects.active = col
            bpy.ops.object.make_override_library()
        try:
            imported.append(col)
        except ReferenceError:
            pass

    return imported


def append_blender_objects(blender_path, id=None, collection_pattern='*', suffix=True, destination=None, messager=None):
    """
    Append blender collection from a given blender file
    # Todo: Maybe add option skip_exists
    :param blender_path: Blender file path
    :param id:
    :param collection_pattern: Collection pattern search in the blender file
    :param suffix:
    :param destination: Collection destination of the append collection
    :param messager:
    :return: List of imported objects
    :rtype: list[str]
    """
    import fnmatch
    import shutil
    import tempfile

    if not messager:
        messager = print_message

    if not os.path.isfile(blender_path):
        messager("Wrong filepath %s" % blender_path)
        return

    symlink = None
    for lib in bpy.data.libraries:
        if lib.filepath == blender_path:
            # Tweak to force import and not link with existing libraries
            symlink = tempfile.NamedTemporaryFile(prefix=os.path.basename(blender_path).split('.', 1)[0], suffix='.blend').name
            try:
                os.symlink(blender_path, symlink)
            except Exception:
                shutil.copyfile(blender_path, symlink)
            blender_path = symlink
            break

    messager("Import %s" % blender_path)
    with bpy.data.libraries.load(filepath=blender_path, link=False) as (data_src, data_dst):
        data_dst.collections = [col for col in data_src.collections if fnmatch.fnmatch(col, collection_pattern)]

    if not destination:
        destination = bpy.data.scenes[0].collection

    imported = []

    for col in data_dst.collections:
        if get_collection_parent(col, data_dst):
            continue
        destination.children.link(col)

        # Set the id number to the collection name
        if not id:
            id = col.name

        if suffix:
            int_id = get_id(id)
            collection_name = col.name.rsplit('.', 1)[0] + ".%03d" % int_id
            col.name = collection_name

            for obj in col.all_objects:
                obj.name = re.sub(r"\.\d+$", ".%03d" % int_id, obj.name)

        imported += col.all_objects

    if symlink and os.path.isfile(symlink):
        os.remove(symlink)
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


def create_collection(collectionName, parent=None, objects=None, suffix=True):
    """
    Create a collection if doesn't exists
    :param str collectionName: the collection name to create.
    :param bpy.types.Collection parent: a collection to link inside
    :rtype: bpy.types.Collection
    """
    if suffix and not collectionName.rsplit('.', 1)[-1].startswith('0'):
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


def find_collections(collection_pattern, data=None):
    import fnmatch

    found_col = []

    if not data:
        data = bpy.data
    for collection in data.collections:
        if fnmatch.fnmatch(collection.name, collection_pattern):
            found_col.append(collection)
    return found_col


def find_layer_collection(col_name, layer_col=None, view_layer=None):
    """find recursively layer collection by collection

    :param col_name: collection name
    :param layer_col: the layer collection to start research. Defaults to None
    :param
    :return the layer collection found
    """
    if not view_layer:
        view_layer = bpy.context.scene.view_layers[0]

    if not layer_col:
        layer_col = find_layer_collection(col_name, layer_col=view_layer.layer_collection, view_layer=view_layer)
        if layer_col:
            return layer_col
        return None

    if layer_col.name == col_name:
        return layer_col

    for layer in layer_col.children:
        col = find_layer_collection(col_name, layer_col=layer, view_layer=view_layer)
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


def get_parent_collection(collection, parents):
  for parent_collection in bpy.data.collections:
    if collection.name in parent_collection.children.keys():
      parents.append(parent_collection)
      get_parent_collection(parent_collection, parents)
      return


def get_collections_hierarchy(obj):
  root_collection = obj.users_collection[0]
  parents = []
  parents.append(root_collection)
  get_parent_collection(root_collection, parents)
  parents.reverse()
  return parents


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


def get_root_from_reference(reference_id, get_type="object"):
    id = get_id(reference_id)
    basename = reference_id.split("_id")[0]
    asset_root = r"^[^_]+_%s:ROOT.%03d" % (basename, id)
    asset_collection = r"^[^_]+_%s:MODEL.%03d" % (basename, id)

    if get_type == "object":
        all = bpy.data.objects
    elif get_type == "collection":
        all = bpy.data.collections

    for element in all:

        if element.get("reference_id") == reference_id:
            return element

        elif re.findall(asset_collection, element.name):
            return element

        elif re.findall(asset_root, element.name):
            return element


def get_asset_roots(asset_name, get_type="object"):
    asset_root = r"_%s:ROOT." % asset_name
    asset_collection = r"_%s:MODEL." % asset_name

    roots = []

    if get_type == "collection":
        for element in bpy.data.collections:
            if asset_collection in element.name:
                roots.append(element)
    else:
        for element in bpy.data.objects:
            if asset_root in element.name:
                roots.append(element)
    return roots


def force_absolute_path(override_save=False):
    """
    Change relative paths (for textures mainly) into absolute paths and
    force Blender to use absolute paths
    :param override_save: if True, configure Blender to force absolute path
    before saving
    """
    bpy.context.preferences.filepaths.use_relative_paths = False
    try:
        bpy.ops.file.make_paths_absolute()
    except AttributeError as e:  # does not work in render mode
        print(e)
    if override_save:
        bpy.app.handlers.save_pre.append(force_absolute_path)


def save_scene(filepath=None, messager=None):
    """
    save scene as new version.
    save as .v000 if does not exist
    """
    if messager:
        messager("Save %s" % (filepath or bpy.data.libraries[0].filepath))

    bpy.context.preferences.filepaths.save_version = 0
    force_absolute_path()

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
        try:
            object.hide_select = False
        except AttributeError:
            pass
        try:
            object.select_set(state=True)
            if object.instance_type == "COLLECTION" and object.instance_collection:
                object.instance_collection.hide_select = False
                # select(object.instance_collection.all_objects, False)
                object.instance_collection.select_set(state=True)
        except Exception as e:
            print(e)
    if object:
        try:
            set_object_as_current(object)
        except RuntimeError as e:
            print(e)


def unselect_all():
    bpy.context.view_layer.objects.active = None
    for object in bpy.data.objects:
        object.select_set(state=False)


def selected_objects():
    return [object for object in bpy.data.objects if object.select_get()]


def clean_transforms(objects):

    if not isinstance(objects, list):
        objects = [objects]

    for object in objects:
        object.location = (0, 0, 0)
        object.rotation_euler = (0, 0, 0)
        object.scale = (1, 1, 1)


def freeze_transforms(objects, location=True, rotation=True, scale=True):
    select(objects, replace=True)
    bpy.ops.object.transform_apply(location=location, rotation=rotation, scale=scale)


def reset_transforms():
    """
    reset selected object translate, rotate and scale transforms
    """
    bpy.ops.object.location_clear(clear_delta=False)
    bpy.ops.object.rotation_clear(clear_delta=False)
    bpy.ops.object.scale_clear(clear_delta=False)


def remove_all():
    # Todo: Check if we also clean all orphan data etc.
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    for collection in list(bpy.data.collections):
        bpy.data.collections.remove(collection)


def get_root_object(root=None):
    if not root:
        root = bpy.data.objects[0]

    while root.parent and root.parent.name:
        root = root.parent
    return root


def get_root_objects(objects):
    """
    :param list[bpy.types.Object] objects:
    :return: set of blender objects which are roots of given objects
    :rtype: set[bpy.types.Object]
    """
    if not objects:
        objects = bpy.data.objects[0]
    roots = set()

    for o in objects:
        parent = o
        while parent.parent:
            parent = parent.parent
        roots.add(parent)

    return roots


def get_roots_from_collection(collection):
    """
    :param bpy.types.Collection collection:
    :return: object which are directly under the given collection, if it haves
    only collections as children, then it tries to find the first roots objets
    :rtype: list[bpy.types.Object]
    """
    roots = []
    to_visit = [collection]  # list[bpy.types.Collection]

    while not roots and to_visit:
        new_cols = []

        for col in to_visit:
            roots += [o for o in col.objects if not o.parent or col not in o.parent.users_collection]
            new_cols += col.children

        to_visit = new_cols

    if not roots:
        to_visit = [collection]  # list[bpy.types.Collection]
        while not roots and to_visit:
            new_cols = []

            for col in to_visit:
                roots += [o for o in col.objects if not o.parent]
                new_cols += col.children

            to_visit = new_cols

    return roots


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


def apply_pipeline_scale(objects, ext, export_origin, scale_info, apply_transform=True):
    """
    Apply the proper scale considering the export origin and the scale that has already been applied.
    Also see : https://www.notion.so/supamonks/Scale-Rescale-Burrow-Inter-DCC-82860f3a463449ea85028830b1ac4a1b
    :param apply_transform: Apply transforms (freeze transform for Maya guys)
    :param list objects: Objects imported which the scale will be apply
    :param str ext: Extension of the import (can be .abc, .fbx)
    :param str export_origin: Origin of the export (can be "Maya", "Blender", "Houdini"
    :param scale_info: Scale that has already been applied
    :return: Tuple of the scale and the list of objects
    :rtype: (float,list)
    """
    if ext == ".abc":
        if export_origin == "Maya":
            scale = 0.1 * (1 / scale_info)
        else:
            scale = 1 / scale_info
    if ext == ".fbx":
        if export_origin == "Maya":
            scale = 10 * (1 / scale_info)
        else:
            scale = 1 / scale_info

    apply_scale(object_list=objects, scale=(scale, scale, scale), apply_transform=apply_transform)
    return scale, objects


def apply_scale(object_list, scale, apply_transform=False):
    """
    Apply scale on all object of a list (and optionally apply the transform like the 'freeze transform' in Maya)
    :param object_list: List of object that will be scale
    :param (float,float,float) scale: Scale vector (x,y,z)
    :param (bool) apply_transform: Option that will apply definitively the scale
    :return: The object_list
    """
    for object in object_list:
        object.select_set(True)  # Select all object for operator apply transform
        object.scale = scale
    if apply_transform:
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    return object_list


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


def select_collection(collection_name):
    """
    Different than set_active_collection function.
    This function will select nothing if the collection doesn't exist.
    :param (str) collection_name: Collection that will be select.
    :return: True if it has found the collection, and false if not.
    """
    # Todo:  Investigate why it not select the collection properly
    for collection in bpy.context.view_layer.layer_collection.children:
        if collection.name == collection_name:
            bpy.context.view_layer.active_layer_collection = collection
            return True
    return False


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
    from smks_studio.flow.common.dcc_scripts.maya.naming import conform_object_name
    for mesh in meshes:
        # ForSetup:CTRL_BBKing_Arm.01 -> c_BBKing_Arm
        maya_name = conform_object_name(mesh.name.rsplit(':', 1)[-1].split('.', 1)[0])
        mesh["initial_name"] = maya_name.rsplit('.', 1)[0]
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
    for object in objects:
        if not object.data:
            continue
        if not object.type == 'MESH':
            continue
        normals = []
        for v in object.data.vertices:
            normals.append(v.normal)
        object.data.normals_split_custom_set_from_vertices(normals)


def get_camera(names):
    """
    Return the first camera found in the scene that match with names list or name
    :param names: Names of the camera to found in the scene
    :type names: (list/str)
    :return: Blender camera object
    """
    import fnmatch
    if not isinstance(names, list):
        names = [names]

    for name in names:
        for obj in bpy.data.objects:
            if obj.type == "CAMERA":
                camera = obj
                if fnmatch.fnmatch(camera.name, name):
                    return obj
    raise ValueError("Cannot find camera for names {}".format(names))


def get_file_outputs_as_dict():
    """
    Analyse compositing graph node and make a dict from OutputFile nodes describing all layers to
    get/write in the images
    :return: a dict associating Output nodes with theirs layers and properties
    result["File Output"] = dict(
        layers=dict(<image_layer>: <render_layer>),
        properties=dict(<prop_key>: <prop_value>)
    )
    :rtype: dict[str, dict]
    """
    outputs = dict()
    for node in bpy.context.scene.node_tree.nodes:
        if not isinstance(node, bpy.types.CompositorNodeOutputFile):
            continue
        layers = dict()
        view_layer = None

        # input has not valid name, we need to zip with layer_slots
        for input, layer in zip(node.inputs.values(), node.layer_slots.values()):
            if input.links:
                link = input.links[0]
                layers[layer.name] = link.from_socket.name
                view_layer = link.from_socket.node

        properties = dict()
        # list properties of format
        for attr in dir(node.format):
            value = getattr(node.format, attr)

            if not attr.startswith('_') and type(value) in (bool, str, int, float,):
                if not node.format.is_property_readonly(attr):
                    properties[attr] = value

        outputs[node.name] = dict(layers=layers,
                                  properties=properties,
                                  view_layer=view_layer.layer if view_layer else "")
    return outputs


def set_file_outputs_from_dict(file_outputs):
    """
    create file output nodes and connect them to the RenderLayers node
    from a dict generated by :py:func:`get_file_outputs_as_dict`
    :param dict[str, dict] file_outputs: file_outputs["File Output"] = dict(
        layers=dict(<image_layer>: <render_layer>),
        properties=dict(<prop_key>: <prop_value>)
    )
    """
    logger = logging.getLogger('kabaret.smks_studio.blender')

    scene = bpy.context.scene
    render_layers = None

    to_remove = []
    scene.use_nodes = True
    for node in scene.node_tree.nodes:
        if isinstance(node, bpy.types.CompositorNodeOutputFile):
            to_remove.append(node)
        if isinstance(node, bpy.types.CompositorNodeRLayers):
            to_remove.append(node)

    for node in to_remove:
        scene.node_tree.nodes.remove(node)

    for output_name, output_data in file_outputs.items():
        node = scene.node_tree.nodes.new("CompositorNodeOutputFile")
        node.name = output_name
        node.layer_slots.clear()

        view_layer = output_data.get("view_layer", "Master")
        render_layers = scene.node_tree.nodes.get(view_layer + "_Pass")
        if not render_layers:
            render_layers = scene.node_tree.nodes.new("CompositorNodeRLayers")
        render_layers.name = view_layer+"_Pass"
        render_layers.label = view_layer+"_Pass"
        render_layers.layer = view_layer

        for i, layer in enumerate(output_data['layers'].items()):
            file_layer, render_layer = layer
            node.layer_slots.new(file_layer)
            try:
                scene.node_tree.links.new(render_layers.outputs[render_layer], node.inputs[i])
            except KeyError:
                logger.warning("Cannot find Render Layer {} ({})".format(render_layer, file_layer))

        node.format.file_format = output_data['properties']['file_format']
        for key, value in output_data['properties'].items():
            setattr(node.format, key, value)


def get_user_cameras():
    cameras = []

    for obj in bpy.data.objects:
        if obj.type == "CAMERA":
            cameras.append(obj)

    return cameras


def set_active_camera(camera):
    bpy.context.scene.camera = camera


def set_range(start, end):
    bpy.context.scene.frame_start = start
    bpy.context.scene.frame_end = end


def replace_linked_collection(objects, new_filepath, root_collection=None):
    with bpy.data.libraries.load(filepath=new_filepath, link=True) as (data_src, data_dst):
        data_dst.collections = data_src.collections

    for obj in objects:
        if obj.is_instancer:
            name = obj.instance_collection.name
        elif root_collection:
            name = root_collection.name
        else:
            name = obj.users_collection[0].name

        name = re.sub(r".\d+$", ".001", name)

        tmp_col = next(col for col in data_dst.collections if name in col.name)
        try:
            bpy.context.scene.collection.children.link(tmp_col)

            if obj.is_instancer:
                obj.instance_collection = tmp_col
            else:
                obj.data = tmp_col.objects[re.sub(r".\d+$", ".001", obj.name)].data
        except:
            raise Exception
        finally:
            bpy.context.scene.collection.children.unlink(tmp_col)


def get_world_transformations(object):
    return object.location, object.rotation_euler, object.scale


def compare_transformations(transform_1, transform_2, epsilon=0.01):
    """
    :param transform_1: tuple of (translate, rotate, scale)
    :param transform_2: tuple of (translate, rotate, scale)
    :return: True if the two transforms are equal (according to an epsilon diff)
    """
    for i in range(3):
        diff = sum(abs(value_1 - value_2) for (value_1, value_2) in zip(transform_1[0], transform_2[0]))
        if diff > epsilon:
            return False
    return True


def get_viewports_shading_type():
    shading_type_list = []
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            shading_type_list.append(area.spaces[0].shading.type)
    return shading_type_list


def set_viewports_shading_type(shading_type_list):
    """
    Set viewports to shading type specify in a list.
    This function can be useful with the function get_viewports_shading_type.
    :param [str] shading_type_list: Must be 'RENDERED', 'MATERIAL', 'SOLID' or 'WIREFRAME'.
    The list must be at least longer than
    """
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces[0].shading.type = shading_type_list.pop(0)


def hide_collection(collection):
    """
    :param bpy.types.Collection collection:
    """
    collection.hide_render = True
    collection.hide_select = True
    collection.hide_viewport = True


def remove_all_in_collection(collection):
    """
    Remove the given collection and all its children
    :param collection: Collection to delete
    """
    for obj in collection.all_objects:
        bpy.data.objects.remove(obj)
    for child in collection.children:
        bpy.data.collections.remove(child)
    bpy.data.collections.remove(collection)


def get_drivers(obj):

    if not obj:
        return None

    anim = obj.animation_data
    if anim:
        return anim.drivers
    else:
        return None


def has_driver(obj, attr=None):
    drivers = get_drivers(obj)
    if not drivers:
        return False
    elif not attr and drivers:
        return True
    elif any(driver.data_path == attr for driver in drivers):
        return True
    else:
        return False


def get_driver_obj(obj, attr=None):
    drivers_list = []

    for driver in get_drivers(obj):
        if attr and not driver.data_path == attr:
            continue

        for variable in driver.driver.variables:
            for target in variable.targets:
                if attr:
                    return (target.id, target.data_path)
                else:
                    drivers_list.append((target.id, target.data_path))

    return drivers_list


def replace_drivers(objects, namespace):
    from .lighting import switch_material_slot

    driven_obj_list = []

    for obj in objects:
        if has_driver(obj):
            driven_obj_list.append(obj)

        for slot in obj.material_slots:
            mat = slot.material
            if has_driver(mat):
                mat = switch_material_slot(obj, mat, make_local=True)[0]
                driven_obj_list.append(mat)

    for driven_obj in driven_obj_list:
        all_drivers = get_drivers(driven_obj)
        # all_drivers_obj = get_driver_obj(driven_obj)

        int_id = get_id(namespace)

        for driver in all_drivers:
            for variable in driver.driver.variables:
                for target in variable.targets:
                    if target.id:
                        target_name = target.id.name.split('.', 0)[0]
                        new_driver_obj = None

                        for object in objects:
                            if object.name.startswith(target_name):
                                new_driver_obj = object
                                break

                        if new_driver_obj:
                            target.id = new_driver_obj


def switch_collection(objects, from_col, to_col):
    for obj in objects:
        to_col.objects.link(obj)
        from_col.objects.unlink(obj)


def exclude_selected_assets():
    from .lighting import set_layer_collection_visibility

    selection = selected_objects()
    collections = []
    for obj in selection:
        collection = get_asset_collection(obj)
        if collection:
            if collection not in collections:
                collections.append(collection)

    for col in collections:
        set_layer_collection_visibility(col.name, "exclude")


def select_all_asset_objects_from_selection():
    selection = selected_objects()
    all_collections_objects = []

    for obj in selection:
        collections_objects = get_all_objects_in_asset(obj)
        for col_obj in collections_objects:
            if col_obj not in all_collections_objects:
                all_collections_objects.append(col_obj)

    for obj in all_collections_objects:
        obj.select_set(True)


def get_all_objects_in_asset(object):

    asset_collection = get_asset_collection(object)

    asset_objects = []

    for obj in asset_collection.all_objects:
        if obj not in asset_objects:
            asset_objects.append(obj)

    return asset_objects


def get_all_objects_in_collection(collection):

    objects = []
    for obj in collection.children:
        objects.append(obj)

    return objects


def get_asset_collection(object):

    parent_collections = get_collections_hierarchy(object)
    for col in parent_collections:
        if col.get("reference_id"):
            return col

    return None


def get_all_assets_objects_in_scene():

    all_collections = bpy.context.scene.collections

    all_objects = []
    for col in all_collections:
        if col.get("reference_id"):
            all_objects.append(col.all_objects)

    return all_objects


def open_scene(filepath):

    bpy.ops.wm.open_mainfile(filepath=filepath)


def get_object_center(obj):
    from mathutils import Vector
    local_bbox_center = 0.125 * sum((Vector(b) for b in obj.bound_box), Vector())
    global_bbox_center = obj.location + local_bbox_center

    return global_bbox_center


def copy_position(source, target):
    from . import alembic

    if source.type == "MESH" and alembic.have_alembic(source):
        for frame in range(bpy.context.scene.frame_start, bpy.context.scene.frame_end + 1):
            bpy.context.scene.frame_current = frame

            bpy.context.evaluated_depsgraph_get()
            pos = get_object_center(source)

            target.location = pos
            target.keyframe_insert(data_path="location")

    else:
        cstr = target.constraints.new("COPY_TRANSFORMS")
        cstr.target = source


def exclude_from_view_layers(view_layers):

    selection = selected_objects()

    for view_layer in view_layers:
        view_layer_col = bpy.data.collections[view_layer]
        exclude_col = None
        exclude_col_name = "EXCLUDE_{}".format(view_layer.upper())

        for col in bpy.data.collections:
            if col.name == exclude_col_name:
                exclude_col = bpy.data.collections[exclude_col_name]

        if not exclude_col:
            exclude_col = bpy.data.collections.new(exclude_col_name)
            view_layer_col.children.link(exclude_col)

        for obj in selection:
            try:
                bpy.data.collections[exclude_col_name].objects.link(obj)
            except:
                continue
            try:
                bpy.data.collections[view_layer].objects.unlink(obj)
            except:
                continue

        vl = bpy.context.scene.view_layers[view_layer]
        exclude_lc = find_layer_collection(exclude_col.name, view_layer=vl)
        exclude_lc.exclude = True


def remove(to_delete, trash=True):
    if not isinstance(to_delete, (list, set)):
        to_delete = [to_delete]

    if trash:
        trash_collection = create_collection("_TRASH.001")
        for object in to_delete:
            object.name = "_" + object.name
            for object_collection in list(object.users_collection):
                object_collection.objects.unlink(object)
            trash_collection.objects.link(object)
        for layer in bpy.context.scene.view_layers:
            try:
                layer.layer_collection.children['_TRASH.001'].exclude = True
            except KeyError:
                pass
    else:
        for obj in to_delete:
            bpy.data.objects.remove(obj)


def get_asset_transforms(blender_asset):
    import math

    radian_to_degrees = 180.0/math.pi
    btranslation = list(blender_asset.matrix_world.to_translation())
    brotation = [r*radian_to_degrees for r in list(blender_asset.matrix_world.to_euler('XZY'))]
    bscale = list(blender_asset.matrix_world.to_scale())

    return {
        'translation': [btranslation[0], btranslation[1], btranslation[2]],
        'rotation': [brotation[0], brotation[1], brotation[2]],
        'scale': [bscale[0], bscale[1], bscale[2]],
    }


def lock_transforms(object):
    """
    Lock transforms of the given blender objects
    """
    object.lock_location = [False, False, False]
    object.lock_rotation = [False, False, False]
    object.lock_scale = [False, False, False]
