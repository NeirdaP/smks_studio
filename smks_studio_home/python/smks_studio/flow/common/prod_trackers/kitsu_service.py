"""
Module to launch a kitsu service that will update smks studio infos
"""
import sys
import logging

import gazu

from kabaret.app.session import KabaretSession
from kabaret.flow.exceptions import MappedNameError, MissingRelationError

from smks_kabaret.flow.actors import SmksFlow


class KitsuService(KabaretSession):

    """
    Kabaret session which runs a Kitsu service
    """
    
    def __init__(self, name=None, debug=False):
        super(KitsuService, self).__init__(name, debug)
        # Connect to Kitsu
        self.cmds.Cluster.connect("192.168.1.215", "6379", "SMKS", "0", "")

        kitsu_url = "https://supamonks.cg-wire.com"
        gazu.set_host("{}/api".format(kitsu_url))
        gazu.set_event_host(kitsu_url)
        gazu.log_in("steeve@supamonks.com", "supamonk09,")

        # Get some Kitsu infos
        self.asset_type_names = self.get_all_asset_type_names()

    def event(function):
        def handled_function(self, *args, **kwargs):
            logger = logging.getLogger("kitsu_service")
            logger.debug("Triggering event '{}'".format(function.__name__))
            data = args[-1]
            project_id = data["project_id"]
            project = gazu.project.get_project(project_id)
            if not self.check_if_burrow_project(project):
                raise ProjectTypeError("Project '{}' is not supported by Kitsu Service as it is not a "
                                       "BurrowProject type".format(project["name"]))
            else:
                function(self, *args, **kwargs)

        return handled_function

    def _create_actors(self):
        SmksFlow(self)

    def log_user_from_event(self, event):
        logger = logging.getLogger("kitsu_service")
        person_id = event["person_id"]
        person = gazu.person.get_person(person_id)
        person_name = person["full_name"]
        logger.debug("Receiving kitsu event from user {}".format(person_name))

    @event
    def on_status_changed(self, data):
        """
        Function called when any task status changes on Kitsu
        :param dict data: Gazu event's data
        """
        logger = logging.getLogger("kitsu_service")
        self.log_user_from_event(data)

        task_id = data["task_id"]
        task = gazu.task.get_task(task_id)

        try:
            smks_task_status = self.get_smks_task_status_from_kitsu_task(task)
        except TaskNotFoundError as e:
            logger.debug(e)
            return
        new_task_status_id = data["new_task_status_id"]
        new_task_status_name = gazu.task.get_task_status(new_task_status_id)["short_name"]

        task_status = new_task_status_name.upper()

        try:
            smks_task_status.set(task_status)
        except ValueError as e:
            logger.debug("Failed to update '{}' to status '{}'\nError : {}".format(smks_task_status.oid(),
                                                                                   task_status, e))

        else:
            logger.debug("Successfully updated '{}' to status '{}'".format(smks_task_status.oid(),
                                                                           task_status))

    @event
    def on_new_task(self, data):
        logger = logging.getLogger("kitsu_service")

        task_id = data["task_id"]
        task = gazu.task.get_task(task_id)
        asset_name = task["entity"]["name"]
        task_name = task["task_type"]["name"]
        try:
            smks_task_status = self.get_smks_task_status_from_kitsu_task(task)
            smks_task_status.set_prod_tracker_id(task_id)
        except TaskNotFoundError as e:
            logger.debug("Failed to update prod tracker id of task '{}' from asset '{}': {}".format(task_name, asset_name, e))
        else:
            logger.debug("Successfully updated prod tracker id of task '{}'".format(task_name))

    @event
    def on_new_asset(self, data):
        logger = logging.getLogger("kitsu_service")

        asset_id = data["asset_id"]
        asset = gazu.asset.get_asset(asset_id)
        asset_name = asset["name"]
        try:
            kabaret_asset = self.get_kabaret_asset_from_kitsu_asset(asset)
            kabaret_asset.set_prod_tracker_id(asset_id)
        except Exception as e:
            logger.debug("Failed to update prod tracker id of asset '{}': {}".format(asset_name, e))
        else:
            kabaret_asset.connected.set(True)
            logger.debug("Successfully updated prod tracker id of asset '{}'".format(asset_name))

    def get_kabaret_asset_from_kitsu_asset(self, asset):
        project_id = asset["project_id"]
        kitsu_project = gazu.project.get_project(project_id)
        kitsu_project_name = kitsu_project["name"]
        kabaret_project_name = self.get_kabaret_project_name_from_kitsu_project_name(kitsu_project_name)
        asset_name = asset["name"]
        kabaret_asset = self.get_kabaret_asset(kabaret_project_name, asset_name)
        return kabaret_asset

    def get_kabaret_project_from_kitsu_project(self, project):
        kitsu_project_name = project["name"]
        kabaret_project_name = self.get_kabaret_project_name_from_kitsu_project_name(kitsu_project_name)
        kabaret_project = self.get_kabaret_project_from_name(kabaret_project_name)
        return kabaret_project

    def get_kabaret_project_from_name(self, project_name):
        return self.get_actor("Flow").get_project_root(project_name).project()

    def get_kabaret_asset(self, project_name, asset_name):
        oid = "/{}/assets/{}".format(project_name, asset_name)
        try:
            return self.get_actor("Flow").get_object(oid)
        except MappedNameError:
            raise AssetNotFoundError("Could not find asset '{}' under project {}".format(asset_name, project_name))

    def get_asset_task_status_object(self, project_name, asset_name, task_name):
        """
        Gets the smks asset task object from project name, asset_name and task name
        :param str project_name: name of the project
        :param asset_name: name of the asset
        :param task_name: name of the task
        :return: None or Task
        :rtype: NoneType or Task
        """

        oid = "/{}/assets/{}/tasks/{}/status".format(project_name,
                                                     asset_name,
                                                     task_name)

        return self.get_actor("Flow").get_object(oid)

    def get_shot_task_status_object(self, project_name, film_name, sequence_name, shot_name, task_name):
        """
        Gets the smks shot task tracker object
        Returns None if nothing is found
        :param str, project_name: name of the project
        :param str, film_name: name of the film
        :param str, sequence_name: name of the sequence
        :param str, shot_name: name of the shot
        :param str, task_name: name of the task
        :return: Task object or None
        :rtype: NoneType or SmksObject
        """
        try:
            smks_project = self.get_kabaret_project_from_name(project_name)
        except KeyError as e:
            logger = logging.getLogger("kistu_service")
            logger.debug(e)
            return
        oid = "/{}/films/{}/sequences/{}/shots/{}/tasks/{}/status".format(project_name,
                                                                          film_name,
                                                                          sequence_name,
                                                                          shot_name,
                                                                          task_name)
        # Check if its a sequence
        if smks_project.admin.production_tracker.sequence_name.get() == shot_name:
            oid = "/{}/films/{}/sequences/{}/tasks/{}/status".format(project_name,
                                                                     film_name,
                                                                     sequence_name,
                                                                     task_name)

        # Handle exceptions for anim statuses and render statuses
        smks_task_names = smks_project.admin.production_tracker

        blocking = smks_task_names.anim_blocking_task_name.get()
        spline = smks_task_names.anim_spline_task_name.get()
        polish = smks_task_names.anim_polish_task_name.get()
        clean = smks_task_names.anim_clean_task_name.get()

        lighting_render = smks_task_names.lighting_render_task_name.get()
        compo_render = smks_task_names.compositing_render_task_name.get()

        if task_name in (lighting_render,
                         compo_render):

            oid = oid.replace("status", "render_status")
            if task_name == lighting_render:
                lighting_task_name = smks_task_names.lighting_task_name.get()
                oid = oid.replace(task_name, lighting_task_name)

            elif task_name == compo_render:
                oid = oid.replace(task_name, smks_task_names.compositing_task_name.get())

        elif task_name in (blocking,
                           spline,
                           polish,
                           clean):
            oid = oid.replace(task_name, smks_task_names.anim_task_name.get())

            if task_name == blocking:
                oid = oid.replace("status", "blocking")

            elif task_name == spline:
                oid = oid.replace("status", "spline")

            elif task_name == polish:
                oid = oid.replace("status", "polish")

            elif task_name == clean:
                oid = oid.replace("status", "clean")

        try:
            return self.get_actor("Flow").get_object(oid)
        except (MappedNameError, ValueError) as e:
            logger = logging.getLogger("kitsu_service")
            logger.debug(e)
            return

    def get_all_kitsu_burrow_projects(self):
        """
        Functions to get all kitsu projects that are made with BurrowProject
        :return: Kitsu Projects
        :rtype: list(KitsuProject)
        """
        projects = gazu.project.all_projects()
        kitsu_burrow_projects = []
        for project in projects:
            if self.check_if_burrow_project(project):
                kitsu_burrow_projects.append(project)

        return kitsu_burrow_projects

    def check_if_burrow_project(self, project):
        """
        Check if given kitsu project dict is a burrow project
        :param project: Kitsu project dict
        :return: True or False, returns False if no project corresponds in kabaret
        :rtype: bool
        """
        from smks_studio.flow.burrow.project import BurrowProject
        kabaret_project_name = self.get_kabaret_project_name_from_kitsu_project_name(project["name"])
        if not kabaret_project_name:
            return False
        kabaret_project = self.get_kabaret_project_from_name(kabaret_project_name)
        return isinstance(kabaret_project, BurrowProject)

    def update_smks_from_kitsu(self):
        """
        Updates all smks prod tracker related content with infos coming from Kitsu
        Used first when launching the kitsu service to ensure everything is synchronised
        """

        logger = logging.getLogger("kitsu_service")
        logger.debug("Updating all Kabaret prod tracker related content from Kitsu")
        burrow_projects = self.get_all_kitsu_burrow_projects()
        # Here we want to get all the tasks from all possible entities
        # We don't use the simpler gazu.task.all_tasks_for_project(project) as the returned infos are not sufficient

        for project in burrow_projects:

            for task in gazu.task.all_tasks_for_project(project):
                task = gazu.task.get_task(task["id"])
                # Set status
                self.set_task_status_from_kitsu_task(task)

                # Set task id
                self.set_task_id_from_kitsu_task(task)

            for asset in gazu.asset.all_assets_for_project(project):
                kabaret_project = self.get_kabaret_project_from_kitsu_project(project)
                try:
                    kabaret_asset = kabaret_project.assets.get_mapped(asset["name"])
                except MappedNameError:
                    logger.debug("Could not find asset '{}' in '{}' project".format(asset["name"],
                                                                                    kabaret_project.name()))
                    continue

                kabaret_asset.set_prod_tracker_id(asset["id"])
                kabaret_asset.connected.set(True)
                logger.debug("Successfully connected asset '{}' from '{}' project".format(kabaret_asset.name(),
                                                                                          kabaret_project.name()))

    def set_task_id_from_kitsu_task(self, task):
        logger = logging.getLogger("kitsu_service")
        try:
            smks_task_status = self.get_smks_task_status_from_kitsu_task(task)
        except TaskNotFoundError:
            pass
        else:
            smks_task_status.set_prod_tracker_id(task["id"])
            logger.debug("Successfully updated prod tracker id of task '{}'".format(
                smks_task_status.oid()))

    def set_task_status_from_kitsu_task(self, task):
        logger = logging.getLogger("kitsu_service")
        try:
            smks_task_status = self.get_smks_task_status_from_kitsu_task(task)
        except TaskNotFoundError as e:
            pass
        else:
            task_status_id = task["task_status_id"]
            task_status = gazu.task.get_task_status(task_status_id)
            task_status_name = task_status["short_name"].upper()

            try:
                smks_task_status.set(task_status_name)
            except ValueError as e:
                logger.debug("Failed to update '{}' to status '{}'".format(smks_task_status.oid(),
                                                                           task_status))
                logger.debug("Error : {}".format(e))
            else:
                logger.debug("Successfully updated '{}' to status '{}'".format(smks_task_status.oid(),
                                                                               task_status_name))

    def get_smks_task_status_from_kitsu_task(self, task_dict):
        """
        Gets the smks task status object related to the given kitsu task dict
        If nothing is found, returns None
        :param dict, task_dict: kitsu's task infos from gazu.task.get_task(task_id)
        """
        from smks_studio.flow.common.task.status import SmksTaskStatusChoice
        project_id = task_dict["project_id"]
        project = gazu.project.get_project(project_id)
        kabaret_project_name = self.get_kabaret_project_name_from_kitsu_project_name(project["name"])
        entity_type_id = task_dict["entity_id"]
        task_type = task_dict["task_type"]
        task_type_name = task_type["name"]
        entity = gazu.entity.get_entity(entity_type_id)
        if entity["type"] == "Shot":
            shot = entity
            shot_name = shot["name"]
            sequence = gazu.shot.get_sequence_from_shot(shot)
            if not sequence["parent_id"]:
                raise TaskNotFoundError("Sequence '{}' has no parent, can't find smks task status".format(
                    sequence["name"]))
            sequence_name = sequence["name"]
            film = gazu.shot.get_episode_from_sequence(sequence)
            film_name = film["name"]

            smks_task_status = self.get_shot_task_status_object(kabaret_project_name, film_name, sequence_name, shot_name,
                                                                 task_type_name)

            if not smks_task_status or not isinstance(smks_task_status, SmksTaskStatusChoice):

                raise TaskNotFoundError("Could not find task '{}' from shot '{}' from sequence '{}' "
                                        "from film '{}' in '{}' project".format(task_type_name,
                                                                                shot_name,
                                                                                sequence_name,
                                                                                film_name,
                                                                                kabaret_project_name))

            else:
                return smks_task_status

        elif entity["type"] == "Asset":
            asset_name = task_dict["entity"]["name"]

            try:
                smks_task_status = self.get_asset_task_status_object(kabaret_project_name, asset_name, task_type_name)

            except (MappedNameError, MissingRelationError) as e:
                raise TaskNotFoundError("Could not find task '{}' from asset '{}' in '{}' project".format(
                    task_type_name,
                    asset_name,
                    kabaret_project_name))

            else:
                return smks_task_status

        else:
            raise TaskNotFoundError("Entity Type '{}' is not supported".format(task_type["for_entity"]))

    def get_kabaret_project_name_from_kitsu_project_name(self, name):
        """
        Gets the kabaret project name from kitsu project name
        :param str name: name of the kitsu project
        :return: name of the corresponding kabaret project, or None if nothing is found
        :rtype: str or NoneType
        """
        flow_actor = self.get_actor('Flow')
        kabaret_project_names = [name for name, info in flow_actor.get_projects_info()]
        project_names = dict()
        for kabaret_project_name in kabaret_project_names:
            try:
                kabaret_project = flow_actor.get_project_root(kabaret_project_name).project()
            except Exception as e:
                if "Could not create project" in str(e):
                    continue
                else:
                    raise Exception(e)
            try:
                kitsu_project_name = kabaret_project.admin.production_tracker.kitsu.project_name.get()
            except AttributeError:
                continue

            project_names[kitsu_project_name] = kabaret_project_name

        return project_names.get(name)

    def get_all_asset_type_names(self):
        return [asset_type["name"] for asset_type in gazu.asset.all_asset_types()]

    def start(self):

        # Create logger
        kitsu_service_logger = logging.getLogger('kitsu_service')
        kitsu_service_logger.setLevel(logging.DEBUG)

        default_log_handler = logging.StreamHandler(sys.stdout)
        log_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s: %(message)s')
        default_log_handler.setFormatter(log_formatter)
        kitsu_service_logger.addHandler(default_log_handler)

        # Disable kabaret logger so it does not flood the logs with internal errors and tracebacks
        kabaret_logger = logging.getLogger("kabaret")
        kabaret_logger.handlers = []
        kabaret_logger.addHandler(logging.NullHandler())

        # Update Kabaret from Kitsu
        self.update_smks_from_kitsu()
        event_client = gazu.events.init()

        # Connect events
        gazu.events.add_listener(event_client, "task:status-changed", self.on_status_changed)
        gazu.events.add_listener(event_client, "task:new", self.on_new_task)
        gazu.events.add_listener(event_client, "asset:new", self.on_new_asset)

        gazu.events.run_client(event_client)


class TaskNotFoundError(Exception):
    """
    Error occurring when the service did not find a corresponding task in Kabaret
    """
    __module__ = Exception.__module__


class ProjectTypeError(Exception):
    """
    Error occurring when the project type is not supported by Kitsu Service
    """
    __module__ = Exception.__module__


class ProjectNotFoundError(Exception):
    """
    Error occurring when the project is not found in Kabaret
    """
    __module__ = Exception.__module__


class AssetNotFoundError(Exception):
    """
    Error occurring when an asset is not found in Kabaret
    """
    __module__ = Exception.__module__


if __name__ == "__main__":

    KitsuService().start()
