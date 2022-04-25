"""
Module to launch a kitsu service that will update smks studio infos
"""
import logging
import threading
import time

import gazu

from kabaret.app.session import KabaretSession
from kabaret.flow.exceptions import MappedNameError
from smks_kabaret.flow.actors import SmksFlow

import sys
from smks_studio.flow.common.prod_trackers.kitsu import KitsuClient


def log_user(function):
    def handled_function(*args, **kwargs):
        logger = logging.getLogger("kitsu_service")
        logger.debug(*args)
        function(*args, **kwargs)

    return handled_function


class KitsuService(KabaretSession):

    """
    Kabaret session which runs a Kitsu service
    """

    def _create_actors(self):
        SmksFlow(self)

    def log_user_from_event(self, event):
        logger = logging.getLogger("kitsu_service")
        person_id = event["person_id"]
        person = gazu.person.get_person(person_id)
        person_name = person["full_name"]
        logger.debug("Receiving kitsu event from user {}".format(person_name))

    def on_status_changed(self, data):
        """
        Function called when any task status changes on Kitsu
        :param dict data: Gazu event's data
        """
        logger = logging.getLogger("kitsu_service")
        self.log_user_from_event(data)

        project_id = data["project_id"]
        project = gazu.project.get_project(project_id)
        project_name = project["name"]

        task_id = data["task_id"]
        task = gazu.task.get_task(task_id)

        smks_task_status = self.get_smks_task_status_from_task_dict(task)

        new_task_status_id = data["new_task_status_id"]
        new_task_status_name = gazu.task.get_task_status(new_task_status_id)["short_name"]

        task_status = new_task_status_name.upper()

        if not task_status:
            return

        try:
            smks_task_status.set(task_status)
        except ValueError as e:
            logger.debug("Failed to update '{}' to status '{}'".format(smks_task_status.oid(),
                                                                       task_status))
            logger.debug("Error : {}".format(e))

        else:
            logger.debug("Successfully updated '{}' to status '{}'".format(smks_task_status.oid(),
                                                                           task_status))

    def get_smks_asset_task_object(self, project_name, asset_name, task_name):
        """
        Gets the smks asset task object from project name, asset_name and task name
        :param str project_name: name of the project
        :param asset_name: name of the asset
        :param task_name: name of the task
        :return: None or Task
        :rtype: NoneType or Task
        """

        oid = "/{}/assets/{}/tasks/{}".format(project_name,
                                              asset_name,
                                              task_name)

        try:
            return self.get_actor("Flow").get_object(oid)
        except MappedNameError:
            return

    def get_smks_shot_task_status_object(self, project_name, film_name, sequence_name, shot_name, task_name):
        """
        Gets the smks shot task status object
        Returns None if nothing is found
        :param str, project_name: name of the project
        :param str, film_name: name of the film
        :param str, sequence_name: name of the sequence
        :param str, shot_name: name of the shot
        :param str, task_name: name of the task
        :return: Task object or None
        :rtype: NoneType or SmksObject

        """
        smks_project = self.get_actor("Flow").get_object("/{}".format(project_name))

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
        except MappedNameError as e:
            logger = logging.getLogger("kitsu_service")
            logger.debug(e)
            return

    def update_all_smks_statuses_from_kitsu(self):
        """
        Updates all smks task statuses from kitsu
        Used first when launching the kitsu service to ensure all statuses are synchronised
        """
        logger = logging.getLogger("kitsu_service")
        logger.debug("Updating all Smks statuses from Kitsu")
        projects = gazu.project.all_projects()

        for project in projects:
            episodes = gazu.shot.all_episodes_for_project(project)
            for episode in episodes:
                sequences = gazu.shot.all_sequences_for_episode(episode)
                for sequence in sequences:
                    shots = gazu.shot.all_shots_for_sequence(sequence)
                    for shot in shots:
                        tasks = gazu.task.all_tasks_for_shot(shot)
                        for task in tasks:
                            logger.debug(task)
                            smks_task_status = self.get_smks_task_status_from_task_dict(task)
                            if not smks_task_status:
                                continue
                            task_status_id = task["task_status_id"]
                            task_status = gazu.task.get_task_status(task_status_id)
                            task_status_name = task_status["short_name"].upper()
                            try:
                                smks_task_status.set(task_status_name)
                            except ValueError as e:
                                logger.debug("Failed to update '{}' to status '{}'".format(smks_task_status.oid(),
                                                                                           task_status))
                                logger.debug("Error : {}".format(e))

                            logger.debug("Successfully updated '{}' to status '{}'".format(smks_task_status.oid(),
                                                                                           task_status_name))

    def get_smks_task_status_from_task_dict(self, task_dict):
        """
        Gets the smks task status object related to the given kitsu task dict
        If nothing is found, returns None
        :param dict, task_dict: kitsu's task infos
        :return:
        """
        logger = logging.getLogger("kitsu_service")
        project_id = task_dict["project_id"]
        project = gazu.project.get_project(project_id)
        project_name = project["name"]

        entity_type_id = task_dict["entity_id"]
        entity_type_name = task_dict["entity_type_name"]

        if entity_type_name == "Shot":
            shot = gazu.shot.get_shot(entity_type_id)
            shot_name = shot["name"]
            sequence = gazu.shot.get_sequence_from_shot(shot)
            sequence_name = sequence["name"]
            film = gazu.shot.get_episode_from_sequence(sequence)
            film_name = film["name"]
            task_name = task_dict["task_type_name"]
            smks_task_status = self.get_smks_shot_task_status_object(project_name, film_name, sequence_name, shot_name,
                                                                     task_name)

            if not smks_task_status:
                logger.debug("Did not find task '{}' from shot '{}' from sequence '{}' "
                             "from film '{}' in '{}' project".format(task_name,
                                                                     shot_name,
                                                                     sequence_name,
                                                                     film_name,
                                                                     project_name))

                return
            else:
                return smks_task_status

        elif entity_type_name == "Asset":
            asset_name = task_dict["entity_name"]
            task_name = task_dict["task_type_name"]
            smks_task_status = self.get_smks_asset_task_object(project_name, asset_name, task_name)

            if not smks_task_status:
                logger.debug("Did not find task '{}' from asset '{}' in '{}' project".format(task_name,
                                                                                             asset_name,
                                                                                             project_name))
                return

            else:
                return smks_task_status

    def start(self):

        # create logger
        smks_logger = logging.getLogger('kitsu_service')
        smks_logger.setLevel(logging.DEBUG)
        default_log_handler = logging.StreamHandler(sys.stdout)
        log_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s: %(message)s')
        default_log_handler.setFormatter(log_formatter)
        smks_logger.addHandler(default_log_handler)

        self.cmds.Cluster.connect("192.168.1.215", "6379", "SMKS", "0", "")

        kitsu_url = "https://supamonks.cg-wire.com"
        gazu.set_host("{}/api".format(kitsu_url))
        gazu.set_event_host(kitsu_url)
        gazu.log_in("steeve@supamonks.com", "supamonk09,")

        self.update_all_smks_statuses_from_kitsu()
        event_client = gazu.events.init()

        gazu.events.add_listener(event_client, "task:status-changed", self.on_status_changed)

        threading.Thread(target=gazu.events.run_client, args=[event_client]).start()


if __name__ == "__main__":

    KitsuService().start()
