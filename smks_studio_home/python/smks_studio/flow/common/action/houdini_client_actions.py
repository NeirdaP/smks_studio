import smks_kabaret.flow.relation
from kabaret import flow
from smks_kabaret import flow as smks_flow


class SupaSaveClientAction(flow.Action):

    ICON = 'rvs_publish'

    _task = flow.Parent(2)
    _context = flow.Parent()

    publish_message = flow.Param('').ui(editor='textarea', wrap=True, editable=True)
    validate = flow.Param(True).ui(editor='bool')

    # TODO: use SmksRelative to use directly Publish action of the corresponding task
    on_validate_options = smks_kabaret.flow.relation.SmksRelative(cached=True)

    CANCEL, OK = 'Cancel', 'Publish'

    def allow_context(self, context):
        try:
            self._get_publish_action()
        except AttributeError:
            return False
        try:
            import hou
        except ImportError:
            return False
        return True

    def get_child_relative_oid(self, relation):
        # use on_validate_options of targeted publish action
        if relation is SupaSaveClientAction.on_validate_options:
            try:
                self._get_publish_action()
            except AttributeError:
                pass
            else:
                options = self._get_publish_action().on_validate_options
                if options:
                    return options.oid()
        return None

    def needs_dialog(self):
        return True

    def get_buttons(self):
        try:
            import hou
        except ImportError:
            return [self.CANCEL]
        try:
            ok, message = self._context.sanity_check()
            if not ok:
                self.message.set("<font color='red'>%s</font>" % message)
                return [self.CANCEL]
        except AttributeError:
            pass

        try:
            from smks_studio.flow.common.dcc_scripts.houdini import utils
            utils.save_file()
        except Exception as err:

            return [self.CANCEL]

        publish_action = self._get_publish_action()
        buttons = publish_action.get_buttons()
        self.message.set(publish_action.message.get())
        return buttons

    def _get_publish_action(self):
        try:
            return self._task.publish
        except AttributeError:
            return self._context.get_edited_object().publish

    def run(self, button):
        publish_action = self._get_publish_action()

        if button == publish_action.CANCEL:
            return self.get_result(close=True)

        if not self.publish_message.get():
            self.message.set("<font color='red'>Please set a message</font>")
            return self.get_result(close=False)

        publish_message = publish_action.publish_message
        validate = publish_action.validate
        publish_message.set(self.publish_message.get())
        validate.set(self.validate.get())

        result = publish_action.run(publish_action.OK)

        self.message.set(publish_action.message.get())
        print(result, self.message.get())
        return result


class HoudiniContext(flow.Object):
    ICON = "houdini"

    supa_save = flow.Child(SupaSaveClientAction)


