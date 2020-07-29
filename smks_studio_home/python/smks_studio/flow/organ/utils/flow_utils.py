import traceback
import getpass
import time
import os
import logging

from kabaret import flow
from smks_kabaret.flow import SmksAction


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
        if not ui.get('hidden'):
            ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST)

    def summary(self):
        result = []
        oid = self.oid()
        session = self.root().session()
        relations, mapped_names = session.cmds.Flow.ls(oid)
        for (relation_name, relation_type, is_action, is_map, ui_config) in relations:
            if relation_type == 'Param':
                child_oid = '/'.join((oid, relation_name))
                value = session.cmds.Flow.get_value(child_oid)
                try:
                    boolean = bool(value)
                except (ValueError, TypeError):
                    continue
                else:
                    value = "<font color='#0A0'>ON</font>" if boolean else "<font color='#A00'>OFF</font>"
                result.append("\t%s:\t%s" % (relation_name.replace('_', ' ').title(), value))
        return '<ul>%s</ul>' % '\n'.join(['<li>%s</li>' % item for item in result])


class ActionMirror(flow.Action):

    def allow_context(self, context):
        if 'sub' in context.rsplit('.', 1)[-1]:
            return False
        if not self._mirrored:
            logging.getLogger('kabaret').debug("No mirrored action set for %r!" % self.oid())
            return False
        return self._mirrored.allow_context(context)

    def __init__(self, parent, name):
        super(ActionMirror, self).__init__(parent, name)
        self._mirrored = None

    def _fill_ui(self, ui):
        if self._mirrored:
            self._mirrored._fill_ui(ui)

    def set_mirrored_action(self, action):
        self._mirrored = action

    def needs_dialog(self):
        return self._mirrored.needs_dialog()

    def get_buttons(self):
        result = self._mirrored.get_buttons()
        self.message.set_default_value(self._mirrored.message.get())
        return result

    def run(self, button):
        result = self._mirrored.run(button)
        self.message.set_default_value(self._mirrored.message.get())
        return result

    def _fill_ui(self, ui):
        if not self._mirrored:
            return
        new_ui = self.root().session().cmds.Flow.get_object_ui(self._mirrored.oid())
        for key, value in new_ui.items():
            if value is not None and ui[key] is None:
                ui[key] = value


class PublishAll(SmksAction):
    ICON = 'rvs_publish'

    _parent = flow.Parent()

    publish_message = flow.Param("First version")
    validate = flow.BoolParam(False)

    _PUBLISH_BUTTON = 'Publish'
    _CANCEL_BUTTON = 'Cancel'

    def __init__(self, parent, name):
        super(PublishAll, self).__init__(parent, name)
        self._files_to_publish = []

    def action_brief(self):
        if self._files_to_publish:
            return "Publish %s and make it/them available" % \
                            ', '.join((os.path.basename(file.path()) for file in self._files_to_publish))
        return "Not available !"

    def allow_context(self, context):
        self.update_targets()
        return len(self._files_to_publish) > 0

    def needs_dialog(self):
        return True

    def get_buttons(self):
        from smks_studio.flow.organ.file.reversion_file import PublishSceneAction

        if all((not file.is_reversionned.get()) for file in self._files_to_publish):
            self.message.set('<font color="#F05656">The file is not Reversioned, cannot publish it.</font>')
            return [PublishSceneAction._CANCEL_BUTTON]
        elif all((not file.is_reversionned.get() or not file.can_publish()) for file in self._files_to_publish):
            self.message.set('<font color="#F05656">Sorry, you cannot publish this.</font>')
            return [PublishSceneAction._CANCEL_BUTTON]
        self.message.set("Publish:")
        return [PublishSceneAction._CANCEL_BUTTON, PublishSceneAction._PUBLISH_BUTTON]

    def update_targets(self):
        from smks_studio.flow.organ.file.reversion_file import _Reversion_MIXIN

        if not self._files_to_publish:
            for child in self._parent._relations:
                if isinstance(child, flow.Child):
                    if issubclass(child.related_type, _Reversion_MIXIN):
                        self._files_to_publish.append(getattr(self._parent, child.name))

    def run(self, button):
        self.update_targets()

        result = {}
        messages = []
        print(self._files_to_publish)
        for file in self._files_to_publish:
            if file.publish.allow_context('') and file.publish._PUBLISH_BUTTON in file.publish.get_buttons():
                file.publish.publish_message.set(self.publish_message.get())
                file.publish.validate.set(self.validate.get())
                sub_result = file.publish.run(button)
                if sub_result:
                    result.update(sub_result)
                    messages.append(file.publish.message.get())
        if messages:
            self.message.set('<br/>\n'.join(messages))
        return result
