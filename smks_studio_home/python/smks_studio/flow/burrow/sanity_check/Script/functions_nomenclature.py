from functools import wraps
import pymel.core as pm
from smks_studio.flow.burrow.sanity_check.Script.functions_output import get_set_output_content
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import *
from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckResult
from smks_studio.flow.common.dcc_scripts.maya import utils
from smks_studio.flow.common.dcc_scripts.maya.process.startup import _SESSION

try:
    import maya.cmds as cmds
    import pymel.core as pm
    import maya.OpenMaya as om
    import maya.mel as mel
except ImportError:
    cmds = pm = om = mel = None

"""
All the functions present in the 'Nomenclature' category.
"""


def decorator(function):
    @wraps(function)  # essential to conserve the doc
    def check_input(set_list, option=""):
        output_content = get_set_output_content(set_list, option)
        if output_content.state == State.ERROR:
            return output_content
        else:
            return function(set_list)

    return check_input


def check_textures_names(set_list):
    """
    Check if textures are correctly named after their shader
    """
    from smks_studio.flow.common.dcc_scripts.maya.process.startup import _SESSION
    work = _SESSION.kabaret_context._mng.parent
    task = work.get_task()
    asset = task.get_asset()
    prefix = "{}_{}".format(asset.ASSET_SHORT_TYPE.lower(), asset.name())

    shaders_groups = cmds.ls(type="shadingEngine")
    message = "All textures are correctly named"
    state = State.VALID
    result = set()
    for shader_group in shaders_groups:
        surface_shaders = cmds.listConnections("{}.surfaceShader".format(shader_group))
        for surface_shader in surface_shaders:
            surface_shader_elements = surface_shader.split("_")
            try:
                lowered_type_surface_shader = "{}_{}".format(
                    surface_shader_elements[0].lower(),
                    "_".join(surface_shader_elements[1:])
                )

                if lowered_type_surface_shader.startswith(prefix):
                    surface_shader_base_name = surface_shader[len(prefix)+1:].split("_")[0]

                else:
                    surface_shader_base_name = surface_shader.split("_")[0]

            except IndexError:
                result.add(surface_shader)
                continue
            assumed_texture_prefix = "{}_{}".format(prefix, surface_shader_base_name)
            source_textures = utils.get_connected_nodes_recursively(
                shader_group,
                node_type="file",
                source=True,
                destination=False
            )
            for source_texture in source_textures:
                texture_file_path = utils.cmds.getAttr("{}.fileTextureName".format(source_texture))
                texture_base_name = texture_file_path.split("/")[-1]

                texture_base_name_elements = texture_base_name.split("_")
                lowered_type_texture_base_name = "{}_{}".format(
                    texture_base_name_elements[0].lower(),
                    "_".join(texture_base_name_elements[1:])
                )
                try:
                    if (lowered_type_texture_base_name.startswith(assumed_texture_prefix)
                            and lowered_type_texture_base_name[len(assumed_texture_prefix)] == "_"):
                        continue
                    else:
                        result.add(source_texture)
                except IndexError:
                    result.add(source_texture)

    if result:
        message = "These nodes have incorrects textures files paths"
        state = State.BLOCKING

    return SanityCheckResult(state, message, list(result))


def homonyms_fnc(set_list):
    """
    Check for identically named objects.
    """
    set_output_name = ""
    children = cmds.ls()

    if set_list.task_name != "Facial":
        output_content = get_set_output_content(set_list)
        if output_content.state == State.ERROR:
            return output_content
        else:
            set_output_name = "in the set output '{}'".format(set_list.mandatory_sets[0])
            children = utils.list_set_content(set_list.mandatory_sets, True)

    # Create a dict of all transforms key: full path value: name
    all_transforms = dict()
    for child in children:
        if cmds.objectType(child, isType='transform'):
            if set_list.is_compound_asset:
                all_transforms[child] = child.split("|")[-1]
            else:
                all_transforms[child] = child.split("|")[-1].split(":")[-1]

    all_unique_name = list(set(all_transforms.values()))

    dict_result = dict()
    for item in all_unique_name:
        # List all path(=key) with the same name(=value)
        result = [path for (path, name) in all_transforms.items() if name == item]

        if len(result) > 1:
            dict_result[item] = result

    if len(dict_result) == 0:
        message = "There is no homonym present {}.".format(set_output_name)
        return SanityCheckResult(State.VALID, message, [])
    else:
        result = []
        for items in dict_result.values():
            for item in items:
                result.append(item)
        message = "List of objects with the same name {} :\n".format(set_output_name)
        return SanityCheckResult(State.BLOCKING, message, result)


def check_transform_prefix_fnc(set_list):
    """
    Check that all transform nodes in scene are prefixed with asset name and type
    param: set_list list[maya xform] Unusued, only for SC conformance
    return: SanityCheckResult Blocking if prefixes missing else Valid
    """

    def get_current_asset_type_and_name():
        work = _SESSION.kabaret_context._mng.parent
        task = work.get_task()
        asset = task.get_asset()
        asset_name = asset.name()
        asset_short_type = asset.ASSET_SHORT_TYPE
        return asset_short_type, asset_name

    def get_transform_nodes():
        """
        Use pymel to list and store all unique valid transform nodes
        return: set(pymel.core.nodeTypes.Transform)
        """
        def is_valid(obj):
            shapes = obj.getShapes()
            if shapes:
                for shape in shapes:
                    if not isinstance(shape, pm.nt.Camera):
                        return obj
            else:
                if not isinstance(obj, (pm.nt.Joint, pm.nt.Constraint)):
                    return obj
            
        selection = set()
        for transform_node in pm.ls(type='transform'):
            if is_valid(transform_node):
                selection.add(transform_node)
            transform_node_children = pm.listRelatives(transform_node, children=True, type='transform')
            for child in transform_node_children:
                if is_valid(child):
                    selection.add(child)
        return selection

    badly_prefixed_nodes = []
    asset_type_prefix, asset_name_prefix = (result + "_" for result in get_current_asset_type_and_name())

    for node in get_transform_nodes():
        # Node name stripped of namespace
        node_name = node.split(":")[-1]
        
        # Check asset type must be lowercase
        if not node_name.startswith(asset_type_prefix.lower()):
            badly_prefixed_nodes.append(node)
        else:
            node_name = node_name[len(asset_type_prefix):]
            # Check asset name case sensitive
            if not node_name.startswith(asset_name_prefix):
                badly_prefixed_nodes.append(node)
    
    if badly_prefixed_nodes:
        return SanityCheckResult(State.BLOCKING, f"The following node(s) doesn't start(s) with : '{asset_type_prefix.lower()}{asset_name_prefix}'", badly_prefixed_nodes)
    else:
        return SanityCheckResult(State.VALID, f"All transform nodes start with : '{asset_type_prefix.lower()}{asset_name_prefix}'", [])


@decorator
def shape_names_fnc(set_list):
    """Check that the shape names correspond to their parent transforms.
    """
    set_output_name = set_list.mandatory_sets[0]
    obj_in_set = get_set_output_content(set_list).found_items
    result = []

    for obj in obj_in_set:
        parent_name = obj.split("|")[-2]
        shape_name = obj.split("|")[-1]

        if set_list.task_name == "Rig" and ":" in parent_name:
            break
        if shape_name != "{}Shape".format(parent_name):
            result.append(obj)

    if not result:
        message = "All shape names correspond to their parent transform in " \
            "the set output '{}'.".format(set_output_name)
        return SanityCheckResult(State.VALID, message, [])
    else:
        message = "List of objects whose shape names does not match with their parent " \
            "transform :\n"
        return SanityCheckResult(State.BLOCKING, message, result)


def fix_shape_names(result):
    """Fix for 'shape_name_fnc'.
    """
    for obj in result.found_items:
        parent_name = obj.split("|")[-2]
        new_name = "{}Shape".format(parent_name)
        cmds.rename(obj, new_name)


def root_group_fnc(set_list):
    """Check that the root group exists, is unique and contains at least one element.
    """
    root_group_name = set_list.root_group
    selection = cmds.ls(root_group_name)
    roots = list_root()
    if selection is not None and not selection:
        message = "Root group '{}' does not exist.".format(root_group_name)
        return SanityCheckResult(State.BLOCKING, message, [])
    else:
        node = cmds.listRelatives(selection[0], children=True)
        if not node:
            message = "Root group '{}' is empty.".format(root_group_name)
            if set_list.task_name == "Rig":
                return SanityCheckResult(State.WARNING, message, [])
            else:
                return SanityCheckResult(State.BLOCKING, message, [])
        else:
            if root_group_name in roots:
                message = "Root group '{}' is the only root group.".format(root_group_name)
                if set_list.task_name == "Rig":
                    if len(roots) != 1:
                        message = "Root group '{}' is not the only root group.".format(
                                        root_group_name
                                    )
                        return SanityCheckResult(State.WARNING, message, roots)
                    else:
                        return SanityCheckResult(State.VALID, message, [])
                else:
                    return SanityCheckResult(State.VALID, message, [])
            else:
                message = "Root group '{}' is not a root group.".format(root_group_name)
                return SanityCheckResult(State.BLOCKING, message, [])


def posing_output_fnc(set_list):
    """If posing output exists, check for any elements that are shared with the task's set output.
    """
    if len(set_list.posing_sets) > 0:
        posing_output = set_list.posing_sets[0]
        selection = cmds.ls(posing_output)
        if len(selection) > 0:
            node = cmds.listRelatives(selection, children=True)
            node_output = cmds.listRelatives(set_list.mandatory_sets, children=True)
            result = []
            for item in node:
                if item in node_output:
                    result.append(item)
            if len(result) > 0:
                blocking_message = "The following element{s} {is_are} shared between the posing " \
                    "output '{posing_output}' and the set output '{set_output}' :".format(
                        s="s" if len(result) > 1 else "",
                        is_are="s" if len(result) > 1 else "",
                        posing_output=posing_output,
                        set_output=set_list.mandatory_sets
                    )
                return SanityCheckResult(State.BLOCKING, blocking_message, result)
            else:
                valid_message = "The posing output '{posing_output}' and the set output " \
                    "'{set_output}' does not share any element.".format(
                        posing_output=posing_output,
                        set_output=set_list.mandatory_sets
                    )
                return SanityCheckResult(State.VALID, valid_message, [])
        else:
            valid_message = "The posing output '{}' is empty.".format(posing_output)
            return SanityCheckResult(State.VALID, valid_message, [])
    else:
        error_message = "No posing output found."
        return SanityCheckResult(State.ERROR, error_message, [])
