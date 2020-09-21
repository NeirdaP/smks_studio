import os


def set_bab_workspace():
    import bpy

    script_dir = os.path.dirname(__file__)
    video_edit_workspace = os.path.join(script_dir, "blender_scripts.blend")
    video_edit_workspace_id = "BAB Workspace"
    if video_edit_workspace_id not in bpy.data.workspaces:
        bpy.ops.workspace.append_activate(idname=video_edit_workspace_id, filepath=video_edit_workspace)
    bpy.context.window.workspace = bpy.data.workspaces[video_edit_workspace_id]


def register():
    pass
