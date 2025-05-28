import getpass
import os

from kabaret import flow

from smks_kabaret.flow import SmksAction, SmksMap, RemoveMapItemAction
from smks_kabaret.values.choices import SmksChoiceValue, SmksMultiChoice
from smks_studio.flow.common.task.product_task import ProductTypes, WorkOrProductTypes
from smks_studio.flow.common.action.edit_action import TextEditorsAction
from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.file.path import FolderMixin


class WhenToExecuteChoice(SmksMultiChoice):

    DEFAULT_EDITOR = "smks_multichoice"

    INIT, OPEN, SAVE, PUBLISH = "Initialize", "Opening", "Before Save", "Before Publish"

    def choices(self):
        return [
            self.INIT, self.OPEN, self.SAVE, self.PUBLISH
        ]


class HookEdit(TextEditorsAction):

    def allow_context(self, context):
        return True

    def run(self, button):
        edited_path = self._get_edited_path(button)
        if not os.path.isfile(edited_path):
            try:
                os.makedirs(os.path.dirname(edited_path))
            except OSError:
                pass
            open(edited_path, 'w')
        return super(HookEdit, self).run(button)


class HookScript(File):
    """
    Hook which can be executed in an init process for the chosen product type
    # TODO: should have its own module ?
    # TODO: add an BoolParam to select the version to use
    """

    ICON = 'python'

    enabled = flow.BoolParam(True)
    work_or_product_types = flow.Param([], WorkOrProductTypes).ui(label="File Types")
    when_to_execute = flow.Param([], WhenToExecuteChoice)  # type: WhenToExecuteChoice
    product_types = flow.Param([], ProductTypes).ui(label="Product Type (Obsolete)", hidden=True, editable=False)
    only_for_user = flow.Param("").ui(placeholder="users logins: firegreen; llt; simonk;")  # UsersListString
    use_prod_ready = flow.BoolParam(True)

    edit = flow.Child(HookEdit)

    remove = flow.Child(RemoveMapItemAction)

    def path_extension(self):
        return 'py'

    def get_work_or_product_types(self):
        return self.work_or_product_types.get()

    def get_when_to_execute(self):
        return self.when_to_execute.get()

    def apply(self, flow_object, **extra_variables):
        """
        Execute valid version of Hook
        :param flow_object: flow object in which we apply the hook
        :param extra_variables: extra variables for the script
        """
        if not self.enabled.get():
            return

        only_users = self.only_for_user.get()
        if only_users.strip():
            only_users = set(user.strip() for user in only_users.split(';'))
            if self.root().session().cmds.Flow.current_user()["account_name"] not in only_users:
                return

        if self.use_prod_ready.get():
            script_filename = self.get_direct_read_path()
        else:
            script_filename = self.path()

        if not os.path.isfile(script_filename):
            self.logger.warning("The hook {} is not available".format(script_filename))
            return

        namespace = dict(
            __file__=script_filename,
            flow_object=flow_object,
            project=self.root().project()
        )
        if extra_variables:
            namespace.update(extra_variables)

        print("Apply", self, " with variables ", namespace)
        try:
            exec(open(script_filename).read(), namespace, namespace)
        except Exception as e:
            import traceback
            self.logger.warning("The hook {} failed:\n{}".format(self.name(), str(e)))
            traceback.format_exc()


class AddHookAction(SmksAction):
    _hooks = flow.Parent()
    hook_name = flow.Param("")

    DEFAULT_MESSAGE = "Add new hook"
    OK = "Add"

    def run(self, button):
        if button is self.CANCEL:
            return
        if not self.hook_name.get():
            return self.set_error_message("Please set a hook name")
        self._hooks.add(self.hook_name.get())
        self._hooks.touch()


class HookScriptsMap(SmksMap, FolderMixin):
    """
    See :class:`HookScript`
    """

    ICON = 'python'

    add_hook = flow.Child(AddHookAction)

    @classmethod
    def mapped_type(cls):
        return HookScript

    def columns(self):
        return ['Name', 'Summary']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()
        row['Summary'] = item.summary()

    def get_hooks(self, for_product, when):
        """
        get hook according to product type
        :param BaseWork|BaseProduct for_product: the product or work in which the hook will be executed
        :param str when: the step when the hook should be executed, see WhenToExecuteChoice
        :rtype: list[HookScript]
        """
        hooks = []
        for hook in self.mapped_items():
            if when not in hook.get_when_to_execute():
                continue
            if for_product.type_name() in hook.get_work_or_product_types():
                hooks.append(hook)
        return hooks
