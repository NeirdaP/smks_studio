import contextlib

import maya.cmds as cmds
import pymel.core as pm
import maya.OpenMaya as om
import maya.mel as mel
from smks_studio.flow.common.dcc_scripts.maya import utils
from pprint import pprint


def singleton(class_):
    instances = {}

    def getinstance(*args, **kwargs):
        if class_ not in instances:
            instances[class_] = class_(*args, **kwargs)
        return instances[class_]

    return getinstance


@singleton
class SetList:
    """
    Define all set use in the sanity checks
    """

    def __init__(self, mandatory_set, optional_set, root_group, inputs, task_name):
        self.mandatory_set = mandatory_set
        self.optional_set = optional_set
        self.root_group = root_group
        self.inputs = inputs
        self.set_list_output = []
        self.root_set_name = "SANITY_CHECK"
        self.init_set_list_output()
        self.task_name = task_name

    def init_set_list_output(self):
        """
        Initialize the set_list_output (list of all set create by sanity check)
        """
        if len(cmds.ls(self.root_set_name)) > 0:
            self.set_list_output = cmds.listConnections(self.root_set_name)

    def is_in_set_list_output(self, name):
        """
        Check if name is in the set_list_output
        """
        return name in self.set_list_output

    def has_no_set(self):
        """
        Return if there is a set name in set_list_output
        """
        return len(self.set_list_output) == 0

    def create_root(self):
        """
        Create the root set in maya with root_set_name like name
        """
        if self.has_no_set() or len(cmds.ls(self.root_set_name)) == 0:
            pm.sets(name=self.root_set_name, empty=True)

    def reset_a_set(self, name):
        """
        Reset or create an empty set
        """
        if name not in self.set_list_output:
            self.set_list_output.append(name)
        if pm.objExists(name):
            pm.delete(name)
        self.create_root()
        neo_set = pm.sets(name=name, empty=True)
        pm.sets(self.root_set_name, add=name)
        return neo_set

    def add_a_set(self, name, elem_list):
        """
        Add a set with elements content in a list
        """
        if len(elem_list) > 0:
            neo_set = self.reset_a_set(name)
            for elem in elem_list:
                neo_set.add(elem)
            return True
        else:
            return False

    def delete_all_list(self):
        """
        Delete all set
        """
        if len(self.set_list_output) > 0:
            for elem in self.set_list_output:
                if len(cmds.ls(elem)) > 0:
                    pm.delete(elem)
            self.set_list_output = []

    def delete_set(self, name):
        if self.is_in_set_list_output(name):
            self.set_list_output.remove(name)
            pm.delete(name)


def filtered_check_list(sanity_checks_for_section):
    """
    Return the list of sanity check according to work
    """
    result = {}
    to_check = {
        "Output": [
            {"Sets Output": [sets_output_fnc,
                             "Check for any existing set output in the scene."]},
            {"Sets Output Content": [sets_output_content_fnc,
                                     "Check that the existing sets output have content."]},
            {"Bake Output Content": [bake_output_content_fnc,
                                     "Check that the bake output have no joint."]}
        ],
        "Nomenclature": [
            {"Homonyms": [homonyms_fnc,
                          "Check for similar named object in the set output."]},
            {"Shapes Names": [shapes_names_fnc,
                              "Check that the shape names correspond to their parent transforms."]},
            {"Root Group": [root_group_fnc,
                            "Check existence a unique root group, if it isn't empty and is correctly named."]},
            {"Hierarchy": [rig_hierarchy_fnc,
                           "Check existence of groups and if there is the require hierarchy."]}
        ],
        "Topology": [
            {"Triangles": [triangle_fnc,
                           "Check for any triangles in the objects in the set output."]},
            {"N-Gons": [ngon_fnc,
                        "Check for any N-Gons in the set output."]},
            {"Stars": [stars_fnc,
                       "Check for any stars (vertex with 5 connections or more) in the set output."]},
            {"Intermediate Shapes": [intermediate_shape_fnc,
                                     "Check existence of intermediate shapes in the set output."]},
            {"Ghost Shapes": [ghost_shapes_fnc,
                              "Check for shape nodes that doesn't have any connections in the set output."]},
            {"UVs Exists": [mesh_without_uv_fnc,
                            "Check for meshes that doesn't have any UVs in the set output."]},
            {"UVs Cross UDIM": [check_uv_bounds_fnc,
                                "Check for objects that have UVs not in UDIM bounds in the set output."]},
            {"Overlapping UV": [overlapping_uv_fnc,
                                "Check for objects that have overlapping UVs in the set output."]}
        ],
        "Rig": [
            {"Controllers": [controllers_in_set_fnc,
                             "Check if all controllers are contained in a selection set except the set output."]},
            {"Rotate Order": [rotate_order_fnc,
                              "Check for all controllers if there are not keyable or locked but visible in the "
                              "channel box."]},
            {"Reference Mod": [reference_mod_fnc,
                               "Check that all input references have parent."]}
        ]
    }
    for check_type in to_check:
        list_sanity = []
        for index in range(len(to_check[check_type])):
            sanity_check = {k: v for k, v in to_check[check_type][index].items() if k in sanity_checks_for_section}
            if len(sanity_check) > 0:
                list_sanity.append(sanity_check)
                if len(list_sanity) > 0:
                    result[check_type] = list_sanity
    return result


def display_dict(dictionary):
    """
    Transform dict in str
    """
    result = ""
    for key in dictionary:
        paragraph = ">> " + str(key) + " :\n"
        paragraph = paragraph + display_list(dictionary[key])
        result = result + paragraph + "\n"
    return result


def display_list(list_of_items):
    """
    Transform list in str
    """
    result = ""
    for item in list_of_items:
        result = result + "- " + str(item) + "\n"
    return result


def get_set_output_content(set_list: SetList, mode: str = "shapes", ) -> list:
    """
    Return all the objects or shapes that are present in the mandatory set output.
    """
    result = None
    selection_set = cmds.ls(set_list.mandatory_set, sets=True)

    shapes = utils.get_shapes(utils.list_set_content(selection_set))
    transforms = utils.get_shapes_transforms(shapes)

    if selection_set:
        if mode == "transforms":
            result = transforms
        elif mode == "shapes":
            result = shapes
    else:
        result = ["Error"]

    return result


def get_optional_set_output_content(set_list, mode: str = "shapes", ) -> list:
    """
    Return all the objects or shapes that are present in the optional set output.

    Args:
        set_list: SetList
        mode: (str) Can be either "transforms" or "shapes". Default to "shapes".
    Return:
        list
    """
    result = None
    selection_set = cmds.ls(set_list.optional_set, sets=True)

    shapes = utils.get_shapes(utils.list_set_content(selection_set))
    transforms = utils.get_shapes_transforms(shapes)

    if selection_set:
        if mode == "transforms":
            result = transforms
        elif mode == "shapes":
            result = shapes
    else:
        result = ["Error"]

    return result


def sets_output_fnc(set_list):
    """
    Check for existing sets output.
    """
    set_output_name = set_list.mandatory_set
    set_output = cmds.ls(set_output_name)

    if set_output:
        return "Valid !\n\nSet output '{set}' exists.".format(
            set=str(set_output).strip("[]'")
        )
    else:
        return "Blocking !\n\nSet output doesn't exists."


def is_a_mesh(name):
    """
    Check if name corresponding to a mesh
    """
    all_mesh = cmds.ls(type="mesh")
    for mesh in all_mesh:
        if name == mesh:
            return True
    return False


def sets_output_content_fnc(set_list):
    """
    Check that the existing set output have content.
    """
    set_output_name = set_list.mandatory_set
    set_output = cmds.ls(set_output_name, sets=True)
    obj_in_set = None
    sets_obj = None
    at_least_one_mesh = False

    if set_output:
        for selection_set in set_output:
            sets_obj = selection_set
            obj_in_set = cmds.listRelatives(selection_set, allDescendents=True, path=True)
            if obj_in_set:
                for obj in obj_in_set:
                    if is_a_mesh(obj):
                        at_least_one_mesh = True
                        break

        set_size = cmds.sets(sets_obj, query=True, size=True)

        if set_size >= 1:
            if at_least_one_mesh:
                return "Valid !\n\n" \
                       "Set output contain at least one object of type 'mesh'."
            else:
                return "Warning !\n\n" \
                       "No object of type 'mesh' was found in the set output."
        else:
            return "Blocking !\n\n{} set output is empty.".format(sets_obj)
    else:
        return "Error : not set output find"


def bake_output_content_fnc(set_list):
    """
    Check that the bake output have no joint.
    """
    bake_output_name = set_list.mandatory_set
    # TODO : récupérer le nom du bake output set via kabaret
    bake_output = cmds.ls("*_bake_output", sets=True)
    joint_list = cmds.ls(type="joint")
    joint_set = []

    if bake_output:
        for selection_set in bake_output:
            obj_in_set = cmds.listRelatives(selection_set, allDescendents=True, path=True)
            if obj_in_set:
                for obj in obj_in_set:
                    if obj in joint_list:
                        joint_set.append(obj)

        set_size = len(joint_set)
        if set_size == 0:
            return "Valid !\n\n" \
                   "Bake output contains 0 joint."
        else:
            there_are_joints = set_list.add_a_set("joint_in_bake_output", joint_set)
            if there_are_joints:
                return "Warning !\n\n" \
                       "Check the 'joint_in_bake_output' selection set.\n\n" \
                       "There {is_are} {joint} joint{s} in the bake output.".format(
                    is_are="are" if set_size > 1 else "is",
                    joint=set_size,
                    s="s" if set_size > 1 else ""
                )
            else:
                return "Error : creation set"
    else:
        return "Error : not bake output find"


def homonyms_fnc(set_list):
    """
    Check for similar object name in the scene.
    """
    mandatory_set = cmds.ls(set_list.mandatory_set, sets=True)
    optional_set = cmds.ls(set_list.optional_set, sets=True)
    mandatory_content = get_set_output_content(set_list, "transforms")
    optional_content = get_optional_set_output_content(set_list, "transforms")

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

    if "Error" in mandatory_content:
        return "Error : not set output find"
    else:
        get_mandatory_parents = get_obj_parent(mandatory_content)
        get_mandatory_child = set(get_child_path(get_mandatory_parents, mandatory_set))
        retrace_mandatory_parent = set(retrace_parents(get_mandatory_child))
        mandatory_obj_list = get_mandatory_child | retrace_mandatory_parent

        duplicated_in_mandatory = parser(mandatory_obj_list)

    if optional_set:
        if "Error" in optional_content:
            return "Error : not optional set output find"
        else:
            get_optional_parents = get_obj_parent(optional_content)
            get_optional_child = set(get_child_path(get_optional_parents, optional_set))
            retrace_optional_parent = set(retrace_parents(get_optional_child))
            optional_obj_list = get_optional_child | retrace_optional_parent

            duplicated_in_optional = parser(optional_obj_list)

    if not duplicated_in_mandatory and not duplicated_in_optional:
        return "Valid !\n\nThere is no homonym in the set output."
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

        mandatory_log = "Blocking !\n\n" \
                        "Check the '{set_output}' selection set.\n\n" \
                        "List of similar object name in the mandatory set :\n" \
                        "{mandatory_list}\n\n".format(
            set_output=mandatory_name,
            mandatory_list=display_dict(duplicated_in_mandatory)
        )
        optional_log = "Blocking !\n\n" \
                       "Check the '{set_output}' selection set.\n\n" \
                       "List of similar object name in the mandatory set :\n" \
                       "{optional_list}\n\n".format(
            set_output=optional_name,
            optional_list=display_dict(duplicated_in_optional)
        )

        if duplicated_in_mandatory and duplicated_in_optional:
            return "{mandatory}\n\n" \
                   "{optional}".format(
                mandatory=mandatory_log,
                optional=optional_log
            )
        elif duplicated_in_mandatory:
            return mandatory_log
        elif duplicated_in_optional:
            return optional_log
        else:
            return "Error : creation set"


def shapes_names_fnc(set_list):
    """
    Checks for shapes that doesn't match the direct parent's name.
    """
    obj_in_set = get_set_output_content(set_list)
    store_transforms = []
    different = []

    if "Error" in obj_in_set:
        return "Error : not set output find"

    short_name_transforms = [node.split("|")[-2] for node in obj_in_set]
    short_name_shapes = [node.split("|")[-1] for node in obj_in_set]

    for transform in short_name_transforms:
        transform_to_shape = "{}Shape".format(transform)
        if transform not in store_transforms:
            if short_name_shapes[short_name_transforms.index(transform)] != transform_to_shape:
                if cmds.listConnections(obj_in_set[short_name_transforms.index(transform)], connections=True) \
                        and cmds.ls(obj_in_set[short_name_transforms.index(transform)], noIntermediate=True):
                    different.append(obj_in_set[short_name_transforms.index(transform)])

            store_transforms.append(transform)

    if not different:
        return "Valid !\n\nAll shape's names correspond to their parent transform in the set output."
    else:
        name = "check_shapes_names"
        shapes_names_set = set_list.add_a_set(name, different)
        if shapes_names_set:
            return "Blocking !\n\n" \
                   "Check the '{set}' selection set.\n\n" \
                   "List of objects whose shape names doesn't match :\n" \
                   "{list}".format(
                set=name,
                list=display_list(different)
            )
        else:
            return "Error : creation set"


def triangle_fnc(set_list):
    """
    Check all faces of a mesh and add in set which are triangles.
    """
    obj_in_set = get_set_output_content(set_list)
    triangle_set = []

    if "Error" in obj_in_set:
        return "Error : not set output find"

    for mesh in obj_in_set:
        cmds.select(mesh)
        for i in range(cmds.polyEvaluate(f=True)):
            face = "{}.f[{}]".format(mesh, i)
            cmds.select(face)
            if (len(pm.polyInfo(fe=True)[0].split()) - 2) == 3:
                triangle_set.append(face)

    triangle_number = len(triangle_set)
    if triangle_number == 0:
        return "Valid !\n\nThere is no triangles present in the set output."
    else:
        there_are_triangles = set_list.add_a_set("check_triangle", triangle_set)
        if there_are_triangles:
            return "Warning !\n\n" \
                   "Check the 'check_triangle' selection set.\n\n" \
                   "There {is_are} {tris} triangle{s} in the set output.".format(
                is_are="are" if triangle_number > 1 else "is",
                tris=triangle_number,
                s="s" if triangle_number > 1 else ""
            )
        else:
            return "Error : creation set"


def ngon_fnc(set_list):
    """
    Check all faces of a mesh and add in set which are ngons (more than 4 edges).
    """
    obj_in_set = get_set_output_content(set_list)
    ngon_set = []

    if "Error" in obj_in_set:
        return "Error : not set output find"

    for mesh in obj_in_set:
        cmds.select(mesh)
        for i in range(cmds.polyEvaluate(f=True)):
            face = "{}.f[{}]".format(mesh, i)
            cmds.select(face)
            if (len(pm.polyInfo(fe=True)[0].split()) - 2) > 4:
                ngon_set.append(face)

    ngon_number = len(ngon_set)
    if ngon_number == 0:
        return "Valid !\n\nThere is no nGon present in the set output."
    else:
        there_are_ngones = set_list.add_a_set("check_ngon", ngon_set)
        if there_are_ngones:
            return "Warning !\n\n" \
                   "Check the 'check_ngon' selection set.\n\n" \
                   "There {is_are} {ngon} Ngon{s} in the set output.".format(
                is_are="are" if ngon_number > 1 else "is",
                ngon=ngon_number,
                s="s" if ngon_number > 1 else ""
            )
        else:
            return "Error : creation set"


def stars_fnc(set_list):
    """
    List of all vertices bind to at least 5 edges.
    """
    obj_in_set = get_set_output_content(set_list)
    stars_set = []

    if "Error" in obj_in_set:
        return "Error : not set output find"

    for mesh in obj_in_set:
        cmds.select(mesh)
        for i in range(cmds.polyEvaluate(f=True)):
            vertex = "{}.vtx[{}]".format(mesh, i)
            cmds.select(vertex)
            if (len(pm.polyInfo(ve=True)[0].split()) - 2) > 5:
                stars_set.append(vertex)

    star_number = len(stars_set)
    if star_number == 0:
        return "Valid !\n\nThere is no stars present in the set output."
    else:
        there_are_stars = set_list.add_a_set("check_star", stars_set)
        if there_are_stars:
            return "Warning !\n\n" \
                   "Check the 'check_star' selection set.\n\n" \
                   "There {is_are} {star} star{s} in the set output.".format(
                is_are="are" if star_number > 1 else "is",
                star=star_number,
                s="s" if star_number > 1 else ""
            )
        else:
            return "Error : creation set"


def ghost_shapes_fnc(set_list):
    """
    Check for shape nodes that doesn't have any connections.
    """
    name = "check_ghost_shape"
    ghost_shapes_list = []
    obj_in_set = get_set_output_content(set_list, "transforms")

    if "Error" in obj_in_set:
        return "Error : not set output find"

    set_list.delete_set(name)

    for obj in obj_in_set:
        shapes = cmds.listRelatives(obj, shapes=True, path=True)
        if shapes:
            for shape in shapes:
                has_sanity_set = False
                if len(cmds.listConnections(shape, connections=True)) <= 2:
                    for item in cmds.listConnections(shape, type="objectSet"):
                        if item.find("check_") is not -1:
                            has_sanity_set = True

                if not cmds.listConnections(shape, connections=True) or has_sanity_set:
                    ghost_shapes_list.append(shape)

    if ghost_shapes_list:
        ghost_set = set_list.add_a_set(name, ghost_shapes_list)
        if ghost_set:
            return "Blocking !\n\n" \
                   "Check the '{set}' selection set.\n\n" \
                   "List of ghost shape{s} :\n" \
                   "{shapes}".format(
                set=name,
                s="s" if len(ghost_shapes_list) > 1 else "",
                shapes=display_list(ghost_shapes_list)
            )
        else:
            return "Error : creation set"
    else:
        return "Valid !\n\nThere is no ghost shapes present in the set output."


def rig_hierarchy_fnc(set_list):
    """
    Check existence of certain groups and if there is the right hierarchy.
    """
    result = "Valid !\n\nAll the required groups are present in the hierarchy."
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
            result = "Warning !\n\n{} doesn't exist.".format(elem)
    return result


def controllers_in_set_fnc(set_list):
    """
    Check if all controllers are contained in a selection set except the set output.
    """
    result_logger = "Valid !\n\nAll the controllers are present in at least one selection set whose not set output."
    controller_in_set_output = []
    controller_selection = [shape.getParent().longName()
                            for shape in pm.ls(type="nurbsCurve")
                            if shape.getParent().endswith("_anim")]
    if len(controller_selection) == 0:
        return "Error !\n\nNo controller find."
    set_selection = cmds.ls(type="objectSet")
    for current_set in set_selection:
        set_children = cmds.listRelatives(current_set)
        if set_children is not None:
            for ctrl in controller_selection:
                if ctrl in set_children:
                    if current_set == set_list.mandatory_set:
                        controller_in_set_output.append(ctrl)
                    controller_selection.remove(ctrl)

    print(controller_selection)
    nb_controller = len(controller_selection)
    nb_controller_in_set_output = len(controller_in_set_output)
    if nb_controller is not 0:
        # Some controller haven't set
        name = "check_controllers"
        controllers_set = set_list.add_a_set(name, controller_selection)
        if controllers_set:
            result_logger = "Blocking !\n\n" \
                            "Check the '{set}' selection set.\n\n" \
                            "There {is_are} {controller} controller{s} without set :\n" \
                            "{list}".format(
                set=name,
                is_are="are" if nb_controller > 1 else "is",
                controller=nb_controller,
                s="s" if nb_controller > 1 else "",
                list=display_list(controller_selection)
            )
        else:
            result_logger = "Error : creation set"
    else:
        if nb_controller_in_set_output is not 0:
            # Some controller is in set output
            name = "check_controllers"
            controllers_set = set_list.add_a_set(name, controller_in_set_output)
            if controllers_set:
                result_logger = "Warning !\n\n" \
                                "Check the '{set}' selection set.\n\n" \
                                "There {is_are} {controller} controller{s} in set output :\n" \
                                "{list}".format(
                    set=name,
                    is_are="are" if nb_controller_in_set_output > 1 else "is",
                    controller=nb_controller_in_set_output,
                    s="s" if nb_controller_in_set_output > 1 else "",
                    list=display_list(controller_in_set_output)
                )
            else:
                result_logger = "Error : creation set"
    return result_logger


def rotate_order_fnc(set_list):
    """
    Check for all controllers if it's not keyable or locked but visible in channel box.
    Controllers are curves with name contains "_anim".
    """
    result_logger = "Valid !\n\nAll the controllers meets the requirements."

    controller_selection = cmds.ls(set_list.mandatory_set, sl=True)
    for ctrl in controller_selection:
        # filter only transform (ctrl with a shape child)
        if cmds.listRelatives(ctrl, shapes=True, type="nurbsCurve"):
            attr = ctrl + ".rotateOrder"
            key = pm.getAttr(attr, keyable=True)
            lock = pm.getAttr(attr, keyable=True, lock=True)
            visible = pm.getAttr(attr, channelBox=True)
            print(key)
            print(visible)
            print(lock)
            if not key and not lock and visible:
                controller_selection.remove(ctrl)
        else:
            controller_selection.remove(ctrl)

    nb_controller = len(controller_selection)
    if nb_controller > 0:
        name = "check_rotate_order"
        rotate_order_set = set_list.add_a_set(name, controller_selection)
        if rotate_order_set:
            result_logger = "Blocking !\n\n" \
                            "Check the '{set}' selection set.\n\n" \
                            "There {is_are} {controller} controller{s} without set :\n" \
                            "{list}".format(
                set=name,
                is_are="are" if nb_controller > 1 else "is",
                controller=nb_controller,
                s="s" if nb_controller > 1 else "",
                list=display_list(controller_selection)
            )
        else:
            result_logger = "Error : creation set"
    return result_logger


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
    list = cmds.ls(type='transform')
    for items in list:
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
        result = "Blocking !\n\n{} doesn't exist.".format(root_group_name)
    else:
        node = cmds.listRelatives(selection[0], children=True)
        if not node:
            if set_list.task_name == "Rig":
                result = "Warning :\n{} is empty.".format(root_group_name)
            else:
                result = "Blocking :\n{} is empty.".format(root_group_name)
        else:
            if root_group_name in roots:
                if set_list.task_name == "Rig":
                    if len(roots) != 1:
                        result = "Warning !\n\n{} isn't the only root group.".format(root_group_name)
                    else:
                        result = "Valid !\n\n{} is the only root group.".format(root_group_name)
                else:
                    result = "Valid !\n\n{} is the root group.".format(root_group_name)
            else:
                result = "Blocking !\n\n{} isn't a root group.".format(root_group_name)
    return result


def intermediate_shape_fnc(set_list):
    """
    Check existence of intermediate shape.
    """
    result = []
    obj_in_set = get_set_output_content(set_list)
    result_logger = "Valid !\n\nThere is no intermediate shape present in the set output."

    if "Error" in obj_in_set:
        return "Error : not set output find"

    for item in obj_in_set:
        attr = item + ".intermediateObject"
        if pm.getAttr(attr):
            result.append(item)

    nb_result = len(result)

    if nb_result > 0:
        name = "check_intermediate_shape"
        intermediate_set = set_list.add_a_set(name, result)
        if intermediate_set:
            result_logger = "Warning !\n\n" \
                            "Check the '{set}' selection set.\n\n" \
                            "There {is_are} {shape} intermediate shape{s} :\n" \
                            "{list}".format(
                set=name,
                is_are="are" if nb_result > 1 else "is",
                shape=nb_result,
                s="s" if nb_result > 1 else "",
                list=display_list(result)
            )
        else:
            result_logger = "Error : creation set"

    return result_logger


def mesh_without_uv_fnc(set_list):
    """
    Check all mesh and return whose has not UV.
    """
    result = list()
    result_logger = "Valid !\n\nAll the meshes in the set output have UVs."
    obj_in_set = get_set_output_content(set_list)

    if "Error" in obj_in_set:
        return "Error : not set output find"

    for shape in obj_in_set:
        has_uv = cmds.polyEvaluate(shape, uvShell=True)
        if has_uv == 0:
            result.append(shape)

    nb_result = len(result)

    if result:
        name = "check_no_UVs"
        no_uv_set = set_list.add_a_set(name, result)
        if no_uv_set:
            result_logger = "Blocking !\n\n" \
                            "Check the '{set}' selection set.\n\n" \
                            "There {is_are} {mesh} mesh{s} without UV in the set output :\n" \
                            "{list}".format(
                set=name,
                is_are="are" if nb_result > 1 else "is",
                mesh=nb_result,
                s="es" if nb_result > 1 else "",
                list=display_list(result)
            )
        else:
            result_logger = "Error : creation set"

    return result_logger


def check_uv_bounds_fnc(set_list):
    """
    Check if each UV are in UDIM bounds.
    """
    result = list()
    result_logger = "Valid !\n\nAll UVs present in the set output are in UDIM bounds."
    obj_in_set = get_set_output_content(set_list)

    if "Error" in obj_in_set:
        return "Error : not set output find"

    for mesh in obj_in_set:
        sel_list = om.MSelectionList()
        sel_list.add(mesh)
        sel_list_iter = om.MItSelectionList(sel_list, om.MFn.kMesh)
        uv_sets = cmds.polyUVSet(mesh, query=True, allUVSets=True)
        path_to_shape = om.MDagPath()
        sel_list_iter.getDagPath(path_to_shape)
        mesh_node = path_to_shape.fullPathName()
        for uvset in uv_sets:
            shape = om.MFnMesh(path_to_shape)
            shells = om.MScriptUtil()
            shells.createFromInt(0)
            # variables
            nb_uv_shells = shells.asUintPtr()
            u_array = om.MFloatArray()
            v_array = om.MFloatArray()
            uv_shell_ids = om.MIntArray()
            # instantiation
            shape.getUVs(u_array, v_array)
            shape.getUvShellsIds(uv_shell_ids, nb_uv_shells, uvset)
            # browse data
            for index, n in enumerate(uv_shell_ids):
                if u_array[index] < 0. or u_array[index] > 10. or v_array[index] < 0.:
                    result_logger = "Warning :"
                    print("UV of" + mesh + " are out of bounds.")
                    result.append(mesh)
                    break
                else:
                    if int(u_array[index]) is not int(u_array[0]) or int(v_array[index]) is not int(v_array[0]):
                        print("UV of" + mesh + " are out of UDIM bounds")
                        result.append(mesh)
                        break
    nb_result = len(result)
    if nb_result is not 0:
        name = "check_bad_UVs"
        bad_uv_set = set_list.add_a_set(name, result)
        if bad_uv_set:
            result_logger = "Warning !\n\n" \
                            "Check the '{set}' selection set.\n\n" \
                            "There {is_are} {mesh} mesh{s} with UVs not in UDIM bounds in the set output :\n" \
                            "{list}".format(
                set=name,
                is_are="are" if nb_result > 1 else "is",
                mesh=nb_result,
                s="es" if nb_result > 1 else "",
                list=display_list(result)
            )
        else:
            result_logger = "Error : creation set"
    return result_logger


def overlapping_uv_fnc(set_list):
    """
    Check all mesh and return whose has overlapping uv.
    """
    result = []
    result_logger = "Valid !\n\nThere is no overlapping UVs in the set output."
    obj_in_set = get_set_output_content(set_list)

    if "Error" in obj_in_set:
        return "Error : not set output find"

    for mesh in obj_in_set:
        cmds.select(mesh)
        mel.eval("SelectFacetMask;")
        mel.eval("SelectUVOverlappingComponents 1 0;")
        nb_overlapping_uv = len(cmds.ls(selection=True))
        if nb_overlapping_uv > 0:
            result.append(mesh)

    nb_result = len(result)

    if nb_result > 0:
        name = "check_overlapping_UVs"
        overlapping_uv_set = set_list.add_a_set(name, result)
        if overlapping_uv_set:
            result_logger = "Warning !\n\n" \
                            "Check the '{set}' selection set.\n\n" \
                            "There {is_are} {mesh} mesh{s} with overlapping UVs :".format(
                set=name,
                is_are="are" if nb_result > 1 else "is",
                mesh=nb_result,
                s="es" if nb_result > 1 else ""
            )
            result_logger = result_logger + "\n" + display_list(result)
        else:
            result_logger = "Error : creation set"
    return result_logger


def reference_mod_fnc(set_list):
    if set_list.task_name == "Rig":
        return reference_mod_rig_fnc(set_list)
    else:
        return reference_mod_shadding_fnc(set_list)


def reference_mod_shadding_fnc(set_list):
    """
    Check that all input references has parent. get_set_output_content
    """
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
    result_logger = "Valid !\n\nAll input references have a parent."
    # retrieve useful references
    filter_ref = maya_utils.get_reference_of(maya_utils.filter_set_content(set_list.mandatory_set))
    references = []
    inputs = []
    for item in set_list.inputs:
        for name in maya_utils.reference_roots(item.namespace.get()):
            inputs.append(name)
    for value in filter_ref:
        value = "|" + value[:-2]
        for item in inputs:
            if item.startswith(value):
                references.append(item)

    nb_result = len(references)
    if nb_result > 0:
        name = "check_reference_mod"
        reference_mod_set = set_list.add_a_set(name, references)
        if reference_mod_set:
            result_logger = "Warning !\n\n" \
                            "Check the '{set}' selection set.\n\n" \
                            "There {is_are} {mesh} reference{s} with no parent :".format(
                set=name,
                is_are="are" if nb_result > 1 else "is",
                mesh=nb_result,
                s="es" if nb_result > 1 else ""
            )
            result_logger = result_logger + "\n" + display_list(references)
        else:
            result_logger = "Error : creation set"
    return result_logger


def reference_mod_rig_fnc(set_list):
    """
    Check for all input references if there have a parent.
    """
    from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
    result_logger = "Valid !\n\nAll input references have a parent."
    result = []
    for item in set_list.inputs:
        namespace = item.namespace
        roots = maya_utils.reference_roots(namespace.get())
        for root in roots:
            parent = cmds.listRelatives(root, parent=True, fullPath=True)
            if parent == '|' or not parent:
                result.append(root)

    nb_result = len(result)
    if nb_result > 0:
        name = "check_reference_mod"
        reference_mod_set = set_list.add_a_set(name, result)
        if reference_mod_set:
            result_logger = "Warning !\n\n" \
                            "Check the '{set}' selection set.\n\n" \
                            "There {is_are} {mesh} reference{s} with no parent :".format(
                set=name,
                is_are="are" if nb_result > 1 else "is",
                mesh=nb_result,
                s="es" if nb_result > 1 else ""
            )
            result_logger = result_logger + "\n" + display_list(result)
        else:
            result_logger = "Error : creation set"
    return result_logger
