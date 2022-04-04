# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import json
import logging
from kabaret import flow
from smks_studio.flow.burrow.work_files.maya import MayaWork
from smks_studio.flow.burrow.project.asset.mod import MayaModContext


class MayaSetupContext(MayaModContext):
    pass


class MayaSetupWork(MayaWork):
    asset = flow.Parent(4).ui(hidden=True)
    _maya_context = flow.Child(MayaSetupContext)  # type: MayaSetupContext

    def get_valid_versions(self):
        return self.file.get_valid_versions()

    def post_configure_scene(self, worker, is_update):
        import maya.cmds as cmds
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya import generate_alembic
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        from smks_studio.flow.common.dcc_scripts.maya.rig_add_fix import fix_rig_add

        super(MayaSetupWork, self).post_configure_scene(worker, is_update)

        meshes = generate_alembic.list_all_msh()
        maya_utils.add_objects_to_set(meshes, get_bksn_name(self._asset.name()),
                                      worker.message)

        all = cmds.ls("|ALL")
        if not all:
            all = cmds.group(empty=True, n='ALL')
        else:
            all = all[0]

        geo = cmds.ls("|ALL|GEO")
        if not geo:
            geo = cmds.group(empty=True, n='GEO', parent=all)
        else:
            geo = geo[0]

        for mesh in meshes:
            if not cmds.objExists(mesh):
                continue
            if not cmds.listRelatives(mesh, p=True):
                cmds.parent(mesh, geo)

        fix_rig_add(worker.message)
