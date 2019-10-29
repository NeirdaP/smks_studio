
import traceback
import getpass
import time
import logging

from kabaret import flow


class ParentLoggedFuncAction(flow.Action):

    FUNC_NAME = None # define this in subclasses
    AUTORIZED_USERS = ['dee', 'firegreen', 'max', 'zwib', 'simon']

    _parent = flow.Parent()

    recursive = flow.BoolParam(False)
    print_progress = flow.BoolParam(False)

    def __init__(self, *args, **kwargs):
        super(ParentLoggedFuncAction, self).__init__(*args, **kwargs)
        self._log_fh = None

    def allow_context(self, context):
        return getpass.getuser() in self.AUTORIZED_USERS

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Go']

    def run(self, button):
        if self._log_fh is not None:
            raise Exception("LOG FH NOT NONE !!!")

        method = getattr(self._parent, self.FUNC_NAME)
        logger = self.log_progress
        self._start_log()
        try:
            method(logger, self.recursive.get())
        except Exception as err:
            traceback.print_exc()
            self.log_progress('Error: %s'%(err,))
        finally:
            self._stop_log()

    def _start_log(self):
        import time
        import os

        path = (
            self.root().project().get_work_path()
            +'/LOG_{}_{}.txt'.format(
                self.FUNC_NAME,
                time.time()
            )
        )
        if os.path.exists(path):
            time.sleep(.3)
            self._start_log()
            return

        self._log_fh = open(path, 'w')
        self.log_progress(
            'Starting ParentLoggedFuncAction {} by {} on {}'.format(
                self.oid(), getpass.getuser(), time.ctime()
            )
        )

    def _stop_log(self):
        self.log_progress('Closing Log.')
        self._log_fh.close()
        self._log_fh = None

    def log_progress(self, *txt):
        stamp = '[{}]'.format(time.ctime())
        message = ' '.join(
            str(i) for i in (stamp,)+txt
        )+'\n'
        if self.print_progress.get():
            logging.getLogger('kabaret.organ.utils').debug(message)
        self._log_fh.write(message)


class SyncWithDiskAction(ParentLoggedFuncAction):

    ICON = ('icons.gui', 'user-admin')

    FUNC_NAME = '_sync_with_disk'


class OnValidateOptions(flow.Object):

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST)



