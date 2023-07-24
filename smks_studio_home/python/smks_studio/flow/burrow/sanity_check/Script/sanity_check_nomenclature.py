from smks_studio.flow.burrow.sanity_check.Script.sanity_check_output import get_set_output_content
from smks_studio.flow.burrow.sanity_check.sanity_check_model2 import State, display_list, \
    display_dict

try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None
"""
All functions use by sanity check in Nomenclature category
"""


def homonyms_fnc(set_list):
    """
    Check for similar object name in the scene.
    """
    set_name = "check_mandatory_homonyms"
    mandatory_content = get_set_output_content(set_list, "transforms")
    if mandatory_content[0] == State.ERROR:
        return mandatory_content

    # Create list of all children
    children = cmds.sets(set_list.mandatory_sets, q=True)
    children = children + cmds.listRelatives(set_list.mandatory_sets,
                                           allDescendents=True, fullPath=True)

    # Create a dict of all transforms key: full path value: name
    all_transforms = dict()
    for child in children:
        if cmds.objectType(child, isType='transform'):
            all_transforms[child] = child.split("|")[-1]

    all_unique_name = list(set(all_transforms.values()))

    dict_result = dict()
    for item in all_unique_name:
        # List all path(=key) with the same name(=value)
        result = [path for (path, name) in all_transforms.items() if name == item]
        if len(result) > 1:
            dict_result[item] = result

    if len(dict_result) == 0:
        return [State.VALID, children, "There is no homonym in the set output."]
    else:
        result_log = "Check the '{set_output}' selection set.\n\n" \
                     "List of similar object name in the mandatory set :\n" \
                     "{mandatory_list}\n\n".format(
            set_output=set_name,
            mandatory_list=display_dict(dict_result)
        )
        return [State.BLOCKING, result_log]


def homonyms_2_fnc(set_list):
    """
    Check for similar object name in the scene.
    """
    mandatory_set = cmds.ls(set_list.mandatory_sets, sets=True)
    optional_sets = cmds.ls(set_list.optional_sets, sets=True)
    mandatory_content = get_set_output_content(set_list, "transforms")
    optional_content = get_set_output_content(set_list, "transforms", True)

    if mandatory_content[0] == State.ERROR:
        return mandatory_content

    duplicated_in_optional = {}

    def get_obj_parent(selection_set):
        return set([node.split("|")[1] for node in selection_set])

    def get_child_path(parents_list, selection_set):
        child_list = []
        child_list_in_set = []

        for parent in parents_list:
            child_list.extend(cmds.listRelatives(parent, allDescendents=True, fullPath=True))

        for child in child_list:
            if cmds.objectType(child, isType="transform") or cmds.objectType(child, isType="joint"):
                if cmds.sets(parents_list, isMember=selection_set[0]):
                    child_list_in_set.append(child)
                else:
                    if cmds.sets(child, isMember=selection_set[0]):
                        child_list_in_set.append(child)

        return child_list_in_set

    def retrace_parents(obj_in_set):
        parents = []
        for node in obj_in_set:
            parents.extend(cmds.listRelatives(node, allParents=True, fullPath=True))

        return parents

    def parser(obj_list):
        full_name_nodes = []
        short_name_nodes = []
        duplicated = {}

        for node_path in obj_list:
            full_name_nodes.append(node_path)
            short_name_nodes.append(node_path.split("|")[-1])

        for i in range(len(short_name_nodes)):
            index = short_name_nodes[i]
            if short_name_nodes.count(index) > 1:
                if not duplicated.get(index, None):
                    duplicated[index] = []
                duplicated[index].append(full_name_nodes[i])

        return duplicated

    if mandatory_content[0] == State.ERROR:
        return mandatory_content
    else:
        mandatory_content = mandatory_content[1]
        get_mandatory_parents = get_obj_parent(mandatory_content)
        get_mandatory_child = set(get_child_path(get_mandatory_parents, mandatory_set))
        retrace_mandatory_parent = set(retrace_parents(get_mandatory_child))
        mandatory_obj_list = get_mandatory_child | retrace_mandatory_parent

        duplicated_in_mandatory = parser(mandatory_obj_list)

    if optional_sets:
        if optional_content[0] == State.ERROR:
            return optional_content
        else:
            optional_content = optional_content[1]
            get_optional_parents = get_obj_parent(optional_content)
            get_optional_child = set(get_child_path(get_optional_parents, optional_sets))
            retrace_optional_parent = set(retrace_parents(get_optional_child))
            optional_obj_list = get_optional_child | retrace_optional_parent

            duplicated_in_optional = parser(optional_obj_list)

    if not duplicated_in_mandatory and not duplicated_in_optional:
        return [State.VALID, "There is no homonym in the set output."]
    else:
        mandatory_name = "check_mandatory_homonyms"
        mandatory_homonyms_list = []
        for object_list in duplicated_in_mandatory.values():
            for item in object_list:
                mandatory_homonyms_list.append(item)
        set_list.add_a_set(mandatory_name, mandatory_homonyms_list)

        optional_name = "check_optional_homonyms"
        optional_homonyms_list = []
        for object_list in duplicated_in_optional.values():
            for item in object_list:
                optional_homonyms_list.append(item)
        set_list.add_a_set(optional_name, optional_homonyms_list)

        result_log = "Check the '{set_output}' selection set.\n\n" \
                     "List of similar object name in the mandatory set :\n" \
                     "{mandatory_list}\n\n".format(
            set_output=mandatory_name,
            mandatory_list=display_dict(duplicated_in_mandatory)
        )
        if result_log:
            result_log = result_log + "\n\n"
        result_log = result_log + "Check the '{set_output}' selection set.\n\n" \
                                  "List of similar object name in the mandatory set :\n" \
                                  "{optional_list}\n\n".format(
            set_output=optional_name,
            optional_list=display_dict(duplicated_in_optional)
        )

        if duplicated_in_mandatory or duplicated_in_optional:
            return [State.BLOCKING, result_log]
        else:
            return [State.ERROR, "Set was not created."]


def shapes_names_fnc(set_list):
    """
    Checks for shapes that doesn't match the direct parent's name.
    """
    obj_in_set = get_set_output_content(set_list)
    store_transforms = []
    different = []

    if obj_in_set[0] == State.ERROR:
        return obj_in_set
    else:
        obj_in_set = obj_in_set[1]

    short_name_transforms = [node.split("|")[-2] for node in obj_in_set]
    short_name_shapes = [node.split("|")[-1] for node in obj_in_set]

    for transform in short_name_transforms:
        transform_to_shape = "{}Shape".format(transform)
        if transform not in store_transforms:
            if short_name_shapes[short_name_transforms.index(transform)] != transform_to_shape:
                if cmds.listConnections(obj_in_set[short_name_transforms.index(transform)],
                                        connections=True) \
                        and cmds.ls(obj_in_set[short_name_transforms.index(transform)],
                                    noIntermediate=True):
                    different.append(obj_in_set[short_name_transforms.index(transform)])

            store_transforms.append(transform)

    if not different:
        return [State.VALID,
                "All shape's names correspond to their parent transform in the set output."]
    else:
        name = "check_shapes_names"
        shapes_names_set = set_list.add_a_set(name, different)
        if shapes_names_set:
            return [State.BLOCKING,
                    "Check the '{set}' selection set.\n\n"
                    "List of objects whose shape names doesn't match :\n"
                    "{list}".format(
                        set=name,
                        list=display_list(different)
                    )]
        else:
            return [State.ERROR, "Set was not created."]


def list_camera():
    """
    List all camera
    """
    result = []
    cameras = cmds.ls(type="camera")
    for cam in cameras:
        result.append(cam[:-5])
    return result


def list_root():
    """
    List all root group (group without parent) except camera
    """
    result = []
    cameras = list_camera()
    for items in cmds.ls(type='transform'):
        if cmds.listRelatives(items, parent=True) is None and items not in cameras:
            result.append(items)

    return result


def root_group_fnc(set_list):
    """
    Check existence of a unique root group.
    Group must be not empty and correctly named.
    """
    root_group_name = set_list.root_group
    selection = cmds.ls(root_group_name)
    roots = list_root()
    if selection is not None and not selection:
        return [State.BLOCKING, "{} doesn't exist.".format(root_group_name)]
    else:
        node = cmds.listRelatives(selection[0], children=True)
        if not node:
            if set_list.task_name == "Rig":
                return [State.WARNING, "{} is empty.".format(root_group_name)]
            else:
                return [State.BLOCKING, "{} is empty.".format(root_group_name)]
        else:
            if root_group_name in roots:
                if set_list.task_name == "Rig":
                    if len(roots) != 1:
                        return [State.WARNING,
                                "{} isn't the only root group.".format(root_group_name)]
                    else:
                        return [State.VALID, "{} is the only root group.".format(root_group_name)]
                else:
                    return [State.VALID, "{} is the root group.".format(root_group_name)]
            else:
                return [State.BLOCKING, "{} isn't a root group.".format(root_group_name)]
