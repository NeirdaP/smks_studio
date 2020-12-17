import bpy
from mathutils import Vector

from . import utils

MINUS_X_LIMIT = -18
X_LIMIT = 18

MINUS_Z_LIMIT = -7.8
Z_LIMIT = 12.6

BASE_SCALE = 1


def get_object_from_name(objectName):
    """
    Get the blender object from the input name

    :param objectName: Name of the object we want to use
    :type objectName: String
    :return: Blender object
    :rtype: BlendDataObjects
    """
    obj = bpy.data.objects[objectName]

    return obj


def select_meshes_from_collection(col):
    """
    select all MESHES in collection recursively

    :param col: Collection object
    :type col: BlendDataObjects
    """
    for obj in col.all_objects:
        if obj.type == 'MESH':
            obj.select_set(True)
        else:
            obj.select_set(False)


def get_coordinates_from_selection():
    """
    Get the coordinates of the vertices of every object in selection

    :return: list of vertices coordinates
    :rtype: list
    """
    coordinates = []

    for obj in bpy.context.selected_objects:
        if obj.type == "MESH":
            if obj.data and obj.data.vertices:
                coordinates += [vertex.co for vertex in obj.data.vertices]

    return coordinates


def location(coordinates, returnSum=True):
    """
    convert coordinates into coordinates, via bounds() function.

    :param coordinates: list of vertices coordinates
    :type coordinates: list
    :param returnSum: whether or not you want to put the x, y, z values into the bounds() function
    :type returnSum: Boolean (default is True)
    :return bbox_location: position of the group of meshes
    :rtype: list (x, y, z)
    """
    x = [vertex.x for vertex in coordinates]
    y = [vertex.y for vertex in coordinates]
    z = [vertex.z for vertex in coordinates]

    if returnSum is False:
        return x, y, z
    else:
        if not x or not y or not z:
            return 0, 0, 0
        bbox_location = sum(bounds(x, y, z), Vector()) / len(bounds(x, y, z))

    return bbox_location


def bounds(x, y, z):
    """
    transform input values [x, y, z] into a Vector.
    Uses mathutils.Vector

    :param x: list of all x positions
    :type x: list
    :param y: list of all y positions
    :type y: list
    :param z: list of all z positions
    :type z: list
    :return: list of all 8 Vectors needed to get the bounding box
    :rtype: list
    """
    return [
        Vector((min(x), min(y), min(z))),
        Vector((min(x), min(y), max(z))),

        Vector((min(x), max(y), min(z))),
        Vector((min(x), max(y), max(z))),

        Vector((max(x), min(y), min(z))),
        Vector((max(x), min(y), max(z))),

        Vector((max(x), max(y), min(z))),
        Vector((max(x), max(y), max(z))),
    ]


def move_object_to_position(obj, pos):
    """
    movie the input object into given position

    :param obj: blender object to move
    :type obj: BlendDataObjects
    :param pos: position [x, y, z] to move the obj to.
    :type pos: list
    """
    obj.location = Vector(pos)


def get_bbox_min_and_max(x, y, z):
    """
    get the min and max value from bbox
    :param x: list of x values
    :type x: list
    :param y: list of y values
    :type y: list
    :param z: list of z values
    :type z: list
    :return: list of all six min and max values for x, y and z axes
    :rtype: list
    """
    min_x, min_y, min_z = Vector((min(x), min(y), min(z)))
    max_x, max_y, max_z = Vector((max(x), max(y), max(z)))

    return [min_x, min_z, max_x, max_z, min_y, max_y]


def scale_cam_circle(camCircle, scaleValue):
    """
    scale the camCircle asset to the scale value
    :param camCircle: camCircle object from render scene
    :type camCircle: BlendDataObjects
    :scaleValue: value to apply to the object scale
    :type scaleValue: float
    """
    obj = get_object_from_name(camCircle.name)
    utils.set_object_as_current(obj)
    obj.scale[0] = scaleValue
    obj.scale[1] = scaleValue
    obj.scale[2] = scaleValue


def deselect_all():
    """
    simply unselect every selected object
    """
    for obj in bpy.context.selected_objects:
        obj.select_set(False)


def get_circle_scale_value(bbox):
    """
    search for the right scale value to apply to camera controller depending on the input bbox.
    :param bbox: the bbox x, y, and z min and max values
    :type bbox: list
    """
    distance_x = abs(bbox[0] - bbox[2])
    distance_y = abs(bbox[4] - bbox[5])
    distance_z = abs(bbox[1] - bbox[3])

    # Uses GLOBAL vars
    min_limit = MINUS_X_LIMIT
    max_limit = X_LIMIT

    # Search for the side of the bounding box we will be using for define the scale
    # the width can be determined from the x or y value
    distance = distance_x

    if distance_y > distance_x:
        distance = distance_y

    # If the z is used, need to change the min and max limits to the height, using the Z values.
    if distance_z > distance:
        distance = distance_z
        min_limit = MINUS_Z_LIMIT
        max_limit = Z_LIMIT

    distance_base = abs(min_limit - max_limit)

    scale_multiplier = BASE_SCALE / distance_base

    current_scale = distance * scale_multiplier

    return current_scale


def move_ref_into_frame(bbox):
    """
    move the rabbid reference into frame for size ref
    :param bbox: main object bounding box
    :type bbox: list
    """
    rabbidRef = get_object_from_name('TRN:MSH_rabbidScaleRef')
    ref_min_x = rabbidRef.bound_box[0][0]
    ref_max_x = rabbidRef.bound_box[-1][0]

    ref_size = abs(ref_min_x - ref_max_x)

    move_object_to_position(rabbidRef, [(bbox[0] - (ref_size / 2)), 0, 0])


def adjust_turn_camera_to_meshes(meshes, additive_scale=0.3):
    """
    expect "TRN:CTRL_camCircle" controller and RN:CTRL_camTarget transform
    :param asset: asset to get in the camera view
    """
    camCircle = get_object_from_name('TRN:CTRL_camCircle')
    scale_cam_circle(camCircle, 1)
    deselect_all()

    camObject = get_object_from_name('TRN:CTRL_camTarget')

    utils.select(meshes)
    coordinates = get_coordinates_from_selection()
    origin = location(coordinates)

    move_object_to_position(camObject, origin)

    x, y, z = location(coordinates, returnSum=False)

    if not x or not y or not z:
        print("The coordinates of %r are not valid" % meshes)
        return
    bbox_frame = get_bbox_min_and_max(x, y, z)

    scale_value = get_circle_scale_value(bbox_frame)
    scale_value = scale_value + additive_scale * scale_value

    scale_cam_circle(camCircle, scale_value)

    move_ref_into_frame(bbox_frame)
