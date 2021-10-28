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
    ICON = "glm_crowd_archiver"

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

    ICON = 'glm_repath_layout'

    _layout_group = flow.Parent(2)

    def run(self, button):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        import maya.cmds as cmds

        logger = logging.getLogger("kabaret.smks_studio.maya")

        proxies = cmds.ls(type="SimulationCacheProxy") or []
        proxies = [proxy for proxy in proxies if proxy]
        if not proxies:
            logger.error("Cannot find any proxies")
            return

        proxy = proxies[0]
        cache_path = cmds.getAttr("%s.inputCacheDir" % proxy) or ''

        # should be done in the simulation cache exportation
        cmds.setAttr("%s.inputCacheDir" % proxy, cache_path.replace('\\', '/').replace('/WORK/', '/SYSTEM/RVS/REPO/'),
                     type="string")

        layout_path = self._layout_group.crowd_layout.path()
        utils.retarget_attribute_path(proxy, "layoutFiles[0].path", layout_path,
                                      default_content="{\"layoutFileVersion\": 1}", messager=logger.info)
        self._layout_group.crowd_layout.add_to_versioning()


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


class CheckSceneLicense(flow.Action):
    ICON = "glm_check_license"

    def needs_dialog(self):
        from smks_studio.flow.common.dcc_scripts.maya import golaem
        license_data = golaem.check_scene_license()
        self.message.set(license_data)
        return True

    def get_buttons(self):
        return ["OK Bro"]

    def run(self, button):
        pass


class CrowdContext(MayaContext):

    task = flow.Parent().ui(hidden=True)
    check_scene_license = flow.Child(CheckSceneLicense)
    load_golaem = flow.Child(LoadGolaemAction)
    release_golaem_license = flow.Child(ReleaseGolaemLicenseAction)
    add_archiver = flow.Child(AddCrowdArchiverAction)

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()


class CrowdFXContext(CrowdContext):

    export_cache = flow.Child(ExportCrowdCacheAction)
    repath_layout_file = flow.Child(RepathLayoutFiles)

