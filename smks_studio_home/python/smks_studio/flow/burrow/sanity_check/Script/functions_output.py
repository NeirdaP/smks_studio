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


def fix_bake_output_shading_subdivs(set_list):
    print("FIXING the subdivs")
    """
    from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask
    from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription

    bake_output_set = set_list.mandatory_sets
    bake_output_content = filter_set_content(bake_output_set)

    # Get all tasks connected to current asset
    asset = set_list.task._asset
    all_asset_tasks = asset.tasks
    shad_task = all_asset_tasks.get_task_of_type(MayaShadingTask)
    if not shad_task:
        return

    scene_description = shad_task.get_product_of_type(MayaSceneDescription)
    if not scene_description:
        return

    scene_description_contents = scene_description.read_sd()
    shading_scene_mesh_attributes = scene_description_contents.get("scene_info").get("mesh_attributes")
    shading_scene_meshes = shading_scene_mesh_attributes.get("ModOutput:{}_grp".format(asset.name()))

    if not shading_scene_meshes:
        return

    for mesh in shading_scene_meshes:
        for node in bake_output_content:
            if node.split("|")[-1] == mesh:
                # Get non deformed shape node related to this node
                related_shapes = cmds.listRelatives(node, shapes=True)
                filtered_related_shapes = [shape for shape in related_shapes if "Deformed" not in shape]

                for shape in filtered_related_shapes:
                    try:
                        subdivision_level = cmds.getAttr("{}.subdivision_level".format(shape))
                    except ValueError:
                        print("Subdivision level attribute missing from mesh: {}".format(node))
                        continue

                    if subdivision_level != shading_scene_meshes[mesh]:
                        cmds.setAttr("{}.subdivision_level".format(shape), shading_scene_meshes[mesh])
    """

def get_shading_scene_description(asset):
    from smks_studio.flow.burrow.project.asset.shading import MayaShadingTask
    from smks_studio.flow.burrow.products.scene_description.maya import MayaSceneDescription

    all_asset_tasks = asset.tasks
    shad_task = all_asset_tasks.get_task_of_type(MayaShadingTask)

    if not shad_task:
        print("No shading task found for given asset: {}; can't retrieve scene descriptor".format(asset))
        return None

    scene_description = shad_task.get_product_of_type(MayaSceneDescription)
    if not scene_description:
        print("No scene description product found in shading task for {}".format(asset))
        return None

    return scene_description.read_sd()


def compare_bake_output_to_shading_subdivs(set_list):
    bake_output_set = set_list.mandatory_sets
    bake_output_content = filter_set_content(bake_output_set)

    # Get all tasks connected to current asset
    asset = set_list.task._asset
    scene_description_contents = get_shading_scene_description(asset)
    if not scene_description_contents:
        return SanityCheckResult(
                State.WARNING,
                "No shading scene description could be found for given asset, verify and possibly re-validate shading task."
            ) 
    
    shading_scene_mesh_attributes = scene_description_contents.get("scene_info").get("mesh_attributes")
    shading_scene_meshes = shading_scene_mesh_attributes.get("ModOutput:{}_grp".format(asset.name()))

    if not shading_scene_meshes:
        return SanityCheckResult(
                State.WARNING,
                "Asset meshes not found in shading scene descriptor, check for possible typos"
            ) 

    # For each mesh in the scene descriptor, find the corresponding mesh in the bake output set and inspect its attributes
    non_matching_subdiv_meshes = []
    for mesh in shading_scene_meshes:

        for node in bake_output_content:
            if node.split("|")[-1] == mesh:
                # Get non deformed shape node related to this node
                related_shapes = cmds.listRelatives(node, shapes=True)
                filtered_related_shapes = [shape for shape in related_shapes if "Deformed" not in shape]

                for shape in filtered_related_shapes:
                    try:
                        subdivision_level = cmds.getAttr("{}.subdivision_level".format(shape))
                    except ValueError:
                        print("Subdivision level attribute missing from mesh: {}".format(node))
                        non_matching_subdiv_meshes.append(node)
                        continue

                    if subdivision_level != shading_scene_meshes[mesh]:
                        non_matching_subdiv_meshes.append(node)

    if non_matching_subdiv_meshes:
        return SanityCheckResult(
            State.BLOCKING,
            "Some meshes in the bake output set are missing subdivision level or have a different value from the shading scene",
            list(non_matching_subdiv_meshes)
        )

    return SanityCheckResult(
        State.VALID,
        "All meshes of bake output set have valid subdivision levels",
        []
    )


def compare_bake_output_to_shading(set_list):
    bake_output_set = set_list.mandatory_sets
    bake_output_content = filter_set_content(bake_output_set)

    # Get all tasks connected to current asset
    asset = set_list.task._asset
    scene_description_contents = get_shading_scene_description(asset)
    if not scene_description_contents:
        return SanityCheckResult(
                State.WARNING,
                "No shading scene description could be found for given asset, verify and possibly re-validate shading task."
            )
    
    shading_scene_mesh_attributes = scene_description_contents.get("scene_info").get("mesh_attributes")
    shading_scene_meshes = shading_scene_mesh_attributes.get("ModOutput:{}_grp".format(asset.name()))

    if not shading_scene_meshes:
        return SanityCheckResult(
                State.WARNING,
                "Asset meshes not found in shading scene descriptor, check for possible typos"
            ) 

    missing_meshes = set(shading_scene_meshes.keys()).difference(set([mesh.split("|")[-1] for mesh in bake_output_content]))
    if missing_meshes:
        return SanityCheckResult(
            State.BLOCKING,
            "Some meshes from shading scene ModOutput are not in the bake output set",
            list(missing_meshes)
        )
    
    if len(bake_output_content) > len(shading_scene_meshes.keys()):
        return SanityCheckResult(
            State.BLOCKING,
            "Bake output set contains additional meshes not included shading scene ModOutput"
        )
    
    return SanityCheckResult(
        State.VALID,
        "All meshes of shading ModOutput are in the bake output set",
        []
    )


def bake_output_content_fnc(set_list):
    """Check that the bake output does not contain any joints.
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
    result = []
    valid_log = "All mesh have good name."
    all_geometry = cmds.ls(geometry=True, long=True)
    all_obj_in_bake_output = list_set_content(set_list.mandatory_sets, True)
    utils_elements = intersection(all_geometry, all_obj_in_bake_output)
    for item in utils_elements:
        if not item.endswith("_grpShape") and not item.endswith("_mshShape"):
            result.append(item)

    return make_log({"list of result": result, "valid log": valid_log,
                     "type of error": State.WARNING})
