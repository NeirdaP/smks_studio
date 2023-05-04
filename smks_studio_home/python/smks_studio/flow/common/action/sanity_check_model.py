import maya.cmds as cmds
import pymel.core as pm

<<<<<<< HEAD
=======
DEFAULT_LOG = "No log to show..."

>>>>>>> 7a3354aed9f3732f153c3c380d7215c63a2b7957

def to_check_list():
    to_check = {
        "Output": [
            {"Sets Output": [sets_output_fnc, "Tooltip :\nCheck for existing and valid set output in the scene."]}
        ],
        "Nomenclature": [
<<<<<<< HEAD
            {"Homonyms": [homonyms_fnc, "Tooltip :\nCheck for similar named object in the scene."]},
            {"Shapes Names": [shapes_names_fnc, "Tooltip :\nCheck that the shape names correspond to their parent transforms."]}
=======
            {"Homonyms": [homonyms_fnc, DEFAULT_LOG]},
            {"Shapes Names": [shapes_names_fnc, DEFAULT_LOG]},
            {"Hierarchy": [rig_hierarchy_fnc, DEFAULT_LOG]},
            {"Root Group": [root_group_fnc, DEFAULT_LOG]}
>>>>>>> 7a3354aed9f3732f153c3c380d7215c63a2b7957
        ],
        "Topology": [
            {"Triangle": [triangle_fnc, "Tooltip :\nCheck for any triangles in the objects that are marked for export."]},
            {"Ngon": [ngon_fnc, "Tooltip :\nCheck for any Ngons in the objects that are marked for export."]},
            {"Stars": [stars_fnc, "Tooltip :\nCheck for any stars (vertex with 6 connections or more) in the objects that are marked for export."]}
        ],
        "Rig": [
<<<<<<< HEAD
            {"Hierarchy": [rig_hierarchy_fnc, "Tooltip :\nCheck existence of groups and if there is the require hierarchy."]},
            {"Controller": [all_controller_in_at_least_one_set_fnc, "Tooltip :\nCheck if all controllers are present in at least one set."]},
            {"Rotate order": [check_rotate_order_fnc, "Tooltip :\nCheck for all controllers if there are not keyable or locked but visible in the channel box."]}
=======
            {"Controller": [all_controller_in_at_least_one_set_fnc, DEFAULT_LOG]},
            {"Rotate order": [check_rotate_order_fnc, DEFAULT_LOG]}
>>>>>>> 7a3354aed9f3732f153c3c380d7215c63a2b7957
        ]
    }

    return to_check


def filtered_check_list(sanity_checks_for_section):
    to_check = {
        "Output": [
            {"Sets Output": [sets_output_fnc, DEFAULT_LOG]}
        ],
        "Nomenclature": [
            {"Homonyms": [homonyms_fnc, DEFAULT_LOG]},
            {"Shapes Names": [shapes_names_fnc, DEFAULT_LOG]},
            {"Root group": [root_group_fnc, DEFAULT_LOG]},
            {"Hierarchy": [rig_hierarchy_fnc, DEFAULT_LOG]}
        ],
        "Topology": [
            {"Triangle": [triangle_fnc, DEFAULT_LOG]},
            {"Ngon": [ngon_fnc, DEFAULT_LOG]},
            {"Stars": [stars_fnc, DEFAULT_LOG]}
        ],
        "Rig": [
            {"Controller": [all_controller_in_at_least_one_set_fnc, DEFAULT_LOG]},
            {"Rotate order": [check_rotate_order_fnc, DEFAULT_LOG]}
        ]
    }
    result = {}
    for check_type in to_check:
        list_sanity = []
        for index in range(len(to_check[check_type])):
            sanity_check = {k: v for k, v in to_check[check_type][index].items() if k in sanity_checks_for_section}
            if len(sanity_check) > 0:
                list_sanity.append(sanity_check)
                if len(list_sanity) > 0:
                    result[check_type] = list_sanity
    return result


def new_set(set_name):
    """
    Remove existing set and create an empty set
    """
    if pm.objExists(set_name):
        pm.delete(set_name)
    return pm.sets(name=set_name, empty=True)


def transform_list_to_set(set_name, list):
    """
    Transform a list to a set and return if this list is not empty
    """
    set = new_set(set_name)
    if len(list) > 0:
        for elem in list:
            set.add(elem)
        return True
    else:
        return False


def check_set_output(name_set):
    """
    Check for existing and valid sets output named name_set.
    """
    output_set = cmds.ls(name_set, type="objectSet")
    if output_set is not None and not output_set:
        return -1
    else:
        node = cmds.listRelatives(output_set[0], children=True)
        if node:
            return 1
        else:
            print("*{} is empty".format(name_set))
            return 0


def sets_output_fnc():
    """
    Check for existing and valid at least sets output.
    """
    from smks_studio.flow.burrow.project.asset.rig import MayaPosingOutputAlembic
    from smks_studio.flow.burrow.project.asset.rig import MayaAdditionalOutputAlembic
    from smks_studio.flow.burrow.project.asset.rig import RigModAlembic

    output_set_name = ['*' + MayaPosingOutputAlembic.SET_SUFFIX,
                       '*' + MayaAdditionalOutputAlembic.SET_SUFFIX,
                       '*' + RigModAlembic.SET_SUFFIX]
    result = 1
    for name in output_set_name:
        check = check_set_output(name)
        if check > 0:
            print("check OK")
            return True
        else:
            result *= check
    if result == 0:
        print("Output set is empty")
    else:
        print("Output set doesn't exist")
    return False


def homonyms_fnc():
    """
    Check for similar object name in the scene.
    """
    object_select = cmds.ls(long=True, geometry=True)
    short_name_nodes = [node.split("|")[-2] for node in object_select]
    duplicated = dict()

    homonyms_set = new_set("check_homonyms")

    for transforms in range(len(object_select)):
        index = short_name_nodes[transforms]
        if short_name_nodes.count(index) > 1:
            if not duplicated.get(index, None):
                duplicated[index] = list()
            duplicated[index].append(object_select[transforms])

    if not duplicated:
        pm.delete(homonyms_set)
    else:
        for object_list in duplicated.values():
            for item in object_list:
                homonyms_set.add(item)

    print(duplicated)
    return duplicated


def shapes_names_fnc():
    """
    Checks for shapes that doesn't match the direct parent's name.
    """
    shapes_select = cmds.ls(long=True, geometry=True)
    short_name_transforms = [node.split("|")[-2] for node in shapes_select]
    short_name_shapes = [node.split("|")[-1] for node in shapes_select]
    different = list()

    shapes_names_set = new_set("check_shapes_names")

    for transform in short_name_transforms:
        transform_to_shape = "{}Shape".format(transform)
        if short_name_shapes[short_name_transforms.index(transform)] != transform_to_shape:
            different.append(shapes_select[short_name_transforms.index(transform)])

    if not different:
        pm.delete(shapes_names_set)
    else:
        for item in different:
            shapes_names_set.add(item)

    print(different)
    return different


def triangle_fnc():
    """
    Check all faces of a mesh and add in set which are triangles.
    """
    all_mesh = cmds.ls(type="mesh", visible=True)
    triangle_set = []
    triangle_number = 0

    for mesh in all_mesh:
        cmds.select(mesh)
        for i in range(cmds.polyEvaluate(f=True)):
            face = "{}.f[{}]".format(mesh, i)
            cmds.select(face)
            if (len(pm.polyInfo(fe=True)[0].split()) - 2) == 3:
                triangle_set.append(face)
                triangle_number += 1

    there_are_triangles = transform_list_to_set("check_triangle", triangle_set)
    if there_are_triangles:
        print("There {is_are} {tris} triangle{s} in the scene, please check the set.".format(
            is_are="are" if triangle_number > 1 else "is",
            tris=triangle_number,
            s="s" if triangle_number > 1 else ""
        )
        )
    else:
        print("Check OK")
        pm.delete(triangle_set)


def ngon_fnc():
    """
    Check all faces of a mesh and add in set which are ngons (more than 4 edges).
    """
    all_mesh = cmds.ls(type="mesh", visible=True)
    ngon_set = []
    ngon_number = 0

    for mesh in all_mesh:
        cmds.select(mesh)
        for i in range(cmds.polyEvaluate(f=True)):
            face = "{}.f[{}]".format(mesh, i)
            cmds.select(face)
            if (len(pm.polyInfo(fe=True)[0].split()) - 2) > 4:
                ngon_set.append(face)
                ngon_number += 1

    if ngon_number == 0:
        print("Check OK")
        pm.delete(ngon_set)
    else:
        print("There {is_are} {ngon} Ngon{s} in the scene, please check the set.".format(
            is_are="are" if ngon_number > 1 else "is",
            ngon=ngon_number,
            s="s" if ngon_number > 1 else ""
        )
        )

    there_are_ngones = transform_list_to_set("check_ngon", ngon_set)
    if there_are_ngones:
        print("There {is_are} {ngon} Ngon{s} in the scene, please check the set.".format(
            is_are="are" if ngon_number > 1 else "is",
            ngon=ngon_number,
            s="s" if ngon_number > 1 else ""
        )
        )
    else:
        print("Check OK")
        pm.delete(ngon_set)


def stars_fnc():
    """
    List of all vertices bind to 6 or more edges.
    """
    all_mesh = cmds.ls(type="mesh", visible=True)
    stars_set = []
    star_number = 0

    for mesh in all_mesh:
        cmds.select(mesh)
        for i in range(cmds.polyEvaluate(f=True)):
            vertex = "{}.vtx[{}]".format(mesh, i)
            cmds.select(vertex)
            if (len(pm.polyInfo(ve=True)[0].split()) - 2) > 5:
                stars_set.append(vertex)
                star_number += 1

    if star_number == 0:
        pm.delete(stars_set)
        print("Check OK")
    else:
        print("There {is_are} {star} star{s} in the scene, please check the set.".format(
            is_are="are" if star_number > 1 else "is",
            star=star_number,
            s="s" if star_number > 1 else ""
        )
        )

    there_are_stars = transform_list_to_set("check_star", stars_set)
    if star_number:
        print("There {is_are} {star} star{s} in the scene, please check the set.".format(
            is_are="are" if star_number > 1 else "is",
            star=star_number,
            s="s" if star_number > 1 else ""
        )
        )
    else:
        pm.delete(stars_set)
        print("Check OK")


def rig_hierarchy_fnc():
    """
    Check existence of some group and if there is the good hierarchy
    """
    result = True
    result_logger = "check OK"
    folder_list = ["rig_root_grp",
                   "rig_root_grp|msh_grp",
                   "rig_root_grp|anim_grp",
                   "rig_root_grp|anim_grp|position_null",
                   "rig_root_grp|anim_grp|position_null|position_anim",
                   "rig_root_grp|anim_grp|position_null|position_anim|traj_null",
                   "rig_root_grp|anim_grp|position_null|position_anim|traj_null|traj_anim",
                   "rig_root_grp|anim_grp|position_null|position_anim|traj_null|traj_anim|fly_null",
                   "rig_root_grp|anim_grp|position_null|position_anim|traj_null|traj_anim|fly_null|fly_anim",
                   "*_bake_output"]
    for elem in folder_list:
        selection = cmds.ls(elem)
        if selection is not None and not selection:
            result = False
            result_logger = elem + " doesn't exist"
    print(result_logger)
    return result


def all_controller_in_at_least_one_set_fnc():
    """
    Check if all controllers are in at least one set
    """
    controller_selection = cmds.ls("*_anim*", type="nurbsCurve")
    set_selection = cmds.ls(type="objectSet")
    for current_set in set_selection:
        set_children = cmds.listRelatives(current_set)
        if set_children is not None:
            for ctrl in controller_selection:
                if ctrl in set_children:
                    controller_selection.remove(ctrl)

    nb_controller = len(controller_selection)
    if nb_controller == 0:
        print("check ok")
        return True
    else:
        print("There {is_are} {controller} controller{s} without set :".format(
            is_are="are" if nb_controller > 1 else "is",
            controller=nb_controller,
            s="s" if nb_controller > 1 else ""
        )
        )
        print(controller_selection)
        return False


def check_rotate_order_fnc():
    """
    Check for all controllers if it's not keyable or locked but visible in channel box
    Controllers are curves with name contains "_anim"
    """
    controller_selection = cmds.ls("*_anim*", sl=True)
    for ctrl in controller_selection:
        # filter only transform (ctrl with a shape child)
        if cmds.listRelatives(ctrl, shapes=True, type="nurbsCurve"):
            attr = ctrl + ".rotateOrder"
            if pm.getAttr(attr, keyable=False, lock=False, channelBox=True):
                print("{} is ok".format(ctrl))
                controller_selection.remove(ctrl)
            else:
                print("{} is not ok".format(ctrl))
        else:
            controller_selection.remove(ctrl)

    nb_controller = len(controller_selection)
    if nb_controller > 0:
        print("There {is_are} {controller} controller{s} without set :".format(
            is_are="are" if nb_controller > 1 else "is",
            controller=nb_controller,
            s="s" if nb_controller > 1 else ""
        )
        )
        return False
    else:
        print("check ok")
        return True


def list_camera():
    """
    List all camera
    """
    result = []
    cameras = cmds.ls(type=('camera'))
    for cam in cameras:
        result.append(cam[:-5])
    return result


def list_root():
    """
    List all root group (group without parent) except camera
    """
    result = []
    cameras = list_camera()
    list = cmds.ls(type='transform')
    for items in list:
        if cmds.listRelatives(items, parent=True) is None and items not in cameras:
            result.append(items)

    return result


def root_group_fnc():
    """
    Check existence of a only root group, if it isn't empty and correctly named
    """
    result = True
    result_logger = "check OK"
    root_group_name = "*_root_grp"
    selection = cmds.ls(root_group_name)
    roots = list_root()
    if selection is not None and not selection:
        result = False
        result_logger = "*{} doesn't exist".format(root_group_name)
    else:
        node = cmds.listRelatives(selection[0], children=True)
        if not node:
            result = False
            result_logger = "*{} is empty".format(root_group_name)
        else:
            if root_group_name in roots:
                if len(roots) != 1:
                    result = False
                    result_logger = "*{} isn't the only root group".format(root_group_name)
                else:
                    result = True
                    result_logger = "*{} is the only root group".format(root_group_name)
            else:
                result = False
                result_logger = "*{} isn't a root group".format(root_group_name)
    print(result_logger)
    return result
