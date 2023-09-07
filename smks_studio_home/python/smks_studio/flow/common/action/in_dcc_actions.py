"""
Actions which can be used in DCC (Digital Creative Content) like Maya, Nuke,
Blender...
"""
import logging

from kabaret import flow
from smks_kabaret.flow import SmksRelative, indexed_relation
from ..file.versioning import PublishWorkAction


class SupaSaveClientAction(PublishWorkAction):
    """
    Supa Save Action, it reflects the task publish action to allow publishing in
    the dcc

    .. seealso: :py:class:`smks_studio.flow.common.file.versioning.PublishAll`
    """

    HELP_LINK = "https://supadocs.supamonks.com/link/14#bkmrk-page-title"
    ICON = 'rvs_publish'

    _task = flow.Parent(2)
    _context = flow.Parent()
    # type: "smks_studio.flow.common.action.maya_client_actions.MayaContext"

    # reflect action message parameter
    message = indexed_relation(SmksRelative(default_type=flow.values.Value), 1)

    # reflect all publish parameters
    extra_message = indexed_relation(SmksRelative(default_type=flow.values.Value), 2)
    publish_message = indexed_relation(SmksRelative(default_type=flow.values.Value), 3)
    validate = indexed_relation(SmksRelative(default_type=flow.values.Value), 4)
    on_validate_options = indexed_relation(SmksRelative(default_type=flow.Object), 6)
    status = indexed_relation(SmksRelative(default_type=flow.values.Value), 7)

    CANCEL, OK = 'Cancel', 'Publish'

    def allow_context(self, context):
        try:
            publish_action = self._get_publish_action()
        except (AttributeError, NotImplementedError):
            import traceback
            traceback.print_exc()
            return False
        return publish_action.allow_context(context) if publish_action else False

    def _file_object(self):
        try:
            return self._context.get_edited_object()
        except AttributeError:
            return self._task.scene

    def get_child_relative_oid(self, relation):
        # use parameters of targeted publish action
        try:
            original_action = self._get_publish_action()
        except (AttributeError, NotImplementedError) as e:
            logging.getLogger("kabaret.smks_studio.dcc").warning(
                "Cannot find original publish action: {}".format(e)
            )
            return None
        if relation is SupaSaveClientAction.on_validate_options:
            try:
                return original_action.on_validate_options.oid()
            except AttributeError:
                return None
        if relation is SupaSaveClientAction.publish_message:
            return original_action.publish_message.oid()
        if relation is SupaSaveClientAction.extra_message:
            return original_action.extra_message.oid()
        if relation is SupaSaveClientAction.validate:
            return original_action.validate.oid()
        if relation is SupaSaveClientAction.message:
            return original_action.message.oid()

        if relation is SupaSaveClientAction.status:
            try:
                return original_action.status.oid()
            except AttributeError:
                return None
        return None

    def _save_before_publish(self):
        """
        Override this function to save the current scene according to the dcc
        used
        """
        return

    def get_buttons(self):
        try:
            self._save_before_publish()
        except Exception as err:
            self.set_warning_message("Something went wrong while saving:\n"
                                     "%s\n\nPublish aborted. " % err)
            return [self.CANCEL]
        publish_action = self._get_publish_action()
        buttons = publish_action.get_buttons()
        self.message.set(publish_action.message.get())
        self._post_action_message.set(publish_action._post_action_message.get())
        return buttons

    def _get_publish_action(self):
        try:
            return self._task.publish
        except AttributeError:
            edited_object = self._context.get_edited_object()
            try:
                return edited_object.publish if edited_object else None
            except AttributeError:
                pass
        return None

    def run(self, button):
        publish_action = self._get_publish_action()
        return publish_action.run(button)
