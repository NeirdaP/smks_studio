import logging
import os
import bpy


REPLACE_IF_EXISTS = 1
UPDATE_IF_EXISTS = 2
RENAME_IF_EXISTS = 3
SKIP_IF_EXISTS = 4


def get_cache_file(filepath):
    """
    :rtype: bpy.types.CacheFile
    """
    filepath = os.path.abspath(filepath)
    for cache_file in bpy.data.cache_files:
        if os.path.abspath(cache_file.filepath) == filepath:
            return cache_file
    return None


def create_cache_file(filepath):
    """
    create an alembic file cache object

    :param filepath: alembic filepath
    :return file_cache object: the created cache file
    """

    # Check if exists
    cache_file = get_cache_file(filepath)
    if cache_file:
        return cache_file

    bpy.ops.cachefile.open(filepath="00.abc")  # use first "00.abc" to find it quickly
    cache_file = get_cache_file("00.abc")
    cache_file.filepath = filepath
    cache_file.name = os.path.basename(filepath)

    # Init cache file for listing objects path
    obj = bpy.data.objects.get('__abc__')
    if not obj:
        obj = bpy.data.objects.new('__abc__', None)
    c = obj.constraints.new('TRANSFORM_CACHE')
    c.cache_file = cache_file
    bpy.context.view_layer.update()
    bpy.data.objects.remove(obj)

    return cache_file


def assign_alembic_to_objects(obj_list, alembic_filepath, is_match, mode="modifier", **kwargs):
    """
    Assign an alembic to a list of objects
    :param obj_list: a list of blender object on which apply the mesh sequence cache
    :param alembic_filepath: alembic filepath to import
    :param is_match: the function to see if alembic object path match with the current object
    :param mode: "modifier" or "constraint"
    :param read_data: which data will be used by alembic The value can be VERT, POLY, UV and COLOR
    :return bool: true if succeeded
    """

    from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils

    cache_file = create_cache_file(alembic_filepath)
    if not cache_file:
        return False

    logger = logging.getLogger("kabaret.smks_studio.blender")

    for obj in obj_list:
        try:
            obj_path = next(abc_obj_path for abc_obj_path in cache_file.object_paths if is_match(obj, abc_obj_path))
        except StopIteration:
            try:
                maya_name = obj["maya_name"]
            except KeyError:
                logger.warning("Cannot find {} (no maya_name)".format(obj))
            else:
                logger.warning("Cannot find {} ({})".format(obj, maya_name))
            continue

        if mode == "modifier" and obj.type in ("CURVE", "MESH"):
            modifier = obj.modifiers.new(name="MeshSequenceCache", type='MESH_SEQUENCE_CACHE')
        elif mode == "constraint" and obj.type in ("CURVE", "MESH", "EMPTY"):
            for constraint in obj.constraints:  # Clean TRANSFORM_CACHE constraint before
                if not constraint.type == "TRANSFORM_CACHE":
                    continue
                obj.constraints.remove(constraint)
            modifier = obj.constraints.new("TRANSFORM_CACHE")
        else:
            continue

        modifier.cache_file = cache_file
        modifier.object_path = obj_path.path

        for kw, value in kwargs.items():
            try:
                setattr(modifier, kw, value)
            except:
                setattr(cache_file, kw, value)

        # move modifier to top
        if mode == "modifier":
            modifiers = list()
            for modifier in obj.modifiers.values():
                if modifier.name == "MeshSequenceCache":
                    break
                attrs = dict()
                for attr in dir(modifier):
                    if attr == 'type':
                        continue
                    if not attr.startswith('_') and type(getattr(modifier, attr)) in (bool, str, int, float,):
                        if not modifier.is_property_readonly(attr):
                            attrs[attr] = getattr(modifier, attr)
                modifiers.append(dict(
                    name=modifier.name,
                    type=modifier.type,
                    attrs=attrs
                ))
                obj.modifiers.remove(modifier)

            for existing in modifiers:
                modifier = obj.modifiers.new(name=existing["name"], type=existing["type"])
                for key, value in existing["attrs"].items():
                    try:
                        setattr(modifier, key, value)
                    except Exception as e:
                        print(e)

        # freeze transforms because anim cache already set its own transforms and could
        # be in conflict with original transforms (e.g. if rotation is not null, normals
        # will be flipped)
        try:
            blender_utils.freeze_transforms([obj])
        except RuntimeError as e:
            logger.warning("Cannot freeze object {}: {}".format(obj, e))
            blender_utils.clean_transforms([obj])
    return True


def load_new_filecache(objects, new_abc_filepath=None):
    """
    Replace all alembic by new version

    :param objects: all objects to update alembic
    :param new_abc_filepath: new alembic filepath
    :return: list of caches changed
    """

    changed = []

    all_abc = [m for obj in objects for m in obj.modifiers
               if m.type == "MESH_SEQUENCE_CACHE"]

    for abc in all_abc:

        # get all original alembic attributes
        current_read_data = abc.read_data
        current_object_path = abc.object_path

        new_cache_file = create_cache_file(new_abc_filepath)
        abc.cache_file = new_cache_file
        abc.object_path = current_object_path
        abc.read_data = current_read_data

        if new_cache_file.name not in changed:
            changed.append(new_cache_file.name)

    return changed


def forced_update_alembic(object):
    """
    Change the alembic's version from the VALID to HEAD

    :param object: object to update alembic
    :return: list of modifiers changed
    """

    if 'MeshSequenceCache' not in object.modifiers:
        print('This element does not have any alembic')
        return False

    # Get the cache_file to update and the folder where every versions are
    cache = object.modifiers["MeshSequenceCache"].cache_file
    changed_elements = []

    head_cache_path = cache.filepath.replace(".VALID.abc", ".HEAD.abc")
    head_file = head_cache_path.split('\\')[-1]

    if cache.name == head_file:
        print("You already have the last version !")
        return False

    # Create the last version alembic's cache
    if not os.path.basename(head_cache_path) in bpy.data.cache_files:
        bpy.ops.cachefile.open(filepath=head_cache_path)

    # Update timeline
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)

    # Get the new cache and clear it
    last_version_cache = get_cache_file(head_cache_path)
    last_version_cache.user_clear()

    # Get the collection of every elements of the asset
    collection = object.users_collection[0]
    for child in collection.all_objects:
        # Change the cache of every mesh with 'MeshSequenceCache' modifier
        if "MeshSequenceCache" in child.modifiers:
            child.modifiers["MeshSequenceCache"].cache_file = last_version_cache
            changed_elements.append(child.modifiers["MeshSequenceCache"])

    # Clear users of old cache files
    cache.user_clear()

    # Purge all cache files that are not used
    bpy.data.orphans_purge()

    # Update timeline and permit blender to fix problem of cache files
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)

    # Return updated modifiers 'MeshSequenceCache'
    return changed_elements


def update_if_has_alembic(collection):
    for obj in collection.all_objects:
        for stack in obj.modifiers.values():
            if stack.type == 'MESH_SEQUENCE_CACHE':
                changed_elements = forced_update_alembic(obj)
                return changed_elements


def set_back_alembic_to_valid(list_changed_elements):
    """
    Change the alembic's version from the HEAD to VALID

    :param list_changed_elements: list of modifiers changed
    """
    for elements in list_changed_elements:
        if not elements:
            print('No elements to update for this asset')
            continue

        old_path = elements[0].cache_file.filepath

        # Get valid alembic path
        cache_path = old_path.replace("HEAD.abc", "VALID.abc")

        if not (os.path.basename(cache_path) in bpy.data.cache_files):
            bpy.ops.cachefile.open(filepath=cache_path)

            # Update timeline and permit blender to fix problem of cache files
            bpy.context.scene.frame_set(bpy.context.scene.frame_current)

        # Get the valid cache and clear it
        cache = get_cache_file(cache_path)
        cache.user_clear()

        # Update cache in every modifier of the element
        for modifier in elements:
            modifier.cache_file = cache

        bpy.data.orphans_purge()

        # Update timeline and permit blender to fix problem of cache files
        bpy.context.scene.frame_set(bpy.context.scene.frame_current)


def have_alembic(objects):
    try:
        iter(objects)
    except TypeError:
        objects = [objects]

    for obj in objects:
        for stack in obj.modifiers.values() + obj.constraints.values():
            if stack.type == 'MESH_SEQUENCE_CACHE' or stack.type == 'TRANSFORM_CACHE':
                return True

    return False


def remove_abc(objects):

    if not isinstance(objects, list):
        objects = [objects]

    for obj in objects:
        for stack in obj.modifiers.values():
            if stack.type == 'MESH_SEQUENCE_CACHE':
                obj.modifiers.remove(stack)

        for stack in obj.constraints.values():
            if stack.type == 'TRANSFORM_CACHE':
                obj.constraints.remove(stack)


def import_alembic(alembic_path, namespace="", if_exists_behavior=UPDATE_IF_EXISTS, **kwargs):
    """
    TODO: handle if_exists_behavior parameter
    :param alembic_path:
    :param namespace:
    :param if_exists_behavior:
    :param kwargs: bpy.ops.wm.alembic_import additional parameters
    :return: imported objects
    """
    from .utils import create_collection, set_active_collection

    cache_file = create_cache_file(alembic_path)

    if namespace:
        collection = create_collection(namespace)
    else:
        collection = bpy.context.collection
    set_active_collection(collection.name)

    if not cache_file:
        cache_file = create_cache_file(alembic_path)

    bpy.ops.wm.alembic_import(filepath=alembic_path, relative_path=False, **kwargs)
    return bpy.context.selected_objects
