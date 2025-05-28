from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckResult
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State
try:
    import maya.cmds as cmds
except ImportError:
    cmds = None


def check_objects_under_meshes_fnc(set_list):
    misplaced_objects = set()
    for mesh in cmds.ls(type="mesh"):
        transform = cmds.listRelatives(mesh, parent=True)
        if not transform:
            continue
        all_descendants = cmds.listRelatives(transform, allDescendents=True)
        for descendant in all_descendants:
            if not cmds.objectType(descendant) == "mesh":
                misplaced_objects.add(descendant)
    if misplaced_objects:
        return SanityCheckResult(
            State.BLOCKING,
            "No object should be parented to a transform containing a mesh. "
            "Following objects are located under a mesh:",
            list(misplaced_objects))
    else:
        return SanityCheckResult(State.VALID, "", [])
