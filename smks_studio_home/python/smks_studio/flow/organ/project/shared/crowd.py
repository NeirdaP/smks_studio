"""
Shared crowd module
"""
from kabaret import flow
from smks_studio.flow.common.action.maya_client_actions import MayaContext
from smks_studio.flow.common.file.golaem_cache import ExportCrowdCacheAction


class AddCrowdArchiverAction(flow.Action):
    """
    Temporary button to add crowd archiver if does not exist
    (should be created by default at initialization of a crowd scene)
    """
    ICON = "golaem_black"

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        from smks_studio.flow.common.dcc_scripts.maya import utils
        manager = golaem.get_crowd_manager()
        archiver = golaem.get_crowd_archiver()
        if not utils.cmds.listConnections("{}.inCrowdArchiver".format(manager)):
            utils.cmds.connectAttr("{}.message".format(archiver), "{}.inCrowdArchiver".format(manager))




class CrowdContext(MayaContext):

    task = flow.Parent().ui(hidden=True)
    export_cache = flow.Child(ExportCrowdCacheAction)
    add_archiver = flow.Child(AddCrowdArchiverAction)

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()

