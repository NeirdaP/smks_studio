from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import *
from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckResult
from smks_studio.flow.common.dcc_scripts.maya import utils
from smks_studio.flow.common.dcc_scripts.maya.utils import list_set_content, filter_set_content

try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None

"""
All the functions present in 'Output' category.
"""


def selected_objects(set_list, optional=False):
    """
    List all object in a specific set
    """
    if optional:
        selection = cmds.ls(set_list.optional_sets, sets=True)
    else:
        selection = cmds.ls(set_list.mandatory_sets, sets=True)
    return selection


def content_list(selection, mode="shapes"):
    """
    Return the shape (or transform) in a specific set
    """
    shapes = utils.get_shapes(utils.list_set_content(selection))
    if mode == "transforms":
        return utils.get_shapes_transforms(shapes)
    else:
        return shapes


def get_set_output_content(set_list, mode="shapes", optional=False):
    """
    Return all the objects or shapes that are present in the mandatory set output.
    Args:
        SetList set_list:
        str mode: transforms or shapes
        bool optional: if true set optional is use
    Return:
        [State, error_msg or list]
    """
    list_items = content_list(selected_objects(set_list, optional), mode)

    if list_items:
        return SanityCheckResult(State.VALID, "", list_items)
    else:
        return SanityCheckResult(State.ERROR, "Set output is empty", [])


def sets_output_fnc(set_list):
    """Check that the task's set output exists.
    """
    set_output_name = set_list.mandatory_sets[0]
    set_output = cmds.ls(set_output_name)

    if set_output:
        message = "Set output '{set}' exists.".format(set=str(set_output_name).strip("[]'"))
        return SanityCheckResult(State.VALID, message, [])
    else:
        message = "Set output '{set}' does not exist.".format(set=str(set_output_name).strip("[]'"))
        if set_list.is_compound_asset:
            return SanityCheckResult(State.WARNING, message, [])
        else:
            return SanityCheckResult(State.BLOCKING, message, [])


def sets_output_content_fnc(set_list):
    """Check that the task's set output contain at least one element.
    """
    set_output_name = set_list.mandatory_sets
    set_output = cmds.ls(set_output_name, sets=True)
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
                message = "Set output '{}' contains at least one object of type 'mesh'.".format(
                    sets_obj
                )
                return SanityCheckResult(State.VALID, message, [])
            else:
                message = "Set output '{}' does not contains object of type 'mesh'.".format(sets_obj)
                return SanityCheckResult(State.WARNING, message, [])
        else:
            return SanityCheckResult(State.BLOCKING, "Set output '{}' is empty.".format(sets_obj), [])
    else:
        return SanityCheckResult(State.ERROR, "No set output found.", [])


def no_joint_in_bake_output_fnc(set_list):
    """
    Check that the bake output does not contain any joints.
    """
    bake_output = cmds.ls(set_list.mandatory_sets, sets=True)
    joint_list = cmds.ls(type="joint")
    joint_set = []

    if bake_output:
        for selection_set in bake_output:
            obj_in_set = cmds.sets(selection_set, q=True)
            if obj_in_set:
                obj_relative_in_set = cmds.listRelatives(obj_in_set, allDescendents=True, path=True)
                obj_in_set = obj_in_set + (obj_relative_in_set or [])
                for obj in obj_in_set:
                    if obj in joint_list:
                        joint_set.append(obj)

        set_size = len(joint_set)
        if set_size == 0:
            return SanityCheckResult(
                State.VALID,
                "Bake output '{}' does not contains any joint.".format(bake_output[0]),
                []
            )
        else:
            return SanityCheckResult(
                State.WARNING,
                "There {is_are} {joint} joint{s} in the bake output '{bake}' :\n".format(
                            is_are="are" if set_size > 1 else "is",
                            joint=set_size,
                            s="s" if set_size > 1 else "",
                            bake=bake_output[0]
                        ),
                joint_set
            )
    else:
        return SanityCheckResult(State.ERROR, "No bake output found.", found_items=[])


def compare_bake_output_to_shading(set_list):
    from smks_studio.flow.burrow.project.asset.mod import ModTask
    from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask
    from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription

    # Get all tasks connected to current asset
    all_asset_tasks = set_list.task._asset.tasks

    # TODO only seek out the shading task once we switch to real data
    mod_task = all_asset_tasks.get_task_of_type(ModTask)    # TODO more elegant way to deduce task type to pass?
    shad_task = all_asset_tasks.get_task_of_type(MayaShadingTask)

    # TODO use shading task instead
    scene_description = mod_task.get_product_of_type(MayaSceneDescription)
    scene_description_contents = scene_description.read_sd()

    print("SD contents:")
    print(scene_description_contents)

    # Get bake output contents
    bake_output_set = set_list.mandatory_sets
    bake_output_content = filter_set_content(bake_output_set)

    # TODO compare scene_description_contents to curren bake output set in some way

    raise NotImplementedError


def bake_output_content_fnc(set_list):
    """
    Checks that the bake output selection set contains all meshes coming from the mod reference
    Args:
        set_list (smks_studio.flow.burrow.sanity_check.sanity_check_model.SanityCheckSetList): Sanity check set list

    Returns:
        SanityCheckResult: Result of the sanity check
    """
    from smks_studio.flow.burrow.project.asset.mod import MayaModAlembic
    from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput
    bake_output_set = set_list.mandatory_sets
    bake_output_content = filter_set_content(bake_output_set)
    mapped_inputs = set_list.task.inputs.mapped_items()

    # Here we get the input corresponding to the mod alembic coming from the mod
    # He contains the namespace in which the reference is imported
    mod_input = None
    for mapped_input in mapped_inputs:
        if isinstance(mapped_input, ProductRefInput) and isinstance(mapped_input.product.get(), MayaModAlembic):
            mod_input = mapped_input
    if not mod_input:
        return SanityCheckResult(State.WARNING, "No ModAlembic found in inputs", [])
    namespace = mod_input.namespace.get()

    # List all objects contained in that namespace
    objects_under_namespace = utils.cmds.ls("{}:*".format(namespace))
    meshes_transforms_under_namespace = utils.filter_objects(
        objects_under_namespace,
        object_types=["mesh"]
    )
    # Do the diff between bake output set and objects in the namespace
    missing_meshes = set(meshes_transforms_under_namespace).difference(set(bake_output_content))
    if missing_meshes:
        return SanityCheckResult(
            State.WARNING,
            "Some meshes from ModOutput are not in the bake output set",
            list(missing_meshes)
        )
    return SanityCheckResult(
        State.VALID,
        "All meshes of ModOutput are in the bake output set",
        []
    )


def fix_output_content_fnc(result):
    """
    Fixes output content by adding the missing meshes to the bake output selection set
    Args:
        result (SanityCheckResult): sanity check result
    """
    from smks_studio.flow.burrow.products.maya.baked import MayaAlembicBaked
    missing_meshes = result.found_items
    utils.add_objects_to_set(missing_meshes, utils.find_backward_compatible_set(MayaAlembicBaked.SET_NAME))


def rendering_mesh_fnc(set_list):
    """Check for any rendering meshes that are not contained in the Bake Output set.

    Rendering meshes are object of 'mesh' type that are intended for rendering, which the name
    contains the '_msh' suffix and, by extension, their shapes name contains the '_mshShape' suffix.
    """
    valid_log = "All rendering meshes are contained in the bake output set."
    all_geometry = cmds.ls(geometry=True, long=True)
    all_obj_in_bake_output = list_set_content(set_list.mandatory_sets, True)
    result = []
    for name in all_geometry:
        if name in all_obj_in_bake_output:
            if not name.endswith("_mshShape"):
                result.append(name)
        else:
            if name.endswith("_mshShape"):
                result.append(name)

    return make_log({"list of result": result, "valid log": valid_log,
                     "type of error": State.WARNING})


def geometry_meshes_fnc(set_list):
    """Check for any geometry meshes that are contained in the Bake Output set.

    Geometry meshes are object of type 'mesh' that are not intended for rendering, which the name
    contains the '_geo' suffix and, by extension, their shapes name contains the '_geoShape' suffix.
    """
    valid_log = "No geometry meshes are present in the bake output set."
    all_geometry = cmds.ls(geometry=True, long=True)
    all_obj_in_bake_output = list_set_content(set_list.mandatory_sets, True)
    result = []
    for name in all_obj_in_bake_output:
        if name in all_geometry and name.endswith("_geoShape"):
            result.append(name)

    return make_log({"list of result": result, "valid log": valid_log,
                     "type of error": State.WARNING})


def meshes_suffix_fnc(set_list):
    """
    Check for any objects that use neither the '_msh' nor the '_grp' suffix.
    """

    result = set()
    valid_log = "All objects have the required suffix."
    all_transforms = cmds.ls(type="transform", long=True)
    all_obj_in_bake_output = list_set_content(set_list.mandatory_sets, True)
    final_elements = intersection(all_transforms, all_obj_in_bake_output)

    for item in final_elements:
        item_children = cmds.listRelatives(item, children=True)

        for node in item_children:
            if cmds.nodeType(node) == "transform":
                if not item.endswith("_grp"):
                    result.add(item)
            if cmds.nodeType(node) == "mesh":
                if not item.endswith("_msh"):
                    result.add(item)

    result = list(result)

    return make_log({"list of result": result, "valid log": valid_log,
                     "type of error": State.WARNING})
