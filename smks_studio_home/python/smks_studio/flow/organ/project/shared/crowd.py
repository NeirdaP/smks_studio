"""
Shared crowd module
"""
import logging
import os
from kabaret import flow
from smks_kabaret.flow import SmksAction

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


class RepathLayoutFiles(SmksAction):

    ICON = 'golaem'

    _layout_group = flow.Parent(2)

    def run(self, button):
        import shutil
        import maya.cmds as cmds

        proxies = cmds.ls(type="SimulationCacheProxy")
        if not proxies:
            logging.getLogger("kabaret.smks_studio.maya").error("Cannot find any proxies")
            return
        proxies = [proxy for proxy in proxies if proxy]

        proxy = proxies[0]
        cache_path = cmds.getAttr("%s.inputCacheDir" % proxy) or ''


        try:
            current_layout = cmds.getAttr("%s.layoutFiles[0].path" % proxy)
        except RuntimeError:
            current_layout = ''

        # should be done in the simulation cache exportation
        cmds.setAttr("%s.inputCacheDir" % proxy, cache_path.replace('\\', '/').replace('/WORK/', '/SYSTEM/RVS/REPO/'),
                     type="string")

        layout_path = self._layout_group.crowd_layout.path()
        try:
            os.makedirs(os.path.dirname(layout_path))
        except OSError:
            pass
        if current_layout and os.path.isfile(current_layout):
            shutil.copyfile(current_layout, layout_path)
        elif not os.path.isfile(layout_path):
            with open(layout_path, 'w') as fp:
                fp.write("{\"layoutFileVersion\": 1}")

        self._layout_group.crowd_layout.add_to_versioning()
        cmds.setAttr("%s.layoutFiles[0].path" % proxy, layout_path, type="string")
        logging.getLogger("kabaret.smks_studio.maya").info("%s has been updated" % proxy)


class LoadGolaemAction(flow.Action):

    ICON = "golaem"

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()


class ReleaseGolaemLicenseAction(flow.Action):

    ICON = "golaem_black"

    def needs_dialog(self):
        return False

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.release_golaem_license()


class CheckSavedWithPle(flow.Action):
    ICON = "golaem_black"

    def needs_dialog(self):
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        if golaem.is_saved_with_ple():
            self.message.set("Oh Nooo, Your scene is saved with PLE :'(")
        else:
            self.message.set("Your good, scene is not saved with PLE :D")

        return True

    def get_buttons(self):
        return ["OK Bro"]

    def run(self, button):
        pass


class CrowdContext(MayaContext):

    task = flow.Parent().ui(hidden=True)
    check_scene = flow.Child(CheckSavedWithPle)
    load_golaem = flow.Child(LoadGolaemAction)
    release_golaem_license = flow.Child(ReleaseGolaemLicenseAction)
    add_archiver = flow.Child(AddCrowdArchiverAction)

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()


class CrowdFXContext(CrowdContext):

    export_cache = flow.Child(ExportCrowdCacheAction)
    repath_layout_file = flow.Child(RepathLayoutFiles)

