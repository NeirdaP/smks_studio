import maya.cmds as cmds
import pymel.core as pm


def to_check_list():
    to_check = {
        "Output": [
            {"Sets Output": sets_output_fnc}
        ],
        "Nomenclature": [
            {"Homonyms": homonyms_fnc},
            {"Shapes Names": shapes_names_fnc}
        ],
        "Topology": [
            {"Triangles / Ngons": triangle_and_ngon_check_fnc},
            {"Stars": star_check_fnc}
        ]
    }

    return to_check


def sets_output_fnc():
    """
    Check for existing and valid sets output.
    """
    output_set = cmds.ls('*_output*', type="objectSet")
    if output_set is not None and not output_set:
        print("Output set doesn't exist")
        return False
    else:
        node = cmds.listRelatives(output_set[0], children=True)
        if node:
            print("Check OK")
            return True
        else:
            print("Output set is empty")
            return False


def homonyms_fnc():
    """
    Check for similar object name in the scene.
    """
    object_select = cmds.ls(long=True, geometry=True)
    short_name_nodes = [node.split("|")[-2] for node in object_select]
    duplicated = dict()

    for transforms in range(len(object_select)):
        index = short_name_nodes[transforms]
        if short_name_nodes.count(index) > 1:
            if not duplicated.get(index, None):
                duplicated[index] = list()
            duplicated[index].append(object_select[transforms])

    print(duplicated)
    return duplicated


def shapes_names_fnc():
    """
    Checks for shapes that doesn't math the direct parent's name.
    """
    shapes_select = cmds.ls(long=True, geometry=True)
    short_name_transforms = [node.split("|")[-2] for node in shapes_select]
    short_name_shapes = [node.split("|")[-1] for node in shapes_select]
    different = list()

    for transform in short_name_transforms:
        transform_to_shape = "{}Shape".format(transform)
        if short_name_shapes[short_name_transforms.index(transform)] != transform_to_shape:
            different.append(shapes_select[short_name_transforms.index(transform)])

    print(different)
    return different


def triangle_and_ngon_check_fnc():
    """
    Check for all mesh if faces are triangles or Ngons.
    """
    all_mesh = cmds.ls(type="mesh", visible=True)
    triangle_set = pm.sets(name="triangle", empty=True, size=True)
    ngon_set = pm.sets(name="ngon", empty=True, size=True)
    triangle_number = 0
    ngon_number = 0

    for mesh in all_mesh:
        triangle_number = triangle_number + triangles_in_a_mesh(triangle_set, mesh)
        ngon_number = ngon_number + ngons_in_a_mesh(ngon_set, mesh)

    if triangle_number == 0:
        pm.delete(triangle_set)
    else:
        print("There {is_are} {tris} triangle{s} in the scene, please check the set.".format(is_are="are" if triangle_number > 1 else "is",
                                                                                             tris=triangle_number,
                                                                                             s="s" if triangle_number > 1 else ""))

    if ngon_number == 0:
        pm.delete(ngon_set)
    else:
        print("There {is_are} {ngon} Ngon{s} in the scene, please check the set.".format(is_are="are" if ngon_number > 1 else "is",
                                                                                         ngon=ngon_number,
                                                                                         s="s" if ngon_number > 1 else ""))

    if triangle_number + ngon_number == 0:
        print("Check OK")


def triangles_in_a_mesh(set_name, mesh):
    """
    Check all faces of a mesh and add in set which are triangles (only  edges).
    """
    result = 0
    cmds.select(mesh)
    for i in range(cmds.polyEvaluate(f=True)):
        face = "{}.f[{}]".format(mesh, i)
        cmds.select(face)
        if (len(pm.polyInfo(fe=True)[0].split()) - 2) == 3:
            set_name.add(face)
            result = result + 1

    return result


def ngons_in_a_mesh(set_name, mesh):
    """
    Check all faces of a mesh and add in set which are Ngons (more than 4 edges).
    """
    result = 0
    cmds.select(mesh)
    for i in range(cmds.polyEvaluate(f=True)):
        face = "{}.f[{}]".format(mesh, i)
        cmds.select(face)
        if (len(pm.polyInfo(fe=True)[0].split()) - 2) > 4:
            set_name.add(face)
            result = result + 1

    return result


def star_check_fnc():
    """
    List of all vertices bind to 6 or more edges.
    """
    all_mesh = cmds.ls(type="mesh", visible=True)
    stars_set = pm.sets(name="star", empty=True, size=True)
    star_number = 0

    for mesh in all_mesh:
        cmds.select(mesh)
        for i in range(cmds.polyEvaluate(f=True)):
            vertex = "{}.vtx[{}]".format(mesh, i)
            cmds.select(vertex)
            if (len(pm.polyInfo(ve=True)[0].split()) - 2) > 5:
                stars_set.add(vertex)
                star_number = star_number + 1

    if star_number == 0:
        pm.delete(stars_set)
        print("Check OK")
    else:
        print("There {is_are} {star} star{s} in the scene, please check the set.".format(is_are="are" if star_number > 1 else "is",
                                                                                         star=star_number,
                                                                                         s="s" if star_number > 1 else ""))
