"""
Mod (Modelisation) Module
"""
import os
# lib imports

import kabaret.flow as flow
# smks_studio.flow.organ imports

from .asset_task import AssetTask
from smks_studio.flow.common.event_log import EventLog

from smks_studio.utils.flow_utils import OnValidateOptions
from smks_studio.flow.common.file.file import File, InjectFileAction
from smks_studio.flow.common.file.versioning import PublishAll
from smks_studio.flow.common.jobs.local_job import MayaLocalJob, OrganLocalJob


class OnValidateParams(OnValidateOptions):

    ICON = 'rvs_valid'

    initialize_missing_setup = flow.Param(True).ui(editor='bool').ui(label='Init Setup if it does not exists').watched()

    def child_value_changed(self, child_value):
        self.touch()


# TODO: update unit test
'''class ModUnitTest(OrganLocalJob):

    _mod = flow.Parent()

    def run_job(self, worker):'''


class OldModUnitTest(MayaLocalJob):

    _mod = flow.Parent()

    def run_job(self, worker):
        import logging
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_module
        from smks_studio.flow.common.dcc_scripts.maya import unit_test

        worker.set_log_filename(self.get_log_filename())
        logger = logging.getLogger('kabaret.organ.maya')

        def print_message(text):
            logger.debug(text)

        scene_path = self._mod.scene.path()
        maya_module.open_scene(scene_path, self._mod.get_maya_settings_dict(), print_message)
        unit_test.make_mod_test_scene()

        self._mod.tools.add_to_BKSN.run('')
        self._mod.tools.supa_save.publish_message.set("UNIT TEST")
        self._mod.tools.supa_save.validate.set(True)
        self._mod.tools.supa_save.run(self._mod.tools.supa_save.OK)


class InjectZtlFilesAction(InjectFileAction):

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return True
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.LEAD_ARTIST)

    def run(self, button):
        import shutil
        if button == self.CANCEL:
            return
        src = self.source_file.get()
        if not src.upper().endswith(".ZTL"):
            self.message.set("<font color='#AA5555'>%r is not a .ztl file</font>" % src)
            return self.get_result(close=False)
        if not os.path.isfile(src):
            self.message.set("<font color='#AA5555'>%r is not a valid path</font>" % src)
            return self.get_result(close=False)
        if not self._file.is_versioned():
            self._file.add_to_versioning()
        shutil.copyfile(src, self._file.path())
        if self.publish.get():
            self._file.do_publish("Copy from %s" % os.path.basename(src), True)
        self._file.touch()
        self._file._mng.parent.touch()


class ZTLFile(File):

    inject_file = flow.Child(InjectZtlFilesAction).ui(label='Inject ZTL file')
    _asset = flow.Parent(2)

    def path_basename(self):
        asset_name = self._asset.name()
        asset_type = type(self._asset).__name__.rsplit('.', 1)[-1].upper()
        task_name = 'Modeling'
        return asset_type + '_' + asset_name + '_' + task_name + '.ztl'


class Mod(AssetTask):

    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/modeling"

    ICON = 'mod'

    files = flow.Child(ZTLFile)
    publish = flow.Child(PublishAll)

    with flow.group("Pipe Stuff"):
        on_validate_options = flow.Child(OnValidateParams)
        log = flow.Child(EventLog).ui(hidden=True)

    # TODO: refactor mod unit test
    # _unit_test = flow.Child(ModUnitTest)

    def on_validate(self, rvs_file):
        do_init_setup = self.on_validate_options.initialize_missing_setup.get()
        if not do_init_setup:
            self.log.add_entry('Validate', 'Configured to not init setup.')
            return 

        # TODO: adapt for rig task
        """setup = self.asset.setup
        if os.path.exists(setup.scene.path()):
            self.log.add_entry('Validate', 'Setup already exists, nothing to do.')
        else:
            self.log.add_entry('Validate', 'Running Setup Initialization.')
            setup.scene.initialize.run(setup.scene.initialize.OK)"""

    def unit_test(self):
        import logging

        logger = logging.getLogger('kabaret.organ.mod.test')

        logger.debug("Building")
        # TODO: refactor mod unit test
        #self._unit_test.submit().wait()
