import bpy


def get_object_from_name(objectName):
    """
    Get the blender object from the input name

    :param objectName: Name of the object we want to use
    :type objectName: string
    :return: Blender object
    :rtype: BlendDataObjects
    """
    obj = bpy.data.objects[objectName]

    return obj


def get_bounding_box_from_obj(obj):



def execute_in_blender():
    camObject = get_object_from_name('TRN:CTRL_camTarget')
    print(camObject.type)


if __name__ == '__main__':
    execute_in_blender()