import logging

from kabaret import flow
from smks_kabaret.flow import SmksAction, SmksRelative, indexed_relation
from ..file.versioning import PublishWorkAction


class SupaSaveClientAction(PublishWorkAction):

    ICON = 'rvs_publish'

    _task = flow.Parent(2)
    _context = flow.Parent()

    message = indexed_relation(SmksRelative(default_type=flow.values.Value), 1)
    publish_message = indexed_relation(SmksRelative(default_type=flow.values.Value), 2)
    validate = indexed_relation(SmksRelative(default_type=flow.values.Value), 3)
    on_validate_options = indexed_relation(SmksRelative(default_type=flow.Object), 4)

    CANCEL, OK = 'Cancel', 'Publish'

    def allow_context(self, context):
        try:
            self._get_publish_action()
        except (AttributeError, NotImplementedError):
            return False
        return True

    def get_child_relative_oid(self, relation):
        # use on_validate_options of targeted publish action
        try:
            original_action = self._get_publish_action()
        except (AttributeError, NotImplementedError) as e:
            logging.getLogger("kabaret.smks_studio.dcc").warning(
                "Cannot find original publish action: {}".format(e)
            )
            return None
        if relation is SupaSaveClientAction.on_validate_options:
            print(relation, original_action.on_validate_options.oid())
            try:
                return original_action.on_validate_options.oid()
            except AttributeError:
                return None
        if relation is SupaSaveClientAction.publish_message:
            return original_action.publish_message.oid()
        if relation is SupaSaveClientAction.validate:
            return original_action.validate.oid()
        if relation is SupaSaveClientAction.message:
            return original_action.message.oid()
        return None

    def _save_before_publish(self):
        """
        Override this function to save the current scene according to the dcc
        used
        """
        return

    def get_buttons(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        try:
            self._save_before_publish()
        except Exception as err:
            self.set_warning_message("Something went wrong while saving:\n"
                                     "%s\n\nPublish aborted. " % err)
            return [self.CANCEL]

        publish_action = self._get_publish_action()
        return publish_action.get_buttons()

    def _get_publish_action(self):
        try:
            return self._task.publish
        except AttributeError:
            return self._context.get_edited_object().publish

    def run(self, button):
        publish_action = self._get_publish_action()
        return publish_action.run(button)

