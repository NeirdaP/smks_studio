import bpy
from mathutils import Vector

MINUS_X_LIMIT = -10.8
X_LIMIT = 10.55

MINUS_Z_LIMIT = -3.64
Z_LIMIT = 8.43

Z_BASE = -48.71

"""
BASE_E = [-10.8, 0, 8.43]
BASE_F = [10.55, 0, 8.43]
BASE_G = [10.55, 0, -3.64]
BASE_F = [-10.8, 0, -3.64]
"""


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


def get_collection_from_name(name):
    """
    Get blender collection from name

    :param name: Name of the object we want to use
    :type name: String
    :return: Blender collection
    :rtype: BlendDataObjects
    """
    col = bpy.data.collections[name]
    return col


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


def camera_frame(scene, cam):
    """
    Return planes in world-space which represent the camera view bounds.

    :param scene: camera.view_frame need a blender scene for some reason
    :type scene: BlendDataScene
    :param cam: camera we want the frame to be listed
    :type cam: BlendDataObjects
    :return: position of the 4 angles of camera frame
    :rtype: list
    """
    camera = cam.data
    # normalize to ignore camera scale
    matrix = cam.matrix_world.normalized()
    frame = [matrix @ v for v in camera.view_frame(scene=scene)]

    return frame


def get_bbox_min_and_max(x, y, z):
    min_x, min_y, min_z = Vector((min(x), min(y), min(z)))
    max_x, max_y, max_z = Vector((max(x), max(y), max(z)))

    return [min_x, min_z, max_x, max_z]


def adjust_target_frame_box_to_ctrl_scale(frame):
    # frame_min_x = Vector(frame[-1])[0]
    # print('frame_min_x : ', frame_min_x)
    # frame_max_x = Vector(frame[1])[0]
    # print('frame_max_x : ', frame_max_x)
    # frame_min_z = Vector(frame[1])[2]
    # print('frame_min_z : ', frame_min_z)
    # frame_max_z = Vector(frame[-1])[2]
    # print('frame_max_z : ', frame_max_z)

    z = Vector(frame[-1])[1]
    # print('ZZZZZZ : ', z)

    target_frame_min_x = (MINUS_X_LIMIT * z / Z_BASE)
    # print('target_frame_min_x : ', target_frame_min_x)
    target_frame_max_x = (X_LIMIT * z / Z_BASE)
    # print('target_frame_max_x : ', target_frame_max_x)
    target_frame_min_z = (MINUS_Z_LIMIT * z / Z_BASE)
    # print('target_frame_min_z : ', target_frame_min_z)
    target_frame_max_z = (X_LIMIT * z / Z_BASE)
    # print('target_frame_max_z : ', target_frame_max_z)

    return [target_frame_min_x, target_frame_min_z, target_frame_max_x, target_frame_max_z]


def is_bbox_in_target_frame(bbox_frame, target_frame):
    isTrue = False

    scaleValue = 1
    # while True:
    print(target_frame[0], '<', bbox_frame[0], '<', bbox_frame[2], '<', target_frame[2])
    print(target_frame[1], '<', bbox_frame[1], '<', bbox_frame[3], '<', target_frame[3])
    if target_frame[0] < bbox_frame[0] and bbox_frame[2] < target_frame[2] and target_frame[1] < bbox_frame[1] and \
            bbox_frame[3] < target_frame[3]:
        isTrue = True

    print(isTrue)
    return isTrue
    # obj = get_object_from_name(camCircle.name)
    # obj.select_set(True)
    # bpy.ops.transform.resize(value=(scaleValue, scaleValue, scaleValue))
    # camCircle.scale(scaleValue)
    # scaleValue += 1.05

    # else:
    #     print('marche pas')
    #     break


def scale_cam_circle(camCircle, scaleValue):
    obj = get_object_from_name(camCircle.name)
    obj.select_set(True)
    bpy.ops.transform.resize(value=(scaleValue, scaleValue, scaleValue))


def deselect_all():
    for obj in bpy.context.selected_objects:
        obj.select_set(False)


def execute(scaleValue):
    print('=============================================')

    deselect_all()

    camObject = get_object_from_name('TRN:CTRL_camTarget')
    camCircle = get_object_from_name('TRN:CTRL_camCircle')

    col = get_collection_from_name('test')
    select_meshes_from_collection(col)

    coordinates = get_coordinates_from_selection()
    origin = location(coordinates)

    move_object_to_position(camObject, origin)
    scene = bpy.context.scene
    cam = bpy.data.objects['CAM_LOOKDEV_TURN:CAM_main']

    frame = camera_frame(scene, cam)

    x, y, z = location(coordinates, returnSum=False)

    bbox_frame = get_bbox_min_and_max(x, y, z)

    target_frame = adjust_target_frame_box_to_ctrl_scale(frame)

    scale_cam_circle(camCircle, 1.05)

    while is_bbox_in_target_frame(bbox_frame, target_frame) is False:
        execute(1.85)
    else:
        execute(1.05)


if __name__ == '__main__':
    execute()
