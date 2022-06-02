import logging

from kabaret import flow as flow
from smks_kabaret.flow import SmksObject
from smks_kabaret.values.choices import SmksChoiceValue
from smks_studio.flow.common.prod_trackers import InvalidIDError
from smks_studio.flow.common.user import UserType


class SmksTaskStatusChoice(SmksChoiceValue):
    """
    Smks Task status choices
    Choices are filled with self.root().project().admin.task_statuses

    If the task is found on prod tracker (via _get_prod_tracker_task method), kabaret's task status will be connected to
    prod_tracker

    If a prod tracker is connected, additional statuses coming from prod tracker are added to the choices,
    (this is done when connecting to the prod tracker) but will not trigger any pipeline features

    Be sure the get_task method returns the task object you want to track. It is needed to synchronise data between
    SmksStudio and the prod tracker.

    If statuses coming from self.root().project().admin.task_statuses are missing from the prod tracker, they are
    added automatically (also when connecting to the prod tracker).

    The prod tracker task dict is taken from task.get_prod_tracker_task() method
    If you want to get another prod tracker task than the one given by the task.get_prod_tracker_task(),
    you can override the self.get_prod_tracker_task_dict() by returning the prod tracker task dict you want

    WARNING: When sending infos to prod tracker we use the get_status() method instead of the basic get(),
    as get() is used for display and does not respect upper or lower case.

    e.g. : "WIP" is the displayed text (returned by get())
            but "wip" is the real name in prod tracker (returned by get_status())
    """
    DEFAULT = ""
    _parent = flow.Parent()

    def __init__(self, parent, name):

        super(SmksTaskStatusChoice, self).__init__(parent, name)
        self.choices_dict = dict()
        self.colors_dict = dict()
        self._task_status_connected = False

        # Add kabaret task statuses
        statuses_group = self.root().project().admin.task_statuses
        relations = statuses_group._mng.relations()
        statuses_values = [getattr(statuses_group, relation.name) for relation in relations if isinstance(relation, flow.Param)]
        statuses = [status_value.get() for status_value in statuses_values]
        # Filter statuses
        statuses = self.filter_statuses(statuses)

        for status in statuses:
            self.choices_dict[status.upper()] = status

        # If prod tracker is connected and a corresponding task exists,
        # add remaining prod tracker status to choices
        logger = logging.getLogger("kabaret.smks_studio")
        project = self.root().project()
        if not project.admin.production_tracker.is_enabled():
            return

        prod_tracker = project.production_tracker_client()
        if not prod_tracker.is_connected() \
                or not self._get_prod_tracker_task():
            logger.debug("{} not connected to prod tracker".format(self.get_task().oid()))
            self._task_status_connected = False
            return

        prod_tracker_statuses = prod_tracker.get_statuses_by_short_name()
        statuses = [status_short_name for status_short_name, status in prod_tracker_statuses.items()]
        # Filter statuses
        statuses = self.filter_statuses(statuses)

        for status in statuses:
            status_color = prod_tracker_statuses[status]["color"]

            self.choices_dict[status.upper()] = status
            self.colors_dict[status.upper()] = status_color

        self._task_status_connected = True

    def colors(self):

        return self.colors_dict

    def _fill_ui(self, ui):
        super(SmksTaskStatusChoice, self)._fill_ui(ui)
        from smks_studio.utils.color import VALID_COLOR, SECONDARY_COLOR
        # Display a tooltip whether a prod tracker is connected or not
        if self.is_task_connected():
            prod_tracker = self.root().project().production_tracker_client()
            ui["icon"] = prod_tracker.ICON
            ui["tooltip"] = "Task status<br> <font style='color:{}'> " \
                            "Connected to <b >{}</b></font>".format(VALID_COLOR, prod_tracker.prod_tracker_name())
        else:
            ui["icon"] = "clipboard"
            ui["tooltip"] = "Task status<br> <font style='color:{}'> " \
                            "Not connected to prod tracker".format(SECONDARY_COLOR)

        ui["editable"] = self.is_editable()

    def is_editable(self):
        """
        You can overwrite this method to make the Combo Box editable by the user, by returning True or False
        Returning True makes it editable, False makes it not editable.
        :return: True or False
        :rtype: bool
        """
        return False

    def is_task_connected(self):
        return self._task_status_connected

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
        To send infos to prod tracker, use the get_status method instead
        :return: status name in upper case
        """
        value = super(SmksTaskStatusChoice, self).get()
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

    def send_task_status_to_prod_tracker(self, comment=""):
        """
        Sends task status to prod tracker with the given status and comment
        If task does not exist, does nothing
        """
        prod_tracker = self.root().project().production_tracker_client()
        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        task_dict = self.prod_tracker_task_dict()
        if not task_dict:
            # Take the task id stored in kabaret's task, or update it if does not exist
            task = self.get_task()
            task_id = task.get_prod_tracker_id()
            task_dict = self._get_prod_tracker_task()
            if not task_dict:
                logger.debug("Can't find task {} from prod tracker, skipping status send".format(
                    self.get_task().name()))
                return
            else:
                task_id = task_dict["id"]
                task.set_prod_tracker_id(task_id)
        else:
            task_id = task_dict["id"]

        try:
            # TODO : Commented until we have connection with kitsu
            # prod_tracker_current_status = prod_tracker.get_task_status(task_dict)
            # if self.get() != prod_tracker_current_status:
            prod_tracker.set_task_status(task_id, self.get_status(), comment)
        except InvalidIDError:
            # Here we double check if the task exists in prod tracker,
            # as the stored id in the task.get_prod_tracker_id may be outdated
            logger.debug("Can't find task from stored task id, trying to update it")
            task_dict = self._get_prod_tracker_task()

            if not task_dict:
                logger.debug(
                    "Can't find task {} from prod tracker, skipping status send".format(self.get_task().name()))
                return
            else:
                logger.debug("Successfully updated task id")
                task_id = task_dict["id"]
                self.get_task().set_prod_tracker_id(task_id)
                # TODO : Commented until we have connection with kitsu
                # prod_tracker_current_status = prod_tracker.get_task_status(task_dict)
                # if self.get() != prod_tracker_current_status:
                prod_tracker.set_task_status(task_id, self.get_status(), comment)

    def get_task(self):
        return self._parent

    def prod_tracker_task_dict(self):
        """
        You can override this method by returning a prod tracker task dict.
        Useful for kabaret tasks containing multiple prod tracker tasks like Animation (Blocking, Spline, Anim Polish)
        or for prod tracker tasks not matching the name of the kabaret task.
        If this returns an empty dict, prod tracker task is taken from task.get_prod_tracker_task()
        method in self._get_prod_tracker_task().
        :return: task dict
        :rtype: dict()
        """
        return dict()

    def get_prod_tracker_task_from_name(self, name):
        """
        Gets the prod tracker task from given name, returns None if it did not find it on prod tracker
        :return: task dict or None
        :rtype: dict or None
        """
        prod_tracker = self.root().project().production_tracker_client()
        logger = logging.getLogger("kabaret.smks_studio.prod_tracker")
        task = self.get_task()
        shot = task.get_shot()
        if shot.is_sequence():
            sequence = shot
            episode = sequence.get_film()
            shot_name = self.root().project().admin.production_tracker.sequence_name.get()
            try:
                task = prod_tracker.get_task_by_episode_sequence_shot_name(name,
                                                                           episode.name(),
                                                                           sequence.name(),
                                                                           shot_name,
                                                                           True)
            except InvalidIDError as e:
                logger.debug(e)
                return

        else:
            sequence = shot.get_sequence()

            episode = sequence.get_film()
            try:
                task = prod_tracker.get_task_by_episode_sequence_shot_name(name,
                                                                           episode.name(),
                                                                           sequence.name(),
                                                                           shot.name(),
                                                                           True)
            except InvalidIDError as e:
                logger.debug(e)
                return

        return task

    def _get_prod_tracker_task(self):
        """
        Gets the task infos from prod tracker, if it can't find anything, returns None
        :return: Task infos of dictionary, if nothing was found in prod tracker, returns None
        :rtype: dict or None
        """
        prod_tracker_task = self.prod_tracker_task_dict()
        if not prod_tracker_task:
            task = self.get_task()
            prod_tracker_task = task.get_prod_tracker_task()

        return prod_tracker_task

    def set_task_status_from_prod_tracker(self):
        """
        Sets the task status with the status found from prod tracker
        """
        prod_tracker = self.root().project().production_tracker_client()
        task_dict = self._get_prod_tracker_task()

        # Set the kabaret task status from kitsu, if task exists on kitsu

        task_status = prod_tracker.get_task_status(task_dict)

        if task_status != self.get():
            self.set(task_status)

    def filter_statuses(self, statuses):
        """
        Override this function if you want to filter shown statuses
        :return: Statuses list to filter
        :rtype: list(str)
        """
        return statuses

    def publish_status(self, status, comment=""):
        """
        Set the smks status with given status
        If a prod tracker is connected, sends the status with the given comment
        :param status: str
        :param comment: str
        """
        self.set(status)
        self.send_task_status_to_prod_tracker(comment)


class PublishTaskStatusChoice(SmksTaskStatusChoice):
    _parent = flow.Parent()

    def filter_statuses(self, statuses):
        smks_statuses = self.root().project().admin.task_statuses
        current_user = self.root().session().cmds.Flow.current_user()
        status_filter = [smks_statuses.work_in_progress.get(),
                  smks_statuses.on_hold.get(),
                  smks_statuses.supervisor_review.get()]

        if current_user["type"] >= UserType.PROD:

            status_filter = [smks_statuses.work_in_progress.get(),
                      smks_statuses.on_hold.get(),
                      smks_statuses.supervisor_review.get(),
                      smks_statuses.director_review.get(),
                      smks_statuses.retake.get(),
                      smks_statuses.approved.get()
                      ]
        return [status for status in statuses if status in status_filter]

    def get_task(self):
        return self._parent.get_task()

    def default(self):
        statuses = self.root().project().admin.task_statuses
        return statuses.work_in_progress.get().upper()

    def _fill_ui(self, ui):
        super(PublishTaskStatusChoice, self)._fill_ui(ui)
        ui["editable"] = True


class SmksTaskStatuses(SmksObject):
    """
    Section that determines task statuses names
    These statuses are not be dependant of prod tracker statuses, as they will be part of the pipeline.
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