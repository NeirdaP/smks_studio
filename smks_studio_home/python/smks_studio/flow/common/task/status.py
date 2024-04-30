import logging

from kabaret import flow as flow

from smks_kabaret.flow import SmksObject
from smks_kabaret.flow.user import UserType
from smks_kabaret.values.choices import SmksChoiceValue
from smks_studio.flow.common.prod_trackers import InvalidIDError
from smks_studio.flow.common.prod_trackers.exceptions import TaskNotFoundError


class TrackedTask(SmksChoiceValue):
    """
    This represents a prod tracker task

    TrackedTask are meant to be listed in a TaskTracker

    When a task is created in Kabaret, if its parent (asset or shot) is connected,
    it will try to connect all TrackedTask contained in its TaskTracker,
    and set their id with the corresponding ones from prod tracker if it succeeded

    A task id that is not 0 (get via get_prod_tracker_id method), will mean
    that the TrackedTask is connected to prod tracker

    Choices are filled with self.root().project().admin.task_statuses

    If the TrackedTask is connected, additional statuses coming from prod tracker are added to the choices,
    but will not trigger any pipeline features (for now status changes that triggers pipeline features
    are not implemented, but could be in the future)

    If statuses coming from self.root().project().admin.task_statuses are missing from the prod tracker, they are
    added automatically (when connecting to the prod tracker).

    WARNING: When sending info to prod tracker we use the get_status() method instead of the basic get(),
    as get() is used for display and does not respect upper or lower case.

    e.g. : "WIP" is the displayed text (returned by get())
            but "wip" is the real name in prod tracker (returned by get_status())
    """
    DEFAULT = ""
    _parent = flow.Parent()
    _entity = flow.Parent(4)
    _prod_tracker_id = flow.Param(0)

    def __init__(self, parent, name):

        super(TrackedTask, self).__init__(parent, name)
        self.choices_dict = dict()
        self.colors_dict = dict()
        prod_tracker = self.root().project().admin.production_tracker

        # Add kabaret task statuses
        statuses_group = self.root().project().admin.task_statuses
        relations = statuses_group._mng.relations()
        statuses_values = [getattr(statuses_group, relation.name) for relation in relations if
                           isinstance(relation, flow.Param)]
        statuses = set([status_value.get() for status_value in statuses_values])
        # Filter statuses
        statuses = self.filter_statuses(statuses)

        for status in statuses:
            self.choices_dict[status.upper()] = status

        logger = logging.getLogger("kabaret.smks_studio")

        # If prod tracker is connected and a corresponding task exists,
        # add remaining prod tracker status to choices ans colors

        project = self.root().project()

        if not self.is_connected() or not project.admin.production_tracker.is_enabled():
            return
        else:
            self.fill_choices_and_colors_from_prod_tracker()

    def colors(self):

        return self.colors_dict

    def fill_choices_and_colors_from_prod_tracker(self):
        project = self.root().project()
        prod_tracker_statuses = set([status for status in project.admin.production_tracker.statuses.keys()])
        statuses = set(self.choices_dict.values())
        statuses.update(prod_tracker_statuses)
        statuses = self.filter_statuses(statuses)
        for status in statuses:
            self.choices_dict[status.upper()] = status
            self.colors_dict[status.upper()] = project.admin.production_tracker.statuses[status]

    def _fill_ui(self, ui):
        super(TrackedTask, self)._fill_ui(ui)
        from smks_studio.utils.color import VALID_COLOR, SECONDARY_COLOR
        # Display a tooltip whether a prod tracker is connected or not
        if self.is_connected():
            prod_tracker = self.root().project().production_tracker_client()
            ui["icon"] = prod_tracker.ICON
            ui["tooltip"] = "Task status<br> <font style='color:{}'> " \
                            "Connected to <b >{}</b></font>".format(VALID_COLOR, prod_tracker.prod_tracker_name())
        else:
            ui["icon"] = "clipboard"
            ui["tooltip"] = "Task status<br> <font style='color:{}'> " \
                            "Not connected to prod tracker".format(SECONDARY_COLOR)

        ui["editable"] = self.is_editable()
        ui["display_overwrite"] = False

    def is_editable(self):
        """
        You can overwrite this method to make the Combo Box editable by the user, by returning True or False
        Returning True makes it editable, False makes it not editable.
        :return: True or False
        :rtype: bool
        """
        return False

    def is_connected(self):
        return self.get_prod_tracker_id() != 0

    def choices(self):
        return self.choices_dict.keys()

    def default(self):
        statuses = self.root().project().admin.task_statuses
        default = statuses.todo.get().upper()
        if default not in self.choices_dict.keys():
            default = next(iter(self.choices_dict.keys()))

        return default

    def get(self):
        """
        Only used for display as this value does not respect upper and lower case.
        To send info to prod tracker, use the get_status method instead
        :return: status name in upper case
        """
        value = super(TrackedTask, self).get()
        if not value:
            return self.default()
        return value

    def get_status(self):
        """
        Used to get the true name from prod tracker
        :return: true status name
        :rtype: str
        """

        return self.choices_dict.get(self.get())

    def send_task_status_to_prod_tracker(self, comment="", attachments=None):
        """
        Sends task status to prod tracker with the given status and comment
        If task does not exist, does nothing
        """
        prod_tracker = self.root().project().production_tracker_client()
        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        task_id = self.get_prod_tracker_id()

        if not task_id:
            logger.debug("Prod tracker id of {} is not set, sending to prod tracker was skipped"
                         "Consider reconnecting the task to prod tracker to fix this".format(
                self.oid()))
            return

        try:
            prod_tracker.set_task_status(task_id, self.get_status(), comment, attachments)

        except InvalidIDError:
            logger.debug("Can't find task id {} for status {} in prod tracker, "
                         "sending to prod tracker was skipped. "
                         "Consider reconnecting the task to prod tracker to fix this".format(
                self.get_prod_tracker_id(), self.oid())
            )

    def filter_statuses(self, statuses):
        """
        Override this function if you want to filter shown statuses
        :return: Statuses set to filter
        :rtype: set(str)
        """
        return statuses

    def publish_status(self, status, comment="", attachments=None):
        """
        Set the smks status with given status
        If a prod tracker is connected, sends the status with the given comment
        :param status: str
        :param comment: str
        :param attachments: list(str)
        """
        self.set(status)
        self.send_task_status_to_prod_tracker(comment, attachments)

    def set_prod_tracker_id(self, id):
        self._prod_tracker_id.set(id)
        if self.is_connected():
            self.fill_choices_and_colors_from_prod_tracker()
        self.touch()

    def get_prod_tracker_id(self):
        return self._prod_tracker_id.get()

    def connect_to_prod_tracker(self):
        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        entity_id = self._entity.get_prod_tracker_id()
        prod_tracker = self.root().project().production_tracker_client()

        task_name = self._parent.get_task_name(self.name())
        if not entity_id:
            logger.warning(
                "Skipping connection of task '{}', parent entity '{}' is not connected"
                .format(task_name, self._entity.name())
            )
            return

        try:
            task = prod_tracker.ensure_task_exists(task_name, entity_id)
        except TypeError as e:
            logger.warning("Skipping connection of task '{}': {}".format(task_name, e))
        else:
            self.set_prod_tracker_id(task["id"])
            logger.debug("Successfully connected task '{}' to prod tracker".format(task_name))


class PublishTrackedTask(TrackedTask):
    """
    This is the main status combo box displayed when publishing something
    It filters statuses depending on your role, to avoid homeless people touching things they are not supposed to
    """
    _parent = flow.Parent()

    def is_connected(self):
        if not hasattr(self._parent.get_task(), "task_tracker"):
            return False

        return self._parent.get_task().task_tracker.is_connected()

    def filter_statuses(self, statuses):
        supa_statuses = self.root().project().admin.task_statuses
        current_user = self.root().session().cmds.Flow.current_user()

        if not current_user:
            return statuses

        status_filter = [supa_statuses.work_in_progress.get(),
                         supa_statuses.on_hold.get(),
                         supa_statuses.supervisor_review.get()]

        if current_user["type"] >= UserType.PROD:
            status_filter = [supa_statuses.work_in_progress.get(),
                             supa_statuses.on_hold.get(),
                             supa_statuses.supervisor_review.get(),
                             supa_statuses.director_review.get(),
                             supa_statuses.retake.get(),
                             supa_statuses.approved.get()
                             ]
        return set([status for status in statuses if status in status_filter])

    def default(self):
        statuses = self.root().project().admin.task_statuses
        return statuses.work_in_progress.get().upper()

    def is_editable(self):
        return True


class TaskTracker(SmksObject):
    """
    This contains all the TrackedTask of a ProductTask
    By default, just one TrackedTask is contained with the name of the TaskTracker's parent task
    You can override this class and override the tracked_task_names method
    with a list of names of the tracked tasks you want.
    It will create TrackedTask attributes dynamically from the tracked_task_names list
    You can retrieve the TrackedTask object you want with the get_tracked_task(name) method
    """
    _task = flow.Parent()

    def __init__(self, parent, name):
        super(TaskTracker, self).__init__(parent, name)
        self.task_names = dict()
        self.attribute_names = dict()

        for name in self.tracked_task_names():
            attribute_name = self._conform_name_for_attribute(name)
            self.task_names[attribute_name] = name
            self.attribute_names[name] = attribute_name
            self.add_relation(attribute_name, flow.Param("", TrackedTask))

    def get_task_name(self, name):
        return self.task_names[name]

    def get_attribute_name(self, name):
        return self.attribute_names[name]

    @staticmethod
    def _conform_name_for_attribute(name):
        return name.replace(" ", "_").lower()

    def tracked_task_names(self):
        return [self._task.name()]

    def get_tracked_tasks(self):
        tasks = []
        for name in self.tracked_task_names():
            tasks.append(self.get_tracked_task(name))

        return tasks

    def get_tracked_task(self, name):
        try:
            attribute_name = self.get_attribute_name(name)
        except KeyError:
            raise TaskNotFoundError(self.oid(), name)
        else:
            return getattr(self, attribute_name)

    def connect_to_prod_tracker(self):
        for rel in self._mng.relations():
            attribute = getattr(self, rel.name)
            if isinstance(attribute, TrackedTask):
                attribute.connect_to_prod_tracker()

    def is_connected(self):
        return self.get_tracked_task(self.tracked_task_names()[0]).is_connected()


class SupaTaskStatuses(SmksObject):
    """
    Section that determines task statuses names
    These statuses are not dependant of prod tracker statuses, as they will be part of the pipeline.
    In case a prod tracker is connected to the project, we ensure this statuses are added to the prod tracker
    if they don't exist.
    """
    approved = flow.Param("app")
    director_review = flow.Param("dir rev")
    error = flow.Param("error")
    on_hold = flow.Param("hld")
    rendering = flow.Param("rnd")
    retake = flow.Param("rtk")
    supervisor_review = flow.Param("sup rev")
    todo = flow.Param("todo")
    to_check = flow.Param("to check")
    to_render = flow.Param("to rnd")
    work_in_progress = flow.Param("wip")
    waiting_to_start = flow.Param("wts")
