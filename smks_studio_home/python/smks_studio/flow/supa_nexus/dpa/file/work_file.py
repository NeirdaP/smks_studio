"""
This module contains the base class of "work" object. A "Work" is an object which contains
a file which can be manipulated/edited by the user.
"""
import datetime
import logging
import os
import time
from typing import Optional
from smks_studio.flow.burrow.sanity_check.Script.mutual_ressources import State
from smks_studio.flow.common.file.versioning import PublishWorkAction
from smks_kabaret.values.choices import SmksChoiceValue
from kabaret import flow
from kabaret.app import resources

try:
    from sqarf import QATest
    from kabaret.sqarf_flow.qagroup import QAGroup
except ImportError:
    QAGroup = flow.Object
    QATest = object
    RunQATestsAction = flow.Action

from smks_kabaret.flow import (
    SmksAction, SmksConnection, indexed_relation, SmksObject, SmksMap
)
from smks_kabaret import flow as smks_flow

from smks_studio.flow.common.file.file import File
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.jobs.local_job import PythonLocalJob, LocalJob, SingleRunningJobs
from smks_studio.flow.common.file.reviewable import ReviewableFolder
from smks_studio.flow.common.file.file import Versionable
from smks_studio.utils.file import file_size
from smks_studio.flow.common.file import versioning


class AvailableWorkType(flow.values.ChoiceValue):
    _task = flow.Parent(3)

    def __init__(self, parent, name):
        super(AvailableWorkType, self).__init__(parent, name)
        self.choices_dict = dict()

    def choices(self):
        from smks_studio.utils.python.string import titlelized
        if not self.choices_dict:
            self.choices_dict = dict(
                (titlelized(type.__name__), type) for type in self._task.available_work_types())
            default = self._task.get_default_work_type()
            if default:
                self.set(titlelized(default.__name__))
            elif not self.get():
                try:
                    self.set(next(iter(self.choices_dict.keys())))
                except StopIteration:
                    pass
        return self.choices_dict.keys()

    def get_type(self):
        return self.choices_dict[self.get()]


class AddWorkAction(SmksAction):
    _files = flow.Parent()
    _task = flow.Parent(2)

    type = flow.Param('', AvailableWorkType)
    filename = flow.Param('')

    DEFAULT_MESSAGE = 'Add new work:'
    OK = 'Add'

    def __init__(self, parent, name):
        super(AddWorkAction, self).__init__(parent, name)

    def allow_context(self, context):
        self.filename.set('')
        default = self._task.get_default_work_name()
        self.filename.set_default_value(default)
        self.filename.set(default)
        return super(AddWorkAction, self).allow_context(context)

    def run(self, button):
        if button == self.CANCEL:
            return
        self._files.add(self.filename.get(), self.type.get_type())
        self._files.touch()
        self._task.touch()


class InputsVersionsChoice(SmksChoiceValue):
    HERO = versioning.HERO
    PROD_READY = versioning.PROD_READY
    FIXED_LAST_VERSION = "Fixed last version"
    DEFAULT = HERO
    CHOICES = [HERO, PROD_READY, FIXED_LAST_VERSION]


class InitializeWorkAction(SmksAction):
    ICON = 'build'

    _work = flow.Parent()  # type: Work
    inputs_version = flow.Param(InputsVersionsChoice.DEFAULT, InputsVersionsChoice).ui(icon="input")
    publish = flow.BoolParam(True).ui(icon="rvs_publish", hidden=True)
    generate_products = flow.BoolParam(False).ui(icon="gears", hidden=True)

    DEFAULT_MESSAGE = 'Initialize:'
    OK, FORCE = 'Initialize', 'Override'
    STOP_N_RERUN = 'Stop & Rerun'

    def __init__(self, parent, name):
        super(InitializeWorkAction, self).__init__(parent, name)
        self._rerun_warn = False

    def allow_context(self, context):
        self._rerun_warn = False
        return super(InitializeWorkAction, self).allow_context(context)

    def get_buttons(self):
        if self._rerun_warn:
            self.set_warning_message("A another job is running !")
            return [
                self.CANCEL, self.make_warning_button(button_text=self.STOP_N_RERUN)
            ]
        path = self._work.file.path()
        filename = os.path.basename(path)
        if os.path.isfile(path):
            self.set_warning_message(
                "The file {} already exists".format(filename), "Override it ?"
            )
            return [self.CANCEL, self.FORCE]
        self.message.set("Initialize %r" % filename)
        return [self.CANCEL, self.OK]

    def _fill_ui(self, ui):
        path = self._work.file.path()
        if os.path.isfile(path):
            ui["label"] = "Re-Initialize..."

    def run(self, button):
        if button is self.CANCEL:
            return
        task = self._work.get_task()
        entity = task.get_entity()
        entity_path = entity.path()
        task_path = task.path().replace("\\", "/")
        works_folder_path = f"{task_path}/WORKS".replace("\\", "/")
        versions_folder_path = f"{works_folder_path}/VERSIONS".replace("\\", "/")
        versa_folder_path = f"{works_folder_path}/.versa".replace("\\", "/")

        if not os.path.exists(entity_path):
            os.mkdir(entity_path)
        if not os.path.exists(task_path):
            os.mkdir(task_path)
        if not os.path.exists(works_folder_path):
            os.mkdir(works_folder_path)
        if not os.path.exists(versions_folder_path):
            os.mkdir(versions_folder_path)
        if not os.path.exists(versa_folder_path):
            os.mkdir(versa_folder_path)

        if button != self.STOP_N_RERUN and self._work.build_is_running():
            self._rerun_warn = True
            return self.get_result(close=False, refresh=True)
        self._work.initialize(
            force=True,
            do_publish=self.publish.get(),
            generate_products=self.generate_products.get(),
            inputs_version=self.inputs_version.get()
        )


class InitWorkJob(PythonLocalJob):
    _work = flow.Parent(2)  # type: BaseWork

    update = flow.Param(False).ui(editable=False)
    do_publish = flow.Param(False).ui(editable=False)
    make_prod_ready = flow.Param(False).ui(editable=False)

    def run_job(self, worker):
        self._work.build(self, worker)


class InitWorkJobs(SingleRunningJobs):
    _product = flow.Parent()

    def mapped_type(cls):
        return LocalJob

    def add(self, name, object_type=None):
        if not object_type:
            try:
                object_type = self._product.get_build_work_job_type()
            except (NotImplementedError, AttributeError):
                object_type = InitWorkJob
        return super(InitWorkJobs, self).add(name, object_type)


class ResetMainSourceAction(SmksAction):
    _work = flow.Parent()

    def allow_context(self, context):
        return bool(self._work.main_source.get())

    def run(self, button):
        self._work.main_source.set(None)
        self._work.touch()


class RemoveWorkAction(SmksAction):
    ICON = 'delete'

    _task = flow.Parent(3)
    _works = flow.Parent(2)
    _work = flow.Parent()

    confirm = flow.SessionParam(False).ui(editor="bool")

    DEFAULT_MESSAGE = "Are you sure to remove this work ?"
    OK = "Remove this Work"

    def run(self, button):
        if button == self.OK and self.confirm.get():
            task = self._task
            self._works.remove(self._work.name())
            return self.get_result(goto=task.oid())


class CopyWritePath(SmksAction):
    _product = flow.Parent()

    def allow_context(self, context):
        try:
            from qtpy import QtWidgets
        except ImportError:
            return False
        if 'details' in context:
            return False
        return True

    def run(self, button):
        try:
            from qtpy import QtWidgets
        except ImportError:
            raise RuntimeError("Copy/Paste is not available without GUI")
        QtWidgets.QApplication.clipboard().setText(self._product.file.working_path())


class UpdateWorkAction(SmksAction):
    ICON = 'update'

    _work = flow.Parent()  # type: BaseWork

    publish = flow.BoolParam(False)
    # validate = flow.BoolParam(False)

    DEFAULT_MESSAGE = 'Update inputs:'
    OK = 'Update'

    def allow_context(self, context):
        if not self._work.update_is_available():
            return False
        if not super(UpdateWorkAction, self).allow_context(context):
            return False
        return self._work.file.is_versioned(ask_versioning=False)

    def get_buttons(self):
        path = self._work.file.path()
        self.message.set("Update inputs in Work file %r" % path)
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return
        self._work.update(do_publish=self.publish.get(), make_prod_ready=False)


class NoQATest(QATest):

    def relevant_for(self, context):
        tested = context.get('TESTED')
        self.log.warning(
            (
                "No Quality Test defined for {}, please ask your beloved pipliners "
                "to create some :)"
            ).format(tested.oid())
        )
        return False, 'No Quality Test defined for "{}"'.format(
            tested.oid()
        )


class ChangeWorkTypeChoices(AvailableWorkType):
    _task = flow.Parent(4)


class ChangeWorkTypeAction(flow.Action):
    ICON = "disguise"
    types = flow.Param("", ChangeWorkTypeChoices)
    _work = flow.Parent()
    _map = flow.Parent(2)

    def get_buttons(self):
        self.message.set("Choose a type to change your work to")
        return ["Change"]

    def run(self, button):
        self._map.change_type(self._work.name(), self.types.get_type())
        self._map.touch()


class GenerateProductsAction(SmksAction):
    _work = flow.Parent()
    ICON = "gears"

    def run(self, button):
        if button == self.CANCEL:
            return
        self._work.file.trigger_on_prod_ready()

        last_version = self._work.file.get_versions()[0]
        self._work.products_generated_from.set(last_version)


class BaseWork(SmksObject, flow.InjectionProvider, FolderMixin):
    """
    Base class for all Work object, it is a wrapper of File object (which is referenced in
    the `file` attribute). It provides a builder to create the file. It should be used
    in `ProductTask`, so it can use inputs to populate the file content.

    To use it, should be overriden and these methods should be (re)implemented
     * :py:meth:`._injection_provider` (to define the file type)
     * :py:meth:`.get_build_work_job_type` (to define the job type to use to build)
     * :py:meth:`.build` (to implement the creation of the file content)
     * :py:meth:`.get_context_node` (to define the kabaret context object)

    You can check the other methods to see what can be interesting to reimplement

    .. seealso:: :py:class:`smks_studio.flow.supa_nexus.dpa.file.work_file.Work`
    """
    INGEST_PRIORITY = 100

    ICON = 'work'

    _works = flow.Parent()
    _task = flow.Parent(2)
    _asset = flow.Parent(4)

    main_source = SmksConnection(flow.Object).ui(editable=False)
    products_generated_from = flow.Param("None").ui(editable=False)
    basename = flow.Param("").ui(hidden=True, editable=False).watched()
    file = indexed_relation(flow.Child(Versionable), 50).injectable(inherit_default=False).ui(
        expanded=True)
    initialize_action = flow.Child(InitializeWorkAction).ui(
        label="Initialize...", hidden=True)  # type: InitializeWorkAction
    edit = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True)

    last_sanity_check_result = flow.Param(None).ui(hidden=True)  # type: flow.values.Value
    """
    Parameter which will store the last sanity check result, should be a dict with
    a timestamp and check results
    """

    publish = flow.Child(PublishWorkAction).ui(hidden=True)
    generate_products = flow.Child(GenerateProductsAction).ui(hidden=True)

    update_action = flow.Child(UpdateWorkAction).ui(label="Update...", hidden=True)

    with flow.group("Versioning"):
        steal_work = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True)
        open_history = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True)
        trash_work = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True)

    with flow.group("File"):
        explore = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True)
        inject_file = smks_flow.SmksRelative(default_type=flow.Action).ui(hidden=True)
        copy_save_path = flow.Child(CopyWritePath).ui(hidden=True)

    with flow.group("More Actions"):
        reset_main_source = flow.Child(ResetMainSourceAction).ui(hidden=True)
        change_work_type = flow.Child(ChangeWorkTypeAction).ui(hidden=True)
        remove = flow.Child(RemoveWorkAction).ui(hidden=True)

    build_work_jobs = flow.Child(InitWorkJobs)  # type: InitWorkJobs

    def __init__(self, parent, name):
        from smks_studio.flow.common.file.file import File, Folder

        super(BaseWork, self).__init__(parent, name)

        self.yolo = None

        # Override the file basename if given by the user
        if isinstance(self.file, (File, Folder)):
            basename_override = self.basename.get()
            if self.file._basename.get() != basename_override:
                self.file._basename.set(basename_override)

    @classmethod
    def type_name(cls):
        """
        nice name which will be displayed in the UI
        """
        from smks_studio.utils.python.string import titlelized
        return titlelized(cls.__name__)

    def get_sanity_checks(self):
        """
        List of all sanity check which should be executed for this work

        .. seealso:: smks_studio.flow.common.action.sanity_check_model.filtered_check_list
        """
        from smks_studio.flow.burrow.sanity_check.sanity_check_model import SanityCheckModel
        sanity_check_datas = resources.get("json", "sanity_check")
        task = self.get_task()
        sanity_check_model = SanityCheckModel(self, task)
        sanity_check_model.load(sanity_check_datas)

        return sanity_check_model.ordered_checks

    def set_sanity_result(self, result):
        """
        store a sanity check result as the current state of this work

        :param dict result: should be a dict with a timestamp and check results grouped
            by logging levels.
        """
        if not result.get("timestamp"):
            result["timestamp"] = time.time()

        self.last_sanity_check_result.set(result)

    def get_sanity_result(self):
        """
        get the last sanity check result
        """
        # Redis store json format and it does not manage int key, so we convert logging levels
        # to make the reading easier
        result = self.last_sanity_check_result.get()
        if not result:
            return dict()
        for key, value in list(result.items()):
            try:
                result[int(key)] = value
            except (ValueError, TypeError):
                pass
        return result

    def mandatory_sets(self):
        return []

    def optional_sets(self):
        return []

    def root_group(self):
        return ""

    def _injection_provider(self, slot_name, default_type):
        """
        this function override the type of some injectable relations
        You can especially override it to change the file type

        :param slot_name: full qualified name of `default_type`
        :param type[flow.Object] default_type: default type define in the relation
        :return: the overriden type
        :rtype: None | type[flow.Object]

        .. seealso:: :py:meth:`kabaret.flow.relations.Child.injectable`
        """
        if default_type == Versionable:
            return None
        return super(BaseWork, self)._injection_provider(slot_name, default_type)

    def get_task(self):
        """
        :return: Gets the parent task
        :rtype: smks_studio.flow.common.task.product_task.ProductTask
        """
        return self._task

    def get_child_relative_oid(self, relation):
        if relation is BaseWork.edit:
            edit_action = self.file.get_edit_action()
            return edit_action.oid() if edit_action else None
        elif relation is BaseWork.publish:
            return self.file.publish.oid()
        elif relation is BaseWork.steal_work:
            return self.file.steal_work.oid()
        elif relation is BaseWork.open_history:
            return self.file.open_history.oid()
        elif relation is BaseWork.trash_work:
            return self.file.trash_work.oid()
        elif relation is BaseWork.explore:
            return self.file.explore.oid()
        elif relation is BaseWork.inject_file:
            return self.file.inject_file.oid()
        elif relation is BaseWork.edit:
            return self.file.get_edit_action().oid()
        return super(BaseWork, self).get_child_relative_oid(relation)

    def get_direct_read_path(self, revision_path=False, in_repo=False, version=""):
        return self.file.get_direct_read_path(revision_path, in_repo, version=version)

    def get_environment_namespace(self):
        return self._task.get_environment_namespace()

    def child_value_changed(self, child_value):
        if child_value is self.basename:
            self.file._basename.set(self.basename.get())

    def get_context_node(self):
        """
        :return: a flow Object which will be used in the DCC to display some flow tools and
            integrate event callbacks

        .. seealso::
            :py:class:`smks_studio.flow.common.action.maya_client_actions.MayaContext`

            :py:func:`smks_studio.flow.common.dcc_scripts.maya.process.startup.install_kabaret_ui_client`
        """
        return self

    def path(self):
        return self._works.path()

    def path_basename(self):
        return self.file.path_basename()

    def get_work_file(self):
        return self.file

    def file_path(self):
        return self.file.path()

    def summary(self):
        return self.file.summary()

    def get_settings(self):
        return self._task.get_settings()

    def on_before_publish(self):
        """
        call the file `on_before_publish`

        .. seealso:: :py:meth:`smks_studio.flow.common.file.versioning.Versionable.on_before_publish`
        """
        return self.file.on_before_publish()

    def do_publish(
            self,
            publish_message,
            make_prod_ready,
            allow_hooks=False,
            trigger_on_prod_ready=True,
            trigger_makes_prod_ready=False):

        if allow_hooks:
            try:
                self._apply_publish_hooks(work=self)
            except Exception as e:
                self.logger.warning("Cannot apply hooks: {}".format(e))
        return self.file.do_publish(
            publish_message=publish_message,
            make_prod_ready=make_prod_ready,
            trigger_on_prod_ready=trigger_on_prod_ready,
            trigger_makes_prod_ready=trigger_makes_prod_ready)

    def get_additional_publish_message(self):
        """
        some info which can add in a publishing message given the state of the work.
        Can especially be used to give the last sanity check result.
        """
        from smks_studio.utils.file import file_modification_date

        if not self.get_sanity_checks():
            return

        sanity_result = self.get_sanity_result()
        message = "⚠️ No Sanity Check result found ⚠️"

        if sanity_result:
            time = sanity_result.get("timestamp", 0)
            date_time = datetime.datetime.fromtimestamp(time)
            if time + 5 < file_modification_date(self.file_path()):
                message = "⚠️ Sanity Check result is obsolete ({}) ⚠️".format(
                    date_time.strftime("%a, %d %b %Y %H:%M:%S")
                )
            elif sanity_result.get(State.BLOCKING.value):
                text = "\n * ".join(
                    title for title, result in sanity_result.get(State.BLOCKING.value)
                )
                message = "❌ Sanity Check result get some errors ❌\n * {}".format(text)
            elif sanity_result.get(State.WARNING.value):
                text = "\n * ".join(
                    title for title, result in sanity_result.get(State.WARNING.value)
                )
                message = "⚠️ Sanity Check result get some warnings ⚠️\n * {}".format(text)
            elif sanity_result.get(State.VALID.value):
                message = "✔️ {} sanity checks has been passed ! ✔️".format(
                    len(sanity_result.get(State.VALID.value, []))
                )
        return "\n**Pipe Comment**\n\n{}".format(message)

    def can_validate_and_why(self):
        """
        :return: a tuple (bool, str) which tell if we can validate the work. First value
        is True if it is possible otherwise False. The second one tell why.
        For example if a sanity check returns some errors, it can return (False, "The sanity check
        failed !")
        """
        from smks_studio.utils.file import file_modification_date

        if not self.get_sanity_checks():
            return True, ""

        sanity_result = self.get_sanity_result()

        if not sanity_result:
            return False, "No Checks have been executed"

        time = sanity_result.get("timestamp", 0)
        if time + 5 < file_modification_date(self.file_path()):
            return False, "Sanity Checks are obsolete, please re-execute them"
        elif sanity_result.get(State.BLOCKING.value):
            return False, "Sanity Checks Failed"
        return True, ""

    def pull_valid(self, pull_dependencies=False, progress_visitor=None, force_local=False):
        return self.file.pull_valid(pull_dependencies, progress_visitor, force_local)

    def pull_to_local(self, pull_dependencies=False, progress_visitor=None):
        return self.file.pull_valid(pull_dependencies, progress_visitor)

    def configure_work_job(self, job, **kwargs):
        for key, value in kwargs.items():
            try:
                getattr(job, key).set(value)
            except AttributeError:
                pass

    def get_build_work_job_type(self):
        """
        Implement this by returning the BuildJob type which builds the work
        The job type should have the same parameters defined by the init action
        By default it takes "do_publish" and "make_prod_ready" parameters
        """
        raise NotImplementedError()

    def build(self, job, worker):
        """
        this method is called in the building process (normally in the DCC),
        it should generate the base content of the work based on the inputs.
        At the end of the method you have to save the file using self.file_path()
        and you can publish with self.do_publish().
        This method can also be called for updating the work without overriden all the content,
        if the job has an "update" attribute set to True, try to update the inputs.

        :param LocalJob job:
        :param smks_studio.flow.common.jobs.worker.worker.WorkerSession worker:
        """
        try:
            is_update = job.update.get()
        except AttributeError:
            is_update = False

        if not is_update:
            self.file.add_to_versioning()
            with open(self.file.path(), 'w'):
                pass

    def run_build_work_job(self, force=False, **kwargs):
        """
        Run a building job

        :param kwargs: values which configure the job flow.Parameters. The job type should have "do_publish" and
        "make_prod_ready" parameters
        :return: the creating job, you can use job.wait() to wait for the job process ending
        """
        job = self.build_work_jobs.create_job(force=force)
        self.configure_work_job(job, **kwargs)
        job.submit()
        self.build_work_jobs.touch()
        self.touch()
        return job

    def pre_build_work(self):
        """
        Called before running building job (subprocess)
        :return:
        """
        pass

    def initialize(self, force=False, **kwargs):
        """
        Init function called by InitializeAction

        :param force:
        :param kwargs: values which configure the job flow.Parameters. For instance,
        we can call it like work.initiliaze(do_publish=True, make_prod_ready=True) and it
        will set these two values into the corresponding parameters of the job because it is good,
        and i put more words for Anys because he like it
        :return: The creating job
        """
        from smks_studio.flow.burrow.project.casting.asset_actor_input import AssetActorInput
        from smks_studio.flow.supa_nexus.dpa.file.input import ProductRefInput

        if self.should_clear_inputs():
            self.get_task().inputs.clear()
        self.pre_build_work()
        # Set versions of inputs
        inputs_version = kwargs.get("inputs_version")
        if inputs_version:
            for ipt in self.get_task().inputs.mapped_items():
                version = inputs_version
                if inputs_version == InputsVersionsChoice.FIXED_LAST_VERSION:
                    product = None
                    if isinstance(ipt, AssetActorInput):
                        product = ipt.actor.get_actor()
                    elif isinstance(ipt, ProductRefInput):
                        product = ipt.product.get()
                    if product:
                        versions = product.file.get_versions()
                        if versions:
                            version = versions[0]

                ipt.version.set(version)
        return self.run_build_work_job(force=force, **kwargs)

    def build_is_running(self):
        return self.build_work_jobs.locked()

    @staticmethod
    def should_clear_inputs():
        """
        If True is returned, will clear all inputs from task before building
        :return: True or False
        :rtype: bool
        """
        return True

    def update_is_available(self):
        """
        :return: True if update() function can be called
        """
        return False

    def update(self, **kwargs):
        """
        Override this function to update inputs without removing current works
        By default, this function call the build job (run_build_work_job) with the "update" parameter to True
        """
        return self.run_build_work_job(update=True, **kwargs)

    def get_version_entry(self, version):
        """
        return revision info
        :return: tuple (id: variant, timestamp: str, author: str, message: str, versions: list, path: str)
        """
        return self.file.get_version_entry(version)

    def update_from_source(self, source, wait_timeout=0):
        if not os.path.exists(self.file.path()):
            job = self.initialize(do_publish=True)
            if wait_timeout:
                job.wait(wait_timeout)

    def _update_refs(self, file):

        try:
            self._mng.cleanup_refs()
        except AttributeError:  # retro compatibility
            print("WORK: CANNOT CLEANUP REF")
        else:
            file._mng.cleanup_refs()

        refs = file._mng.refs()
        refs += self._mng.refs()
        session = self.root().session()
        to_remove = []
        for oid in refs:

            try:
                parent_oid = session.cmds.Flow.get_parent_oid(oid)
            except:
                to_remove.append(oid)
            else:
                # TODO: check a way to wait a certain time for a job but not too long according to the
                # complexity of the product generation (use -2 to use Product default wait time ?)
                try:
                    session.cmds.Flow.call(parent_oid, "update_from_source", [self],
                                           dict(wait_timeout=20))
                except Exception as e:
                    import traceback
                    logging.getLogger("kabaret.smks_studio.burrow").debug(traceback.format_exc())
                    print("Cannot update ", parent_oid, e)

    def on_prod_ready(self, file, *args, **kwargs):
        import threading
        import time
        threading.Thread(target=self._update_refs, args=[file]).start()
        time.sleep(0.5)
        try:
            self._task.on_prod_ready(self)
        except AttributeError as e:
            import traceback
            logging.getLogger("kabaret.smks_studio.burrow").debug(traceback.format_exc())
            print("Cannot update ", self._task.name(), e)

    def set_thumbnail(self, thumbnail_file):
        self.file.set_thumbnail(thumbnail_file)

    def get_scarf_test_types(self):
        return [NoQATest]

    def get_entity(self):
        return self.get_task().get_entity()

    def _apply_hooks(self, when=None, **kwargs):
        """
        Apply custom hooks from common resources

        :param kwargs: additional arguments to pass to the hook
        :param str when: the step when the hook should be executed, see WhenToExecuteChoice
        """
        from smks_studio.flow.burrow.project.hook import WhenToExecuteChoice

        if not when:
            when = WhenToExecuteChoice.INIT

        hooks = self.root().project().common_resources.hook_scripts.get_hooks(self, when)
        for hook in hooks:  # type: smks_studio.flow.burrow.project.hook.HookScript
            print("Applying Hook {}".format(hook.path()))
            try:
                hook.apply(
                    self, task=self.get_task(), asset=self.get_entity(), entity=self.get_entity(),
                    **kwargs
                )
            except Exception:
                import traceback
                self.logger.warning("Execution of Hook {} failed !".format(hook.name()))
                print(traceback.format_exc())

    def _apply_init_hooks(self, **kwargs):
        from smks_studio.flow.burrow.project.hook import WhenToExecuteChoice
        self._apply_hooks(WhenToExecuteChoice.INIT, **kwargs)

    def _apply_open_hooks(self, **kwargs):
        from smks_studio.flow.burrow.project.hook import WhenToExecuteChoice
        self._apply_hooks(WhenToExecuteChoice.OPEN, **kwargs)

    def _apply_save_hooks(self, **kwargs):
        from smks_studio.flow.burrow.project.hook import WhenToExecuteChoice
        self._apply_hooks(WhenToExecuteChoice.SAVE, **kwargs)

    def _apply_publish_hooks(self, **kwargs):
        from smks_studio.flow.burrow.project.hook import WhenToExecuteChoice
        self._apply_hooks(WhenToExecuteChoice.PUBLISH, **kwargs)

    def unit_test(self):
        local_job = self.initialize(do_publish=True, make_prod_ready=True)
        local_job.wait()
        if file_size(self.file_path()) == 0:
            raise RuntimeError("Work initialize goes wrong.")


class Work(BaseWork):
    TYPENAME = "Work"
    """
    Base Work class for File wrapping

    .. seealso:: :py:class:`FolderWork`
    """

    def _injection_provider(self, slot_name, default_type):
        if default_type == Versionable:
            return File
        return super(Work, self)._injection_provider(slot_name, default_type)


class CopyInputsIntoWorks(SmksAction):
    _works = flow.Parent()
    _task = flow.Parent(2)

    replace_existing = flow.BoolParam(False)
    use_original_name = flow.BoolParam(True)

    DEFAULT_MESSAGE = 'Copy inputs to work on it'
    OK = "Do it bro !"

    def run(self, button):
        import shutil
        if button is self.CANCEL:
            return
        for i, input in enumerate(self._works.get_inputs()):
            filepath = input.path()
            basename = os.path.basename(filepath)
            work_type = self._task.get_default_work_type(for_basename=basename)

            if self.use_original_name.get():
                basename = basename.split('.', 1)[0]
            else:
                basename = "%s_%s" % (self._task.get_default_work_name(), i)

            if work_type:
                if self._works.has_mapped_name(basename):
                    if not self.replace_existing.get():
                        continue
                    else:
                        work = self._works.get_mapped(basename)
                else:
                    work = self._works.add(basename, work_type)
                if not work.file.is_versioned():
                    work.file.add_to_versioning()
                shutil.copyfile(filepath, work.file.path())
                work.file.do_publish("Copy from input %s" % basename, False)
        self._works.touch()


class Works(SmksMap, FolderMixin):
    ICON = 'work'

    _task = flow.Parent()

    copy_inputs_into_works = flow.Child(CopyInputsIntoWorks)
    add_work_file = flow.Child(AddWorkAction)  # type: AddWorkAction

    @classmethod
    def mapped_type(cls):
        return Work

    def path_basename(self):
        return super(Works, self).path_basename().upper()

    def columns(self):
        return ["Name", "Type", "Summary", "Last saved", "Last version", "Products"]

    def format_date(self, date):
        if date:
            return datetime.datetime.fromtimestamp(date).strftime('%Y/%m/%d %Hh%M')
        else:
            return "?"

    def _fill_row_cells(self, row, item):
        try:
            row['Name'] = os.path.relpath(item.file.path(), self.path())
        except:
            row['Name'] = os.path.relpath(item.path(), self.path())
        row['Type'] = item.type_name()
        row['Summary'] = item.summary()

        row["Last saved"] = self.format_date(item.file.last_modification.get())
        row["Last version"] = item.file.last_version.get()
        row["Products"] = f"Generated from {item.products_generated_from.get()}"

    def _fill_row_style(self, style, item, row):
        item.file._fill_ui(style)

    def new_entry_name(self):
        id = len(self)
        while self.has_mapped_name('W%04i' % id):
            id = id + 1
        return 'W%04i' % id

    def get_inputs(self):
        return self._task.inputs.mapped_items()

    def add_work_from(self, source, object_type=None):
        work = self.add('', object_type)
        work.main_source.set(source)
        return work

    def add(self, basename, object_type=None):
        if not basename:
            basename = self._task.get_default_work_name()

        current_works = self.mapped_items()

        if not object_type:
            object_type = self._task.get_default_work_type(for_basename=basename)

        # Getting the latest version
        version_id = 1
        for work in current_works:
            if work.basename.get() == basename:
                version_id += 1

        mapped_name = basename.replace(' ', '').replace('.', '_').replace('-',
                                                                          '_') + '%02d' % version_id
        try:
            new_entry = super(Works, self).add(mapped_name, object_type)
        except (ValueError, TypeError):
            new_entry = super(Works, self).add(self.new_entry_name(), object_type)

        root, ext = os.path.splitext(basename)
        new_entry.basename.set('%s%02d%s' % (root, version_id, ext) if version_id > 1 else basename)
        new_entry.file._basename.set(new_entry.basename.get())
        return new_entry

    def mapped_names(self, page_num=0, page_size=None):
        names = super(Works, self).mapped_names(page_num, page_size)
        filtered = list()
        for name in names:
            object_type = self._get_mapped_item_type(name)
            if object_type in self._task.available_work_types():
                filtered.append(name)

        return filtered

    def get_task(self):
        return self._task


class FolderWork(Work):
    """
    Base Work class for Folder wrapping

    .. seealso:: :py:class:`Work`
    """

    ICON = 'folder'

    def __init__(self, parent, name):
        super(FolderWork, self).__init__(parent, name)
        self.folder = self.file

    def _injection_provider(self, slot_name, default_type):
        if issubclass(File, default_type):
            return ReviewableFolder
        return super(FolderWork, self)._injection_provider(slot_name, default_type)
