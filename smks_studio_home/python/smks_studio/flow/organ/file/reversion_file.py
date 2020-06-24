from __future__ import absolute_import

# lib imports

import os
import time
import getpass
import logging

from collections import OrderedDict

import kabaret.flow as flow
from kabaret.app import resources

# smks_studio.flow.organ imports
from smks_studio.flow.organ.utils.flow_utils import OnValidateOptions

from ..action.edit_action import ExtensionBasedEditAction, TextEditorsAction
from ..organ_procs import utils as reversion_utils

from ..file.file import File, Folder, PushJobs, PushJob, PushAction
from ..file.browsing.browser import Browser

# smks_studio imports
import reversion3.client


class ToggleHistoryShowRevisionsAction(flow.Action):
    _history = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._history._show_revisions.set(not self._history._show_revisions.get())
        self._history.touch()


class _AbstractPublishAction(flow.Action):
    ICON = 'rvs_publish'

    _PUBLISH_BUTTON = 'Publish'
    _CANCEL_BUTTON = 'Cancel'

    _file = flow.Parent()

    publish_message = flow.Param('')
    validate = flow.Param(True).ui(editor='bool')
    on_validate_options = flow.Connection(OnValidateOptions).ui(expanded=False)

    def _file_object(self):
        raise NotImplementedError

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True
        # return not self._file_object().is_reversionned.get() or not self._file_object().can_publish()
    
    def compute_child_value(self, child_value):
        if child_value is self.on_validate_options:
            try:
                self.on_validate_options.set(self._file.on_validate_options)
            except AttributeError:
                try:
                    self.on_validate_options.set(self._file.get_on_validate_options())
                except AttributeError:
                    pass
        else:
            super(_AbstractPublishAction, self).compute_child_value(child_value)

    def get_buttons(self):
        if not self._file_object().is_reversionned.get():
            self.message.set('<font color="red">The file is not Reversioned, cannot publish it.</font>')
            return [self._CANCEL_BUTTON]
        elif not self._file_object().can_publish():
            self.message.set('Sorry, you cannot publish this.')
            return [self._CANCEL_BUTTON]
        else:
            self.message.set("Make your work available:")
            return [self._CANCEL_BUTTON, self._PUBLISH_BUTTON]

    def run(self, button):
        import string

        if button == self._CANCEL_BUTTON:
            return self.get_result()
        if button != self._PUBLISH_BUTTON:
            self.message.set('Unknonw action %r ?!?' % (button,))
            return self.get_result(close=False)

        publish_message = str(self.publish_message.get())
        printable = set(string.printable)
        for x in publish_message:
            if x not in printable:
                self.message.set("<font color='#F05656'>You cannot use %r in your message !</font>" % x)
                self.publish_message.set('')
                return self.get_result(close=False)

        if not publish_message:
            self.message.set('Please Enter a Publish Message!')
            return self.get_result(close=False)

        also_validate = self.validate.get() and True or False

        self.message.set('Publishing')
        file_object = self._file_object()
        result = file_object.do_publish(publish_message, also_validate)

        file_object.locked_by.touch()
        file_object.touch()
        return result


class FakePublishAction(flow.Action):
    ICON = 'rvs_publish'

    _PUBLISH_BUTTON = 'Publish'
    _CANCEL_BUTTON = 'Cancel'

    _file = flow.Parent()

    validate = flow.Param(True).ui(editor='bool')
    on_validate_options = flow.Mirror(OnValidateOptions).ui(expanded=False)

    def _file_object(self):
        return self._file

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType

        if self._file_object().is_reversionned.get():
            return False
        if not os.path.exists(self._file_object().path()):
            return False
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        return UserType.get_level_of(current_user['type']) >= UserType.get_level_of(UserType.PROD)

    def compute_child_value(self, child_value):
        if child_value is self.on_validate_options:
            try:
                self.on_validate_options.set(self._file.on_validate_options)
            except AttributeError:
                try:
                    self.on_validate_options.set(self._file.get_on_validate_options())
                except AttributeError:
                    pass
        else:
            super(FakePublishAction, self).compute_child_value(child_value)

    def get_buttons(self):
        self.message.set("<font color='orange'><b>Fake publish ! Do it if you're sure you to know "
                         "what you are doing !</b></font>")
        return [self._PUBLISH_BUTTON]

    def run(self, button):
        if button == self._CANCEL_BUTTON:
            return self.get_result()

        also_validate = bool(self.validate.get())

        file_object = self._file_object()
        result = self.get_result(close=True)
        result = file_object.do_fake_publish(also_validate)

        file_object.locked_by.touch()
        file_object.touch()
        return result


class PublishEntryAction(_AbstractPublishAction):
    _file = flow.Parent(4)

    def _file_object(self):
        return self._file


class ValidateAction(flow.Action):
    ICON = 'validate'

    _entry = flow.Parent()
    _history = flow.Parent(2)

    _CONFIRM_BUTTON = 'Validate this revision'
    _REVALIDATE_BUTTON = 'Re-Validate to trigger pipeline.'
    _NOTHING_BUTTON = 'Ok :/'

    def get_buttons(self):
        if not self._history._file.is_revision_public(self._entry._revision.get()):
            self.message.set('You can\'t validate private revision.')
            return [self._NOTHING_BUTTON]

        elif reversion3.client.Client.VALID in self._entry.versions.get():
            self.message.set('This revision is already validated.')
            return [self._REVALIDATE_BUTTON]

        else:
            self.message.set('This will make this revision used by all dependencies.')
            return [self._CONFIRM_BUTTON]

    def needs_dialog(self):
        return True

    def run(self, button):
        if button not in (self._CONFIRM_BUTTON, self._REVALIDATE_BUTTON):
            return

        revision_name = self._entry._revision.get()
        rvs = self._history._file.get_client()
        msg, ok = rvs.set_version('VALID', revision_name)
        if not ok:
            self.message.set('ERROR: ' + str(msg))
            raise RuntimeError("Cannot Re-Validate:" + msg)
        else:
            self._history._file.touch()  # update parent summary
            self._history.touch()
            return self._history._file.trigger_on_validate()


class ValidateLastVersion(flow.Action):

    _reversionned_object = flow.Parent()

    ICON = 'validate'

    def allow_context(self, context):
        return self._reversionned_object.is_reversionned.get() and not self._reversionned_object.locked_by.get()

    def needs_dialog(self):
        return False

    def run(self, button):
        revision_name = self._reversionned_object.get_last_version().name
        try:
            self._reversionned_object.do_validate(revision_name)
        except Exception as err:
            self.message.set('ERROR: '+str(err))
            raise
        else:
            self.message.set('Revision Validated.')
            self._reversionned_object.touch()
            self._reversionned_object.open_history.history.touch()


class AddVersionAction(flow.Action):
    ICON = 'add'

    _entry = flow.Parent()
    _history = flow.Parent(2)

    new_versions = flow.Param('')

    _USE_FIELD_BUTTON = 'Use "New Versions" field'
    _NOTHING_BUTTON = 'Ok :/'

    def _get_addable_user_versions(self):
        versions = self._entry.versions.get()
        return [v for v in self._history._file.get_user_version_names() if v not in versions]

    def get_buttons(self):
        if not self._history._file.is_revision_public(self._entry._revision.get()):
            self.message.set('You can\'t add a version to a private revision.')
            return [self._NOTHING_BUTTON]
        else:
            self.message.set(
                'Enter the names of the versions to add here (separated with space) or click a version name to add it.')
            return [self._USE_FIELD_BUTTON] + self._get_addable_user_versions()

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self._NOTHING_BUTTON:
            return

        if button == self._USE_FIELD_BUTTON:
            versions = [v.strip() for v in self.new_versions.get().split()]
        else:
            versions = [button]

        self.message.set('Adding %i version(s).' % (len(versions),))
        revision_name = self._entry._revision.get()
        rvs = self._history._file.get_client()
        errors = []
        for v in versions:
            msg, ok = rvs.set_version(v, revision_name)
            if not ok:
                errors.append(msg)
                self.message.set('ERROR: ' + '\n'.join(errors))
        if not errors:
            self.message.set('Versions %r added.' % (versions,))

        self._history._file.history.touch()


class RemoveVersionAction(flow.Action):
    ICON = 'delete'

    _entry = flow.Parent()
    _history = flow.Parent(2)

    _NOTHING_BUTTON = 'Ok :/'

    def get_buttons(self):
        versions = self._history._file.filter_user_version_names(self._entry.versions.get())
        if versions:
            self.message.set('Click the Version to remove')
            return versions
        else:
            self.message.set('No version to remove here.')
            return [self._NOTHING_BUTTON]

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self._NOTHING_BUTTON:
            return

        version = button
        rvs = self._history._file.get_client()
        msg, ok = rvs.remove_version(version)
        if not ok:
            self.message.set('Error: ' + msg)
        else:
            self.message.set('Version %r removed.' % (version,))

        self._history._file.history.touch()


class TextEditEntryAction(TextEditorsAction):
    _entry = flow.Parent()

    def _get_edited_path(self, button):
        path = self._entry.get_filename()
        return path.replace('/', '\\')


class EditEntryAction(ExtensionBasedEditAction):
    ICON = 'rvs_rev'

    EDITOR_NAME = 'Revision Editor'

    _entry = flow.Parent()

    def _get_edited_path(self, button):
        path = self._entry.get_filename(force_revision=True)
        return path.replace('/', '\\')


class EntryBrowser(Browser):
    entry = flow.Parent()

    def get_root_path(self):
        return self.entry.get_dirname(force_revision=True)

    def _filter_entry(self, entry):
        basename = entry.basename
        return (
                not basename.startswith('.')
                and
                entry.extension != 'rvs'
                and
                '==' not in basename
        )


class UseThisVersionAsWorkAction(flow.Action):
    ICON = 'reset'

    _entry = flow.Parent()
    _file = flow.Parent(4)

    publish = flow.SessionParam(False).ui(editor='bool')

    CANCEL, OK = 'Cancel', 'Overwrite gro !'

    def needs_dialog(self):
        return True

    def get_buttons(self):
        timestamp = self._entry.time.get()
        self.message.set("<font color='orange'><b>You are going to overwrite the current"
                         "version with this one (from %s)</b></font>" %
                         time.strftime("%a, %d %b %Y %H:%M:%S", time.localtime(timestamp)))
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        import shutil
        shutil.copyfile(self._entry.get_filename(), self._file.path())
        if self.publish.get():
            self._file.do_publish("Reset to %s" % self._entry._revision.get())
        self._file.touch()
        return self.get_result(goto=self._file.oid())



class ReVersionHistoryEntry(flow.Object):
    # TODO: use a memory value store here !

    _history = flow.Parent()

    _revision = flow.SessionParam('').ui(editable=False)
    owner = flow.SessionParam('Unknown').ui(editable=False)
    time = flow.SessionParam(0).ui(editable=False)
    rev_type = flow.SessionParam('').ui(editable=False)
    versions = flow.SessionParam(list).ui(editable=False)
    message = flow.SessionParam('').ui(editable=False)
    file_exists = flow.SessionParam(True).ui(editable=False).ui(editor='bool')
    infos = flow.SessionParam(dict()).ui(editable=False)

    validate = flow.Child(ValidateAction).ui(group='rvs_top_action')

    add_version = flow.Child(AddVersionAction).ui(group='rvs_action')
    remove_version = flow.Child(RemoveVersionAction).ui(group='rvs_action')
    use_this_as_work = flow.Child(UseThisVersionAsWorkAction).ui(group='rvs_action')

    open = flow.Child(EditEntryAction)
    text_edit = flow.Child(TextEditEntryAction)

    content = flow.Child(EntryBrowser)

    def get_filename(self, force_revision=False):
        versions = self.versions.get()
        if versions and not force_revision:
            version = versions[0]
            revision = None
        else:
            version = None
            revision = self._revision.get()
        return self._history._file.get_version_path(version, revision)

    def get_dirname(self, force_revision=False):
        versions = self.versions.get()
        if versions and not force_revision:
            version = versions[0]
            revision = None
        else:
            version = None
            revision = self._revision.get()
        return self._history._file.get_version_folder(version, revision)


class ReVersionHistoryEntry_VALID(ReVersionHistoryEntry):
    ICON = 'rvs_valid'


class ReVersionHistoryEntry_WORK(ReVersionHistoryEntry):
    ICON = 'rvs_work'


class ReVersionHistoryEntry_MYWORK(ReVersionHistoryEntry):
    ICON = 'rvs_my_work'

    publish = flow.Child(PublishEntryAction)


class ReVersionHistoryEntry_VER(ReVersionHistoryEntry):
    ICON = 'rvs_ver'


class ReVersionHistoryEntry_UNNAMEDVER(ReVersionHistoryEntry):
    ICON = 'rvs_unnamed_ver'


class ReVersionHistoryEntry_REV(ReVersionHistoryEntry):
    ICON = 'rvs_rev'


class ReversionFileHistory(flow.DynamicMap):  # ported from Map to DirtyMap, might by ugly :p

    _file = flow.Parent()

    _show_revisions = flow.Param(False).ui(editor='bool')
    toggle_revisions = flow.Child(ToggleHistoryShowRevisionsAction)

    @classmethod
    def mapped_type(cls):
        return ReVersionHistoryEntry

    def __init__(self, parent, name):
        super(ReversionFileHistory, self).__init__(parent, name)
        self._entries_cache = OrderedDict()

    def _configure_child(self, child):
        entry = self._entries_cache[child.name()][0]
        child._revision.set(entry.name)
        child.rev_type.set(entry.rev_type)
        child.time.set(entry.timestamp)
        child.versions.set(entry.vers)
        child.owner.set(entry.owner)
        child.message.set(entry.msg)
        child.file_exists.set(entry.file_exists)
        child.infos.set(entry.infos)

    def columns(self):
        return ['Time', 'Versions', 'Owner', 'Exists', 'Message', 'Infos']

    def clear_cache(self):
        '''
        Remove all Objects from the Map.
        '''
        if self._entries_cache:
            item_names = self._entries_cache.keys()
            self._entries_cache = None

            for name in item_names:
                try:
                    self._mng.children[name]
                except KeyError:
                    pass
                else:
                    del self._mng.children[name]

    def refresh_cache(self):
        self.clear_cache()
        self._entries_cache = OrderedDict()
        show_revisions = self._show_revisions.get() and True or False
        rvs = self._file.get_client()
        if not rvs.is_reversionned:
            return {}

        rows = self._file.get_client().get_entries(not show_revisions, None)

        for index, row in enumerate(reversed(rows)):
            T = None  # use default
            entry_name = 'Entry_%04d' % (index,)
            self._entries_cache[entry_name] = (row, T)

    def ensure_cache_is_updated(self):
        if self._entries_cache is None:
            self.refresh_cache()

    def has_mapped_name(self, name):
        self.ensure_cache_is_updated()
        return name in self._entries_cache.keys()

    def mapped_names(self, page_num=0, page_size=None):
        self.refresh_cache()
        return self._entries_cache.keys()

    def get_mapped(self, name):
        if not self._entries_cache:
            self.refresh_cache()
        return super(ReversionFileHistory, self).get_mapped(name)

    def _get_mapped_item_type(self, mapped_name):
        try:
            self.ensure_cache_is_updated()
            if self._entries_cache[mapped_name][1] is not None:
                return self._entries_cache[mapped_name][1]
        except KeyError:
            pass
        return super(ReversionFileHistory, self)._get_mapped_item_type(mapped_name)

    def _fill_row_cells(self, row, item):
        infos = item.infos.get()
        infos_text = []
        if 'stolen_to' in infos:
            infos_text.append('Stolen to ' + infos['stolen_to'])
        if 'published_to' in infos:
            infos_text.append('Published to ' + infos['published_to'])
        if 'grab_empty_by' in infos:
            infos_text.append('Grab emtpy by ' + infos['grab_empty_by'])
        infos_text = ', '.join(infos_text)
        row.update(
            dict(
                Time=time.ctime(item.time.get()),
                Versions=', '.join(item.versions.get()),
                Owner=item.owner.get(),
                Exists=not item.file_exists.get() and 'X' or '',
                Message=item.message.get().strip().replace('\n', ' | '),
                Infos=infos_text
            )
        )

    def _fill_row_style(self, style, item, row):
        my_login = getpass.getuser()

        vers = item.versions.get()
        if item.rev_type.get() == 'p':  # public revision
            if 'VALID' in vers:
                style['icon'] = ReVersionHistoryEntry_VALID.ICON
            elif vers:
                style['icon'] = ReVersionHistoryEntry_VER.ICON
            else:
                style['icon'] = ReVersionHistoryEntry_UNNAMEDVER.ICON
        else:  # working revision
            if 'WORK' in item.versions.get():
                if item.owner.get() == my_login:
                    style['icon'] = ReVersionHistoryEntry_MYWORK.ICON
                else:
                    style['icon'] = ReVersionHistoryEntry_WORK.ICON
            else:
                style['icon'] = ReVersionHistoryEntry_REV.ICON


# class PublishAction(flow.Action):
#
#    ICON = 'rvs_publish'
#
#    _MESSAGE_PRESETS_BUTTONS = ['WIP', 'To Review']
#    _PUBLISH_BUTTON = 'Publish'
#
#    _file = flow.Parent()
#
#    publish_message = flow.Param('')
#    validate = flow.Param(True)
#
#    def get_buttons(self):
#        if not self._file.can_publish():
#            self.message.set('Sorry, you cannot publish this.')
#            return ['Ok...']
#        else:
#            self.message.set('')
#            if not self.publish_message.get():
#                self._buttons = list(self._MESSAGE_PRESETS_BUTTONS)
#            else:
#                return [self._PUBLISH_BUTTON]
#
#    def run(self, button):
#        if button in self._MESSAGE_PRESETS_BUTTONS:
#            self.publish_message.set(button)
#            return
#
#        if button != self._PUBLISH_BUTTON:
#            return
#
#        publish_message = self.publish_message.get()
#        if not publish_message:
#            self.message.set('Please Enter a Publish Message!')
#            return
#
#        also_validate = self.validate.get() and True or False
#
#        self.message.set('Publishing')
#        message, succeed = self._file.do_publish(publish_message, also_validate)
#        if succeed:
#            self.message.set('Publish done, refreshing history...')
#            self._file.history.refresh_history.run(None)
#            self.message.set('Done.')
#        else:
#            self.message.set('ERROR: '+message)


class PublishSceneAction(_AbstractPublishAction):
    _file = flow.Parent()

    def _file_object(self):
        return self._file

    def get_buttons(self):
        if not self._file_object().is_reversionned.get() or not self._file_object().can_publish():
            self.message.set("<font color='#F05656'>You Cannot Publish this, you have not the lock !</font>")
            return [self._CANCEL_BUTTON]
        if self._file.local_mode.get():
            return [self._CANCEL_BUTTON, self._PUBLISH_BUTTON]
        return super(PublishSceneAction, self).get_buttons()

    def run(self, button):
        if button == self._CANCEL_BUTTON:
            return
        if self._file.local_mode.get():
            self._file._push_and_publish.publish_message.set(self.publish_message.get())
            self._file._push_and_publish.validate.set(self.validate.get())
            return self.get_result(next_action=self._file._push_and_publish.oid())
        return super(PublishSceneAction, self).run(button)


class PublishFolderAction(_AbstractPublishAction):
    _folder = flow.Parent()

    def _file_object(self):
        return self._folder


class PublishScenesAction(flow.Action):
    publish_message = flow.Param('__ Publish All __')

    CANCEL, OK = "Cancel", "Publish"

    ICON = "rvs_publish"

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def scenes(self):
        raise NotImplementedError()

    def scenes_to_validate(self):
        scenes = self.scenes()
        return [
            scene
            for scene in scenes
            if scene.exists.get() and (not scene.is_reversionned.get() or scene.locked_by.get())
        ]

    def get_buttons(self):
        self.message.set("Publish:" + '\n- '.join([''] + [
            "%s: %s" % (scene._mng.parent.name(), scene.name())
            for scene in self.scenes_to_validate()
        ]))
        return [self.CANCEL, self.OK]

    def run(self, button):
        error = False
        message = ''

        logger = logging.getLogger('kabaret.organ.reversion')

        for scene in self.scenes_to_validate():
            # prevent pipeline trigger
            msg, ok = reversion_utils.publish_file(scene.path(), self.publish_message.get(), True, logger.debug)
            if not ok:
                error = True
                message = message + '\n' + msg
            scene.touch()
            scene._mng.parent.touch()
        if error:
            self.message.set("Something went wrong:" + message)
            return self.get_result(close=False)
        return self.get_result()


class AddToReVersionAction(flow.Action):
    SHOW_IN_PARENT_INLINE = False

    DOIT_BUTTON = 'Add to reversion'
    CANCEL_BUTTON = 'Cancel'

    _file = flow.Parent()

    def allow_context(self, context):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.TECH):
            return False
        return not self._file.is_reversionned.get()

    def get_buttons(self):
        if self._file.is_reversionned.get():
            self.message.set('The file is already under ReVersion.')
            return [self.CANCEL_BUTTON]
        else:
            self.message.set('This file is not under ReVersion\n(And might not even exists...)')
            return [self.DOIT_BUTTON]

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self.CANCEL_BUTTON:
            return
        self._file.do_add_to_reversion()
        self._file.touch()


class StealWorkAction(flow.Action):
    ICON = 'steal'
    SHOW_IN_PARENT_INLINE = False

    _file = flow.Parent()

    _NOTHING_BUTTON = 'Ok :/'

    def allow_context(self, context):
        if not self._file.is_reversionned.get():
            return False

        locker, has_lock = self._file.get_lock_infos()
        if has_lock:
            return False

        if locker is None:
            return False
        return True

    def get_buttons(self):
        if not self._file.is_reversionned.get():
            self.message.set('Cannot steal: file is not reversioned!')
            return [self._NOTHING_BUTTON]

        locker, has_lock = self._file.get_lock_infos()
        if has_lock:
            self.message.set('You already have the Lock!')
            return [self._NOTHING_BUTTON]

        if locker is None:
            self.message.set('Nobody has the Lock, can\'t steal it!')
            return [self._NOTHING_BUTTON]

        self.message.set('%r has the lock.' % (locker,))
        return ['Let it be mine!!!']

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == self._NOTHING_BUTTON:
            return

        rvs = self._file.get_client()
        msg, ok = rvs.steal()

        if not ok:
            self.message.set('ERROR: ' + msg)
        else:
            self.message.set('The file is now yours!')

        self._file.history.touch()
        self._file.touch()


class TrashWorkAction(flow.Action):
    ICON = 'delete'

    SHOW_IN_PARENT_INLINE = False

    _file = flow.Parent()

    _DO_IT_BUTTON = 'Yes, I am!'
    _NOTHING_BUTTON = 'Ok :/'

    def allow_context(self, context):
        if not self._file.is_reversionned.get():
            return False

        locker, has_lock = self._file.get_lock_infos()
        if has_lock:
            return True

        if locker is None:
            return False
        return False

    def get_buttons(self):
        if not self._file.is_reversionned.get():
            self.message.set('Cannot trash: file is not revresioned.')
            return [self._NOTHING_BUTTON]

        locker, has_lock = self._file.get_lock_infos()
        if not has_lock:
            self.message.set('You do not have the Lock!')
            return [self._NOTHING_BUTTON]

        if locker is None:
            self.message.set('Nobody has the Lock, can\'t trash it!')
            return [self._NOTHING_BUTTON]

        self.message.set('Are you sure you want to trash the WORK revision?\n!!! NO UNDO !!!.')
        return [self._DO_IT_BUTTON, 'Nope... Let me think about it just a little more please...']

    def needs_dialog(self):
        return True

    def run(self, button):
        if button != self._DO_IT_BUTTON:
            return

        rvs = self._file.get_client()
        msg, ok = rvs.trash()

        if not ok:
            self.message.set('ERROR: ' + msg)
        else:
            self.message.set('The revision has been trashed!')
        if self._file.local_mode.get():
            self._file.local_mode.set(False)
        self._file.history.touch()
        return self.get_result(goto=self._file.oid())


class _Reversion_MIXIN(object):
    '''
    This mixin must be inherited along with an Object with the interface:
        _parent -> Parent
        is_reversionned -> Dirty
        add_to_reversion -> Child Action
        locked_by -> Dirty
        steal_work -> Child Action
        history -> Child(ReversionFileHistory)

    NB: When using this mixin class, be sure to have it first in the inherited classe list!
    '''

    def __init__(self, *args, **kwargs):
        super(_Reversion_MIXIN, self).__init__(*args, **kwargs)
        self._rvs_client = reversion3.client.Client(user=getpass.getuser())

    def get_client(self):
        filename = self.path()  # note how we dont use a child value here...
        self._rvs_client.set_path(filename)
        return self._rvs_client

    def child_touched(self, child):
        if child is self.history:
            self.touch()

    def compute_child_value(self, child_value):
        if child_value == self.is_reversionned:
            self._compute_is_reversionned()

        elif child_value == self.locked_by:
            self._compute_locked_by()

        else:
            super(_Reversion_MIXIN, self).compute_child_value(child_value)

    def _compute_is_reversionned(self):
        rvs = self.get_client()
        self.is_reversionned.set(rvs.is_reversionned)

    def _compute_locked_by(self):
        rvs = self.get_client()
        if not rvs.is_reversionned:
            self.locked_by.set(None)
        else:
            self.locked_by.set(rvs.get_locker(force_read=True))

    def do_add_to_reversion(self):
        import time
        self.path_ensure_exists()
        rvs = self.get_client()
        if rvs.is_reversionned:
            return
        rvs.add_to_reversion()
        self.history.touch()
        self.is_reversionned.touch()
        self.exists.touch()
        self.touch()
        self._mng.parent.touch()
        time.sleep(1)

    def get_valid_filename(self):
        return self.get_version_path("VALID")

    def is_editable(self):
        locker, is_you = self.get_lock_infos()
        return not locker or is_you

    def get_lock_infos(self):
        '''
        Returns the login of the locker or None, and True if the current user has the lock.
        '''
        rvs = self.get_client()
        return rvs.get_locker(), rvs.has_lock()

    def can_publish(self):
        rvs = self.get_client()
        if not rvs.has_lock():
            return False
        return True

    def do_publish(self, message, also_validate):
        import time
        if also_validate:
            message += '\nversion=VALIDATE'

        rvs = self.get_client()
        if not rvs.is_reversionned:
            self.do_add_to_reversion()
        else:
            msg, ok = rvs.publish(message)
            if not ok:
                raise Exception(msg)
        self.history.touch()
        self.touch()
        self._mng.parent.touch()
        time.sleep(1.5)
        if also_validate:
            return self.do_validate_version('HEAD')
        return None

    def do_fake_publish(self, also_validate):
        import shutil
        rvs = self.get_client()
        if rvs.is_reversionned:
            raise Exception("Cannot fake publish !"
                            " This file is actually reversionned so use the real publish !")
        shutil.copy2(self.path(), self.get_version_path("HEAD"))
        self.touch()
        self._mng.parent.touch()
        if also_validate:
            return self.do_validate(None)
        return None

    def do_validate_version(self, version):
        rvs = self.get_client()
        revision_name = rvs.get_version_revision(version)
        if revision_name is None:
            raise Exception('Could not validate version %r (version not found).' % (version,))
        return self.do_validate(revision_name)

    def do_add_version_to_version(self, new_version, target_version):
        rvs = self.get_client()
        revision_name = rvs.get_version_revision(target_version)
        msg, ok = rvs.set_version(new_version, revision_name)
        if not ok:
            raise Exception(msg)
        self.history.touch()
        if new_version == 'VALID':
            return self.trigger_on_validate()
        return None

    def do_validate(self, revision_name):
        import shutil
        if not revision_name:
            path = self.path()
            valid_name = 'VALID=' + os.path.basename(path)
            shutil.copyfile(path, os.path.join(os.path.dirname(path), valid_name))
        else:
            rvs = self.get_client()
            msg, ok = rvs.set_version('VALID', revision_name)
            if not ok:
                raise Exception(msg)
            self.history.touch()
        return self.trigger_on_validate()

    def trigger_on_validate(self):
        refs = self._mng.refs()
        session = self.root().session()
        to_remove = []
        for oid in refs:
            try:
                parent_oid = session.cmds.Flow.get_parent_oid(oid)
            except:
                to_remove.append(oid)
            else:
                try:
                    session.cmds.Flow.set_value(parent_oid + '/dirty', True)
                except (AttributeError, TypeError):
                    pass
        for oid in to_remove:
            class FakeObject:
                @staticmethod
                def oid():
                    return oid

            self._mng.remove_ref(FakeObject)
        try:
            self._mng.parent.on_validate
        except AttributeError:
            return None
        else:
            return self._mng.parent.on_validate(self)

    def do_trash(self, force_user=False):
        '''
        If force_user is not True, only the locking user can trash.
        '''
        rvs = self.get_client()
        return rvs.trash(force_user)

    #    def print_mro(self):
    #        print(self.__class__.__mro__)

    def summary(self, prefix='', suffix=''):
        text = ['Available']
        if not os.path.exists(self.path()):
            image = resources.get('icons.flow', 'dead_file')
            text[0] = "<font color='#C42'> Not initialized</font>"
        elif not self.is_reversionned.get():
            image = resources.get('icons.flow', 'dead_file')
            text[0] = "<font color='#C42'> Not reversionned</font>"
        else:
            locker, is_you = self.get_lock_infos()
            if locker:
                if is_you:
                    owner = ("edit", "#9FB", "<b>You are working on</b>")
                else:
                    owner = ("lock", "#F85", locker)
                image = resources.get('icons.flow', owner[0])
                text[0] = "<font color='%s'> %s</font>" % (owner[1], owner[2])
            else:
                image = resources.get('icons.flow', 'unlock')
                text[0] = "<font color='#9BA'> Available</font>"
                if not self.is_validated():
                    text[0] += "<br/>\n<font color='#F85'> Last version not validated.</font>"
                else:
                    text[0] += "<br/>\n<font color='#5F8'> Valid.</font>"
        sum_up = '<table><tr>'
        if prefix:
            sum_up += "<td>%s</td>" % prefix
        if image:
            sum_up += '<td valign=\"middle\"><img src="%s" height="20"/></td>' % image
        sum_up += "<td valign=\"middle\"> %s</font></td></tr>" % text[0]
        for t in text[1:]:
            sum_up += "<tr><td valign=\"middle\"> %s</font></td></tr>" % t
        if suffix:
            sum_up += "<td>%s</td>" % suffix
        sum_up += "</table>"
        return sum_up

    def is_revision_public(self, revision_name):
        return reversion3.client.Client.is_revision_public(revision_name)

    def get_user_version_names(self):
        '''
        Returns a list of all version names set by the user.
        '''
        rvs = self.get_client()

        entries = rvs.get_entries(public_only=True, progress=None)
        versions = []

        def static_versions(_versions):
            return [v for v in _versions if not rvs.is_dynamic_versions(v)]

        for e in entries:
            versions.extend(static_versions(e.vers))
        return versions

    def filter_user_version_names(self, version_names):
        '''
        Returns the list of version name in version_names that are set by the user.
        '''
        return [v for v in version_names if not reversion3.client.Client.is_dynamic_versions(v)]

    def get_valid_versions(self, incremental_versions_only=True):
        rvs = self.get_client()

        try:
            entries = rvs.get_entries(public_only=True, progress=None)
        except reversion3.client.UnreversionedError:
            return []

        versions = []
        for e in entries:
            if 'VALID' in e.vers:
                versions = list(e.vers)
                break
        logging.getLogger('kabaret.smks_studio.file').debug('--->' + str(versions))

        if incremental_versions_only:
            incr_vers = self.get_incremental_versions()
            versions = [v for v in versions if v in incr_vers]

        return versions

    def get_incremental_versions(self):
        '''
        Returns a sorted list of the versions with one letter and trailing number(s).
        '''
        rvs = self.get_client()

        try:
            entries = rvs.get_entries(public_only=True, progress=None)
        except reversion3.client.UnreversionedError:
            return []

        versions = []

        def static_versions(_versions):
            return [v for v in _versions if not rvs.is_dynamic_versions(v)]

        for e in entries:
            versions.extend(static_versions(e.vers))

        def v_to_int(_v):
            try:
                return int(_v[1:])
            except:
                return 0

        sortable = [(v_to_int(v), v) for v in versions]
        sortable.sort(reverse=True)
        return [v for i, v in sortable if i is not None]

    def get_last_version(self):
        rvs = self.get_client()
        return rvs.get_last_version()

    @classmethod
    def get_next_version(cls, incremetal_versions, default_prefix='V', forced_prefix=None):
        '''
        Returns the next version following the given ones.
        (incremetal_versions must be ordered like the return value of get_incremental_versions())
        '''
        if not incremetal_versions:
            return default_prefix + '1'
        prefix = forced_prefix or incremetal_versions[0][0]
        last = 0
        for v in incremetal_versions:
            try:
                last = int(v[1:])
            except (ValueError, TypeError):
                pass
            else:
                break
        return '%s%s' % (prefix, last + 1)

    def _get_at(self, version, revision):
        if version is not None and revision is not None:
            raise ValueError('Cannot get at version and at revision at the same time.')

        path = self.path()
        dir, name = os.path.split(path)
        if version is not None:
            return os.path.join(dir, '%s=%s' % (version, name))

        if revision is not None:
            return os.path.join(dir, '.rvs', name, 'revisions', revision, name)

    def get_version_path(self, version=None, revision=None, in_repo=False):
        '''
        Returns the versioned file or folder at the given version or revision.
        It is an error to specify both version and revision.
        If in_repo is True, the path will be the repo path (not managed by rvs, but faster)
        '''
        rvs = self.get_client()
        path = self._get_at(version, revision)
        if in_repo and rvs.is_reversionned:
            repo_root, repo_path = self.root().project().get_repo_path(path)
            return os.path.join(repo_root, repo_path)
        return path

    def get_revision_path(self, revision, in_repo=False):
        '''
        Returns the versioned file or folder at the given version or revision.
        It is an error to specify both version and revision.
        If in_repo is True, the path will be the repo path (not managed by rvs, but faster)
        '''
        path = self._get_at(None, revision)
        if in_repo:
            repo_root, repo_path = self.root().project().get_repo_path(path)
            return os.path.join(repo_root, repo_path)
        return path

    def create_new_revision(self, publish_msg=None, also_validate=True, version=None):
        '''
        Creates a new empty revision (used for folders).
        If publish_msg is not None, the new revision is published.
        If published and also_validate is True, the published revision will be validated.
        If published and version is not None, the published revision will have this version flaged.
        '''
        self.do_add_to_reversion()

        rvs = self.get_client()
        err_msg, ok = rvs.grab_empty()
        if not ok:
            raise Exception('Error while Grabbing Empty %r:\n%s' % (
                self.oid(), err_msg
            )
                            )
        logging.getLogger('kabaret.smks_studio.file').debug('\n'.join((
            "#",
            "# Waiting...",
            "# For the server...",
            "# To acknowledge...",
            "# This new version !",
            "# ..."
        )))
        time.sleep(2)
        logging.getLogger('kabaret.smks_studio.file').debug("# Should be Ok by now (finger crossed!)")

        if not publish_msg:
            return

        if also_validate and 'VALIDATE' not in publish_msg:
            publish_msg += '\nVALIDATE'

        if version is not None:
            if 'version:' + version not in publish_msg:
                publish_msg += '\nversion:' + version

        err_msg, ok = rvs.publish(publish_msg)
        if not ok:
            raise Exception(
                'Error publishing %r with error message:\n%s' % (self.oid(), err_msg,)
            )

    def get_version_folder(self, version, revision=None, in_repo=False):
        return os.path.dirname(self.get_version_path(version, revision, in_repo))

    def is_validated(self):
        '''
        Returns True if the VALID version is the HEAD version
        '''
        rvs = self.get_client()
        v_rev = rvs.get_version_revision('VALID')
        if v_rev is None:
            return False
        h_rev = rvs.get_version_revision('HEAD')
        if v_rev != h_rev:
            return False
        return True

    def get_last_reversion(self):
        '''
        Returns last revision
        '''
        rvs = self.get_client()
        rev = rvs.get_version_revision('WORK')
        if not rev:
            rev = rvs.get_version_revision('HEAD')
        return rvs._get_revision_entry(rev)

    def get_direct_read_path(self, revision_path=False):
        # Return the VALID version in repository:
        if revision_path:
            rvs = self.get_client()
            rev = rvs.get_version_revision('VALID')
            return self.get_revision_path(revision=rev, in_repo=True)
        return self.get_version_path(version='VALID', in_repo=True)

    def get_direct_write_path(self):
        # ensure exists and is reversionned:
        self.do_add_to_reversion()
        import time
        time.sleep(1)

        # Truncate the file to create a WORK revision (this also assert we have or can obtain the rvs lock)
        with open(self.path(), 'w'):
            pass

        # Return the WORK version in repository:
        write_path = self.get_version_path(version='WORK', in_repo=True)
        return write_path

    def get_future_direct_write_path(self):
        '''same as get_direct_write_path() but does not prepare the path to be writable.'''
        return self.get_version_path(version='WORK', in_repo=True)


class PushAndPublishJob(PushJob):
    publish = flow.Param(False).ui(editor='bool')
    stash = flow.Param(False).ui(editor='bool')
    publish_message = flow.Param("")
    also_validate = flow.Param(False).ui(editor='bool')

    def run_job(self, worker):
        import tempfile
        import shutil

        nb_step = 100

        worker.set_log_filename(self.get_log_filename())

        stash_file = ''
        if self.stash.get():
            stash_file = tempfile.mktemp()
            worker.set_progress(10, nb_step, "Stash Push.")
            shutil.copyfile(self._file.working_path(), stash_file)

        worker.set_progress(20, nb_step, 'Pushing')
        self._file.push_to_remote(self.remove_local.get(),
                                  lambda progress, message:
                                  self.watch_progress(worker, 20 + progress * 0.55, message))

        worker.set_progress(80, nb_step, "Publish.")
        result = None
        if self.publish.get():
            result = self._file.do_publish(self.publish_message.get(), self.also_validate.get())

        if self.stash.get():
            worker.set_progress(90, nb_step, "Stash Pop.")
            shutil.copyfile(stash_file, self._file.working_path())

        worker.set_progress(100, nb_step, "Done.")
        return result


class PushAndPublishJobs(PushJobs):

    @classmethod
    def mapped_type(cls):
        return PushAndPublishJob


class PushAndPublishAction(PushAction):
    remove_local = flow.Param(PushAction.remove_local.get_default_value,
                              PushAction.remove_local.related_type).ui(editor='bool', hidden=True)
    publish_message = flow.Param("").ui()
    validate = flow.Param(False).ui(editor='bool')
    stash = flow.Param(False).ui(editor='bool', label="Keep Local Mode")

    def _configure_job(self, job, button):
        job.publish.set(True)
        job.publish_message.set(self.publish_message.get())
        job.also_validate.set(self.validate.get())
        job.stash.set(self.stash.get())
        job.remove_local.set(not self.stash.get())


class PushAndAskPublishAction(PushAction):
    publish = flow.SessionParam(True).ui(editor='bool')

    def _configure_job(self, job, button):
        job.publish.set(False)

    def run(self, button):
        if button == self.CANCEL:
            return
        if self.publish.get():
            self._file._push_and_publish.remove_local.set(self.remove_local.get())
            return self.get_result(next_action=self._file._push_and_publish.oid())
        return super(PushAndAskPublishAction, self).run(button)


class HistoryGroupVersions(ReversionFileHistory):
    ICON = 'rvs_rev'

    _file = flow.Parent(2)

    def _get_mapped_item_type(self, mapped_name):
        try:
            return self._file.version_entry_type()
        except AttributeError:
            return super(HistoryGroupVersions, self)._get_mapped_item_type(mapped_name)


class HistoryGroup(flow.Object):
    _file = flow.Parent()

    versions = flow.Child(HistoryGroupVersions).ui(expanded=True)

    def columns(self):
        return self.versions.columns()

    def clear_cache(self):
        self.versions.clear_cache()

    def has_mapped_name(self, name):
        return self.versions.has_mapped_name(name)

    def mapped_names(self, page_num=0, page_size=None):
        return self.versions.mapped_names(page_num, page_size)

    def get_mapped(self, name):
        return self.versions.get_mapped(name)

    def mapped_items(self):
        return self.versions.mapped_items()


class OpenHistoryAction(flow.Action):
    ICON = 'time'

    _file = flow.Parent()
    history = flow.Child(HistoryGroupVersions).ui(expanded=TrashWorkAction)

    OK = 'Close'

    def allow_context(self, context):
        return self._file.is_reversionned.get()

    def columns(self):
        return self.versions.columns()

    def clear_cache(self):
        self.versions.clear_cache()

    def has_mapped_name(self, name):
        return self.versions.has_mapped_name(name)

    def mapped_names(self, page_num=0, page_size=None):
        return self.versions.mapped_names(page_num, page_size)

    def get_mapped(self, name):
        return self.versions.get_mapped(name)

    def mapped_items(self):
        return self.versions.mapped_items()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.OK]

    def run(self, button):
        return self.get_result()


class ReversionFile(_Reversion_MIXIN, File):
    _parent = flow.Parent()

    sum_up = flow.Computed(cached=False).ui(editor='label', label='')
    exists = flow.Computed().ui(hidden=True)
    local_mode = flow.Param(File.local_mode.get_default_value(), File.local_mode.related_type) \
        .ui(editable=False, editor="bool", hidden=True)

    explore = File.explore.ui(hidden=True)

    with flow.group('Reversion'):
        add_to_reversion = flow.Child(AddToReVersionAction).ui(hidden=True)
        steal_work = flow.Child(StealWorkAction)
        trash_work = flow.Child(TrashWorkAction).ui(hidden=True)
        history = flow.Child(HistoryGroup).ui(hidden=True)
        open_history = flow.Child(OpenHistoryAction)

        publish = flow.Child(PublishSceneAction)
        validate_last_version = flow.Child(ValidateLastVersion)
        fake_publish = flow.Child(FakePublishAction)

        is_reversionned = flow.Computed(cached=False).ui(editor='bool', hidden=True)
        locked_by = flow.Computed(cached=False).ui(hidden=True)

    with flow.group("Local Mode"):
        push_jobs = flow.Child(PushAndPublishJobs).ui(hidden=True)

    with flow.group('utils'):
        dependencies = flow.Child(File.dependencies.related_type)

    _push_and_publish = flow.Child(PushAndPublishAction)

    def object_from_path(self, path):
        basename = os.path.basename(path)
        basename = basename.split('=')[-1]
        if basename == self.path_basename():
            return self
        return None

    def compute_child_value(self, child_value):
        if child_value is self.sum_up:
            sum_up = ""
            if not self.exists.get():
                sum_up = "<font color='#C42'>File not initialized.</font>"
            elif not self.is_reversionned.get():
                sum_up = "<font color='#C42'>File not reversionned.</font>"
            else:
                locker, is_you = self.get_lock_infos()
                if locker:
                    if is_you:
                        owner = ("#9CA", "You")
                    else:
                        owner = ("#F85", locker)
                    sum_up = "<font color='%s'>%s lock this file.</font>" % owner
                else:
                    sum_up = "<font color='#9CA'>Available.</font>"
                    if not self.is_validated():
                        sum_up += "<br/>\n<font color='#F85'>Last version not validated.</font>"
                    else:
                        sum_up += "<br/>\n<font color='#5F8'> Valid.</font>"
            if self.local_mode.get():
                sum_up += "<br/>\n<font color='#AB5'>Local Mode Activated (Dependencies in local disk)</font>"
            self.sum_up.set("<h4>%s</h4>" % sum_up)
        else:
            
            return super(ReversionFile, self).compute_child_value(child_value)
        
    def summary(self, prefix='', suffix=''):
        sum_up = super(ReversionFile, self).summary(prefix, suffix)
        jobs_summary = self.pull_jobs.summary()
        if jobs_summary:
            sum_up += "<br/>\n\t" + jobs_summary
        jobs_summary = self.push_jobs.summary()
        if jobs_summary:
            sum_up += "<br/>\n\t" + jobs_summary
        return sum_up


class ReversionFolder(_Reversion_MIXIN, Folder):
    ICON = 'folder'

    _parent = flow.Parent()

    sum_up = flow.Computed(cached=False).ui(editor='label', label='')
    exists = flow.Computed().ui(hidden=True)
    is_reversionned = flow.Computed(cached=False).ui(editor='bool', hidden=True)
    add_to_reversion = flow.Child(AddToReVersionAction)

    locked_by = flow.Computed(cached=False).ui(hidden=True)
    steal_work = flow.Child(StealWorkAction)
    trash_work = flow.Child(TrashWorkAction)
    history = flow.Child(HistoryGroup).ui(hidden=True)

    with flow.group('Reversion'):
        open_history = flow.Child(OpenHistoryAction)
        publish = flow.Child(PublishFolderAction)
        validate_last_version = flow.Child(ValidateLastVersion)

    def get_version_folder(self, version, revision=None, in_repo=False):
        '''
        Overridden to use same path as get_version_path()
        '''
        return self.get_version_path(version, revision, in_repo)

    def get_valid_dirname(self):
        return self.get_valid_filename()

    def get_valid_filename(self):
        d, b = os.path.split(self.dirname.get())
        return os.path.join(d, 'VALID=' + b)

    def object_from_path(self, path):
        path = path.split('=')[-1]
        if self.path_basename() in path:
            return self
        return None

    def compute_child_value(self, child_value):
        if child_value is self.sum_up:
            sum_up = ""
            if not self.exists.get():
                sum_up = "<font color='#C42'>File not initialized.</font>"
            elif not self.is_reversionned.get():
                sum_up = "<font color='#C42'>File not reversionned.</font>"
            else:
                locker, is_you = self.get_lock_infos()
                if locker:
                    if is_you:
                        owner = ("#9CA", "You")
                    else:
                        owner = ("#F85", locker)
                    sum_up = "<font color='%s'>%s lock this file.</font>" % owner
                else:
                    sum_up = "<font color='#9CA'>Available.</font>"
                    if not self.is_validated():
                        sum_up += "<br/>\n<font color='#F85'>Last version not validated.</font>"
                    else:
                        sum_up += "<br/>\n<font color='#5F8'> Valid.</font>"
            self.sum_up.set("<h4>%s</h4>" % sum_up)
        else:
            return super(ReversionFolder, self).compute_child_value(child_value)
