# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import getpass
import logging
import tempfile

from six import string_types as basestring

from kabaret import flow

import gazu

from smks_kabaret.flow import SmksAction
from . import ProdTrackerClient, InvalidIDError, ProdTrackerError


def handle_route_error(function):
    def handled_function(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except gazu.exception.RouteNotFoundException as e:
            raise InvalidIDError("%s (args: %r, kwargs: %r)" % (str(e), args, kwargs))
    return handled_function


class ProjectKitsuTypeChoices(flow.values.ChoiceValue):

    CHOICES = {
        # 'Short': 'short',
        # 'Feature Film': 'featurefilm',
        'TV Show': 'tvshow'
    }
    DEFAULT = 'TV Show'

    def choices(self):
        return self.CHOICES.keys()

    def get_type(self):
        return self.CHOICES[self.get()]


class CreateKitsuProject(SmksAction):
    """
    Action button that create Kitsu project with a choice value
    """
    DEFAULT_MESSAGE = "Create the Kitsu Project"
    CANCEL, OK = 'Cancel', 'Create'

    _kitsu = flow.Parent()  # type: KitsuClient
    project_name = flow.StringParam("")
    project_type = flow.Param(ProjectKitsuTypeChoices.DEFAULT, ProjectKitsuTypeChoices)
    info = flow.Label("<i style='font-size: 10px; color=#F05656 '> Short Film and Feature film has been disable because"
                         " Kabaret function has been made around TV Show </i>")

    def allow_context(self, context):
        production_tracker = self.root().project().admin.production_tracker.system
        return production_tracker.get() == production_tracker.KITSU

    def get_buttons(self):
        self.project_name.set(self.root().project().name())
        self.message.set("<div style='text-align: center'>"
                         "You are about to initialize a Kitsu project.<br> Are you sure to do that ? "
                         "</div>")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        self._kitsu.create_default_project(self.project_name.get(), self.project_type.get_type())


class KitsuClient(ProdTrackerClient):
    """
    Main Kitsu class that regroup all function using the gazu module
    """
    import tempfile

    TEMPLATE_PROJECT = "Template3D"
    PREVIEWS_FOLDER = 'KITSU_PREVIEWS'
    ATTACHMENT_FOLDER = 'KITSU_ATTACHMENT'

    _default_preview_folder = os.path.join(tempfile.gettempdir(), PREVIEWS_FOLDER)
    _default_attachment_folder = os.path.join(tempfile.gettempdir(), ATTACHMENT_FOLDER)

    ICON = 'kitsu'

    kitsu_url = flow.Param("https://supamonks.cg-wire.com")
    login = flow.Param("supaservice@supamonks.com")
    _password = flow.Param("8dGYZqby!$JqWy").ui(editor="password")

    # will be useful when we'll ask user to enter kitsu credentials
    _token = flow.Param()

    project_name = flow.Param("")  # type: flow.values.Value
    project_type = flow.Param("").ui(editable=False)  # type: flow.values.Value

    create_kitsu_project = flow.Child(CreateKitsuProject).ui(hidden=True)

    def __init__(self, parent, name):
        super(KitsuClient, self).__init__(parent, name)
        if not self.project_name.get():
            self.project_name.set(self.root().project().name())
        self.project = dict()
        self._task_types = dict()
        self._status = dict()
        self._status_by_name = dict()
        self._status_by_short_name = dict()
        self._asset_type = dict()
        self._persons = dict()
        self._current_user = None
        self.logger = logging.getLogger("kabaret.smks_studio.kitsu")

    def _authenticate(self):
        gazu.client.set_host("%s/api" % self.kitsu_url.get())

        if not gazu.client.host_is_up():
            raise ConnectionError("Cannot access to Kitsu. Restart Kabaret if you want to retry the connection")

        gazu.log_in(self.login.get(), self._password.get())

    def connect(self):
        self._authenticate()
        self.project = gazu.project.get_project_by_name(self.project_name.get())

        if not self.project:
            raise ConnectionError("Cannot find project %s in Kitsu" % self.project_name.get())
        else:
            self.project = gazu.project.get_project(self.project["id"])
            self._update_status()
        # self.clean_assets_task()

        gazu.cache.enable()

        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        else:
            self._current_user = self.find_user(email=current_user['email'], full_name=current_user['full_name'])

    def is_connected(self):
        return bool(self.project)

    def copy_shot_task_to_another(self, project_name, task_source, task_destination):
        project = gazu.project.get_project_by_name(project_name)
        shots = gazu.shot.all_shots_for_project(project)
        if not isinstance(task_source, dict):
            task_source = gazu.task.get_task_type_by_name(task_source)
        if not isinstance(task_destination, dict):
            task_destination = gazu.task.get_task_type_by_name(task_destination)
        for shot in shots:
            source_task = gazu.task.all_tasks_for_entity_and_task_type(shot, task_source)
            dst_task = gazu.task.all_tasks_for_entity_and_task_type(shot, task_destination)

            if not source_task:
                continue
            source_task = gazu.task.get_task(source_task[0])

            if not dst_task:
                dst_task = gazu.task.new_task(shot, task_destination)
            else:
                dst_task = gazu.task.get_task(dst_task[0])

            for assigned in source_task["assignees"]:
                gazu.task.assign_task(dst_task, assigned)

            if len(gazu.task.all_comments_for_task(dst_task)):
                continue

            for comment in gazu.task.all_comments_for_task(source_task):
                new_comment = gazu.task.add_comment(
                    dst_task, comment["task_status"], comment["text"], person=comment["person"],
                )
                if comment["preview_file_id"]:
                    preview = gazu.files.get_preview_file(comment["preview_file_id"])
                    comment["previews"].append(preview)

                for preview in comment["previews"]:
                    preview_path = "%s/%s.%s" % (tempfile.gettempdir(), preview['id'], preview['extension'])
                    if not os.path.isfile(preview_path):
                        gazu.files.download_preview_file(preview, preview_path)
                    try:
                        gazu.task.add_preview(dst_task, new_comment, preview_file_path=preview_path)
                    except Exception as e:
                        print(e)

    def find_task_type(self, task_name, department_name):
        department = None
        department_name = department_name.lower()
        for d in gazu.person.all_departments():
            if d["name"].lower() == department_name:
                department = d
                break
        if not department:
            return

        task_name = task_name.replace(' ', '').replace('-', '').lower()
        for t in gazu.task.all_task_types():
            if t["department_id"] == department["id"] \
                and t["name"].replace(' ', '').replace('-', '').lower() == task_name:
                return t
        return None

    def change_pack(self, asset_name, pack_name):
        """
        Changes the pack of the given asset to the given pack/episode
        :param str asset_name: name of the asset
        :param str pack_name: name of the pack/episode
        """
        gazu.asset.get_asset_by_name.clear_cache()
        asset = gazu.asset.get_asset_by_name(self.project, asset_name)
        if pack_name:
            episode = self.ensure_episode_exists(pack_name)
            source_id = episode["id"]
        else:
            source_id = None
        asset["source_id"] = source_id
        gazu.asset.update_asset(asset)

    def clean_assets_task(self):
        for asset in gazu.asset.all_assets_for_project(self.project):
            for task in gazu.task.all_tasks_for_asset(asset):
                t = gazu.task.get_task_type(task["task_type_id"])
                if t["for_entity"].lower() != "asset":
                    gazu.task.remove_task(task)
                    print("Removing", task)

    def find_user(self, email='', full_name=''):
        """ Get kitsu user info from email of full_name
        :param (str) email: Email of the user. Like "mail@something.com"
        :param full_name: Full name of the user. Like "Steeve Vincent"
        :return: Dict of the user's info
        """
        person = None
        if email:
            try:
                person = gazu.person.get_person_by_email(email)
            except:
                pass
            else:
                if person:
                    return person
        if full_name:
            try:
                person = gazu.person.get_person_by_full_name(full_name)
            except:
                pass
        return person

    def find_asset_id(self, name):
        return gazu.asset.get_asset_by_name(self.project, name)["id"]

    def find_shot_id(self, sequence_name, shot_name, episode_name=None):
        """
        Find the shot id from shot name, sequence name and optionally episode name. Return None if it's not found
        :param (str) sequence_name: sequence name
        :param (str) shot_name: shot name
        :param (str) episode_name: episode name
        :return: Id of the shot
        :rtype: (str) or None
        """
        if not self.is_connected():
            return None

        if episode_name:
            episode = gazu.shot.get_episode_by_name(self.project, episode_name=episode_name)
            sequence = gazu.shot.get_sequence_by_name(self.project, sequence_name, episode=episode)
        else:
            sequence = gazu.shot.get_sequence_by_name(self.project, sequence_name)
        if not sequence:
            logging.getLogger("kabaret.smks_studio.kitsu").warning(
                "Cannot find sequence {} in kitsu".format(sequence_name)
            )
            return None
        shot = gazu.shot.get_shot_by_name(sequence, shot_name)
        if not shot:
            logging.getLogger("kabaret.smks_studio.kitsu").warning(
                "Cannot find shot {} in {}".format(shot_name, sequence_name))
            return None
        return shot["id"]

    def find_shot_keyshot(self, shot_id):
        """
        Find the first keyshot of the given shot sequence or the override keyshot
        :param shot_id: Id of the shot
        :return: Keyshot name
        :rtype: str or None
        """
        try:
            shot = self.get_shot(shot_id)
        except (AttributeError, KeyError):
            raise InvalidIDError("Cannot find shot id {} in Kitsu".format(shot_id))

        is_keyshot = False
        keyshot_override_param = ""
        try:
            is_keyshot = shot["data"].get("keyshot")
            keyshot_override_param = shot["data"].get("keyshot_override")
        except KeyError:
            logging.getLogger("kabaret.smks_studio.kitsu").warning("They are no meta data for Keyshot in Kitsu")

        # Search for keyshot in the sequence, it will take the first one
        if not is_keyshot == "Yes" and not keyshot_override_param:
            keyshot_id = self.find_sequence_keyshot(
                sequence_name=shot['sequence_name'],
                episode_name=shot['episode_name']
            )
            if not keyshot_id:
                return None
            keyshot_name = self.get_shot(keyshot_id)['name']
            return keyshot_name
        elif keyshot_override_param:
            return keyshot_override_param
        else:
            return None

    def find_sequence_keyshot(self, sequence_name, episode_name=None):
        """
        Find the first keyshot of the given sequence.
        This  method isn't the most optimized but it's easier for users. 
        :param (str) sequence_name: Sequence name
        :param (str) episode_name: Optional episode name
        :return: Keyshot id or None
        :rtype: (str) or None
        """
        if episode_name:
            episode = gazu.shot.get_episode_by_name(self.project, episode_name=episode_name)
            sequence = gazu.shot.get_sequence_by_name(self.project, sequence_name, episode=episode)
        else:
            sequence = gazu.shot.get_sequence_by_name(self.project, sequence_name)

        shots = gazu.shot.all_shots_for_sequence(sequence)
        for shot in shots:
            try:
                meta_data = shot['data']
            except KeyError:
                logging.getLogger("kabaret.smks_studio.kitsu").warning("Cannot find meta data for keyshot")
            else:
                if not meta_data:
                    continue
                if meta_data.get("keyshot") == "Yes":
                    return shot['id']
        return None

    def get_assets(self):
        assets = []
        for asset in gazu.asset.all_assets_for_project(self.project):
            type = asset["entity_type_id"]
            if type not in self._asset_type:
                self._asset_type[type] = gazu.asset.get_asset_type(type)["name"]
            asset["type"] = self._asset_type[type]
            assets.append(asset)
        return assets

    def get_sets(self):
        sets = []
        for asset in gazu.asset.all_assets_for_project(self.project):
            type_ = asset["entity_type_id"]
            if gazu.asset.get_asset_type(type_)["name"] == "Set":
                sets.append(asset)
        return sets

    def get_sequences(self):
        return gazu.shot.all_sequences_for_project(self.project)

    def get_shots(self):
        shots = []
        sequences = dict()
        for shot in gazu.shot.all_shots_for_project(self.project):
            sequence = shot['parent_id']
            if sequence not in sequences:
                sequences[sequence] = gazu.shot.get_sequence_from_shot(shot)
            shot["sequence"] = sequences[sequence]
            shots.append(shot)
        return shots

    def get_shot(self, shot_id):
        """ Get the shot info in kitsu
        :param (str) shot_id: Production tracker id of the shot
        :return: Dict of the shot's info
            {
            'parent_id':
            'entity_type_id:
            'id':
            'frame_in':
            'source_id':
            'canceled':
            'nb_frames':
            'preview_file_id':
            'sequence_id':
            'frame_out':
            'data':
            'fps':
            'type':
            'episode_id':
            'tasks':
                list({
                        'start_date':
                        'assignees':
                        'retake_count':
                        'real_start_date':
                        'due_date':
                        'entity_id':
                        'last_comment_date':
                        'task_status_id':
                        'estimation':
                        'id':
                        'task_type_id':
                        'end_date':
                        'duration':
                        'priority':
                    },
            'project_name':
            'sequence_name':
            'episode_name':
            'project_id':
            'description':
            'name':
        """
        try:
            shot_dict = gazu.shot.get_shot(shot_id)
        except ValueError:
            raise InvalidIDError("Shot not found in Kitsu with the id {}".format(shot_id))
        return shot_dict

    @handle_route_error
    def get_asset_tasks(self, asset):
        tasks = []
        try:
            prod_tracker_tasks = gazu.task.all_tasks_for_asset(asset)
        except ValueError:
            raise InvalidIDError(asset)
        for task in prod_tracker_tasks:
            type = task["task_type_name"]
            if type not in self._task_types:
                self._task_types[type] = gazu.task.get_task_type_by_name(type)
            task["type"] = self._task_types[type]
            tasks.append(task)
        return sorted(tasks, key=lambda x: int(x['type']['priority']))

    @handle_route_error
    def get_shot_tasks(self, shot):
        tasks = []
        for task in gazu.task.all_tasks_for_shot(shot):
            type = task["task_type_name"]
            if type not in self._task_types:
                self._task_types[type] = gazu.task.get_task_type_by_name(type)
            task["type"] = self._task_types[type]
            tasks.append(task)
        return sorted(tasks, key=lambda x: int(x['type']['priority']))

    @handle_route_error
    def clear_previews(self, task):
        try:
            comments = gazu.task.all_comments_for_task(task)
        except gazu.exception.RouteNotFoundException:
            return []
        for comment in comments:
            gazu.task.remove_comment(comment)

    @handle_route_error
    def get_previews(self, task, max_comments=3):
        try:
            comments = gazu.task.all_comments_for_task(task)
        except gazu.exception.RouteNotFoundException:
            return []

        all_previews = dict()
        i = 0
        for comment in comments:
            previews = comment['previews']
            if previews:
                i += 1
                attachments = comment["attachment_files"]
                if attachments and len(attachments) == len(previews):
                    for preview, attachment in zip(previews, attachments):
                        preview['file'] = attachment
                        all_previews[attachment['name']] = preview
                else:
                    for preview in previews:
                        all_previews[preview['original_name']] = preview
                if i >= max_comments > -1:
                    break
        return all_previews.values()

    def get_previews_and_attachments(self, task):
        '''
        Return a tuple of list that contains:
            1: All the previews in a list of dict
            2: All the attachments in a list of dict
        Arg:
            task (str) : Kitsu task ID
        '''
        try:
            comments = gazu.task.all_comments_for_task(task)
        except gazu.exception.RouteNotFoundException:
            return []

        all_previews = []
        all_attachments = []

        for comment in comments:
            previews = comment['previews']
            attachments = comment['attachment_files']

            if previews:
                for preview in previews:
                    all_previews.append(preview)
            if attachments:
                for attachment in attachments:
                    all_attachments.append(attachment)
        return all_previews, all_attachments

    def download_preview(self, preview):
        import tempfile

        previews_folder = os.path.join(tempfile.gettempdir(), self.PREVIEWS_FOLDER)
        path = os.path.join(previews_folder, '%s.%s' % (preview['id'], preview['extension']))
        if not os.path.isdir(previews_folder):
            os.makedirs(previews_folder)
        if not os.path.isfile(path):
            try:
                gazu.files.download_preview_file(preview['id'], path)
            except gazu.exception.RouteNotFoundException:
                return ''
        return path

    def download_previews(self, task_previews, destination_folder=_default_preview_folder, file_format="%(id)s.%(extension)s", get_duplicata=False):
        '''
        Download all the previews of a given task

        Args:
            task (dict) : Dict of the kitsu task
            destination_folder (str): Destination where the preview are going to be upload
            file_format (str) : String formatting /!\ the revision key is cast to an integer
            get_duplicata (bool) : Will get all the duplicata with the same name
        '''

        logger = logging.getLogger("kabaret.smks_studio.kitsu")
        previews_length = len(task_previews)
        list_path = []
        already_download = []
        version = 0
        revision = 1
        subversion = 1
        i = 0 # For the progress bar
        # task_previews get exactly the order of Kitsu so it's important to just reversed to clean the versionning systeme
        for preview in reversed(task_previews):
            i += 1
            logger.info("Download kitsu previews :\n  \nprogress:%d", (i/previews_length)*100)
            if preview['original_name'] not in already_download:
                # Correct the versionning system of Kitsu - increment from 1
                if version == 0:
                    revision = int(preview['revision'])
                    version += 1
                elif revision != int(preview['revision']):
                    version += 1
                    revision = int(preview['revision'])
                    subversion = 1
                else:
                    subversion += 1

                path = file_format % dict(
                    original_name=preview['original_name'],
                    revision=int(preview['revision']),
                    extension=preview['extension'],
                    id=preview['id'],
                    subversion=subversion,
                    version=version
                )

                path = os.path.join(destination_folder, path)
                if not os.path.isfile(path):
                    if not os.path.isdir(os.path.dirname(path)):
                        os.makedirs(os.path.dirname(path))
                    try:
                        gazu.files.download_preview_file(preview['id'], path)
                        list_path.append(path)
                        already_download.append(preview['original_name'])
                    except gazu.exception.RouteNotFoundException:
                        return ''
            elif get_duplicata:  # Put preview to the duplicata folder if the original name already
                duplicata_folder = destination_folder + "\\PreviewDuplicata"
                duplicata_path = os.path.join(duplicata_folder, '%s.%s' % (preview['id'], preview['extension']))
                if not os.path.isdir(duplicata_folder):
                    os.makedirs(duplicata_folder)
                if not os.path.isfile(duplicata_path):
                    try:
                        gazu.files.download_preview_file(preview['id'], duplicata_path)
                        list_path.append(duplicata_path)
                    except gazu.exception.RouteNotFoundException:
                        return ''
        return list_path

    def download_attachments(self, task_attachments, destination_folder=_default_attachment_folder, file_format="%(id)s.%(extension)s" ):
        '''
        Download all the attachments of a given task

        Args:
            task_attachments : table of all attachments which are all dict
            destination_folder (str): Destination where the preview are going to be upload
            file_format (str) : String formatting
        '''
        list_path = []
        for attachment_file in task_attachments:
            path = file_format % dict(
                name=attachment_file['name'],
                extension=attachment_file['extension'],
                id=attachment_file['id']
            )
            path = os.path.join(destination_folder, path)
            if not os.path.isdir(destination_folder):
                os.makedirs(destination_folder)
            if not os.path.isfile(path):
                try:
                    gazu.files.download_attachment_file(attachment_file['id'], path)
                    list_path.append(path)
                except gazu.exception.RouteNotFoundException:
                    return ''
        return list_path

    @handle_route_error
    def add_preview(self, task, preview_file, is_main_preview=True, task_status=None,
                    comment=""):
        """
        :param dict/str task: Task dict or task id
        :param preview_file: Path of the file to upload to kitsu
        :param is_main_preview:
        :param task_status: Task status short name
        :param str comment: Comment to add when adding the preview
        :return: return the preview_file
        """

        if not isinstance(task, dict):
            task = gazu.task.get_task(task)
        if not task_status:
            task_status = task['task_status_id']
        else:

            if not self._status_by_short_name:
                self._update_status()
            elif not self._status_by_short_name.get(task_status):
                self._update_status(clear_cache=True)

            task_status = self._status_by_short_name.get(task_status)

            task_status = task_status['id'] if task_status else task['task_status_id']

        comment = gazu.task.add_comment(task, task_status, comment, self._current_user)
        preview_file = gazu.task.add_preview(task, comment, preview_file)
        if is_main_preview:
            gazu.task.set_main_preview(preview_file)
        return preview_file

    def add_previews(self, task, preview_files, is_main_preview=False, status=None, force=False):
        import tempfile
        from smks_studio.utils.file import is_video
        from smks_studio.flow.common.action.video import ConvertVideo

        previews = self.get_previews(task)
        existing_files = [preview['file']['name'] for preview in previews if 'file' in preview]
        filtered_files = []
        handled = []

        for preview_file in preview_files:
            if is_video(preview_file):
                basename = os.path.basename(preview_file)
                dst_file = os.path.join(tempfile.gettempdir(), basename+'.mp4')
                if force or os.path.basename(dst_file) not in existing_files:
                    ConvertVideo.convert(preview_file, dst_file, 'mp4')
                    filtered_files.append(dst_file)
                    handled.append(preview_file)
            elif os.path.basename(preview_file) not in existing_files:
                filtered_files.append(preview_file)
                handled.append(preview_file)

        if not is_main_preview:
            is_main_preview = len(existing_files) == 0

        if not filtered_files:
            return handled

        if not isinstance(task, dict):
            task = gazu.task.get_task(task)

        if status:
            task_status = self.get_status_by_name(status)
        else:
            task_status = task['task_status_id']
        comment = "Post new previews from files:\n%s" % "\n * ".join([''] + filtered_files)
        comment = gazu.task.add_comment(task, task_status, comment, self._current_user,
                                        attachments=list(filtered_files))

        for preview_file in filtered_files:
            preview = gazu.task.add_preview(task, comment, preview_file)
            if is_main_preview:
                gazu.task.set_main_preview(preview)
                is_main_preview = False
        return handled

    def get_episode_by_name(self, episode_name):
        """
        :param (str) episode_name:  name of the episode
        :return: Return dict of the episode
        """
        episode = gazu.shot.get_episode_by_name(self.project, episode_name)
        if not episode:
            raise InvalidIDError("Cannot find episode {} in Kitsu".format(episode_name))
        return episode

    @staticmethod
    def get_sequence_shot_by_name(sequence_dict, shot_name):
        """ Get the dict of a shot with the given sequence Dict and the shot name
        :param sequence_dict:
        :param shot_name:
        :return:
        """
        shot = gazu.shot.get_shot_by_name(sequence_dict, shot_name)
        if not shot:
            raise InvalidIDError("Cannot find shot {} in sequence {} in Kitsu".format(shot_name, sequence_dict['name']))
        return shot

    @classmethod
    def default_name_comparator(cls, name1, name2):
        return name1 == name2

    def get_task_shot_by_name(self, shot_dict, task_name, clear_cache=False, name_comparator=None):
        """
        :param shot_dict: Dict of the shot
        :param task_name: Name of the task
        :param clear_cache: Set to True if you want to make sure you have the very last task info
        :param (str, str) -> bool name_comparator: if given, this parameter must be a function
        which is used to compare the given task name with the tasks names of the server
        :return: Return the dict of the task or False if it didn't found the task
        """
        tasks = gazu.task.all_task_types_for_shot(shot_dict)
        task = {}
        task_name = task_name

        if not name_comparator:
            name_comparator = self.default_name_comparator

        for task_type in tasks:
            if name_comparator(task_name, task_type["name"]):
                task = task_type
        if task:
            if clear_cache:
                gazu.task.all_tasks_for_entity_and_task_type.clear_cache()
            return gazu.task.all_tasks_for_entity_and_task_type(shot_dict, task)[0]
        else:
            raise InvalidIDError("Cannot find {} task in shot {} in Kitsu".format(task_name, shot_dict['name']))

    def get_sequence_by_name(self, episode_dict, sequence_name):
        """ Get the dict of a sequence with the given episode dict
        :param episode_dict: Episode dict
        :param sequence_name: Sequence name
        :return: Dict of the sequence
        """
        sequence = gazu.shot.get_sequence_by_name(self.project, sequence_name, episode=episode_dict)
        if not sequence:
            raise InvalidIDError("Cannot find sequence {} in episode {} in Kitsu".
                                 format(sequence_name, episode_dict['name']))
        return sequence

    def get_asset_task_by_name(self, task_name, asset_name, name_comparator=None):
        """
        Get a task of a given asset.
        :param str task_name: Name of the task
        :param str asset_name: Name of the asset
        :param func name_comparator: (str, str) -> bool name_comparator: if given, this parameter must be a function
        which is used to compare the given task name with the tasks names of the server
        :return: Task dict
        :rtype: dict
        """
        if not name_comparator:
            name_comparator = self.default_name_comparator

        assets = gazu.asset.all_assets_for_project(self.project)
        asset_dict = dict()
        for asset in assets:
            if name_comparator(asset_name, asset.get("name")):
                asset_dict = asset
                break

        if not asset_dict:
            raise InvalidIDError("Cannot find asset {} in Kitsu project {}".format(asset_name,
                                 self.project.get("name")))

        tasks = gazu.task.all_tasks_for_asset(asset_dict)
        task_dict = dict()
        for task in tasks:
            task_type_id = task.get("task_type_id")
            task_type = gazu.task.get_task_type(task_type_id)

            if name_comparator(task_name, task_type.get("name")):
                task_dict = task
                break

        if not task_dict:
            raise InvalidIDError("Cannot find task {} for asset {} in Kitsu".format(task_name, asset_name))

        return task_dict

    def get_task_by_episode_sequence_shot_name(self,
                                               task_name,
                                               episode_name,
                                               sequence_name,
                                               shot_name,
                                               clear_cache=False,
                                               name_comparator=None):
        """
        Get a task for a specific shot by giving task name, episode name, sequence name, and shot name
        :param (str) episode_name: Episode name
        :param (str) sequence_name: Sequence name
        :param (str) shot_name: Shot name
        :param (str) task_name: Task name
        :param (bool) clear_cache: Set to True if you want the very last task info
        :param (str, str) -> bool name_comparator: if given, this parameter must be a function
        which is used to compare the given task name with the tasks names of the server
        :return: Task dict
        :rtype: dict
        """
        episode = self.get_episode_by_name(episode_name)
        sequence = self.get_sequence_by_name(episode, sequence_name)
        shot = self.get_sequence_shot_by_name(sequence, shot_name)
        task = self.get_task_shot_by_name(shot, task_name, clear_cache, name_comparator)
        return task

    @handle_route_error
    def post_task_comment(self, task, comment, status=None, attachments=None):
        if attachments is None:
            attachments = []
        if not isinstance(task, dict):
            task = gazu.task.get_task(task)
        task_status = self.get_status_by_name(status) if status else None
        if not task_status:
            task_status = task['task_status_id']
        try:
            gazu.task.add_comment(
                task, task_status, comment, self._current_user, attachments=attachments
            )
        except Exception as e:
            import traceback
            self.logger.debug(traceback.format_exc())
            if attachments:
                gazu.task.add_comment(task, task_status, comment, self._current_user)
            else:
                self.logger.warning("Cannot post comment to Kitsu: %s" % e)

    def update_asset_metada(self, asset, **metadata):
        gazu.asset.update_asset_data(asset, metadata)

    def add_shot(self, seq_name, shot_name, tasks=None, frame_in=None, frame_out=None, **metadata):
        """
        Obsolete, use the ensure_shot_exists method instead
        We don't use this anymore as this is the format for Short Film in Kitsu
        We use the TV/SHOW format now with Burrow
        """

        sequence = gazu.shot.get_sequence_by_name(self.project, seq_name)
        if not sequence:
            sequence = gazu.shot.new_sequence(self.project, seq_name)
        nb_frames = None
        if frame_in is not None and frame_out is not None:
            nb_frames = frame_out - frame_in + 1
        shot = gazu.shot.get_shot_by_name(sequence, shot_name)
        if not shot:
            shot = gazu.shot.new_shot(self.project, sequence, shot_name,
                                      nb_frames=nb_frames, frame_in=frame_in,
                                      frame_out=frame_out, data=metadata)
        elif (frame_in or frame_out) or metadata:
            self.update_shot_range(shot, frame_in, frame_out)

        if tasks is None:
            tasks_ids = gazu.project.get_project(self.project["id"])["task_types"]
            for task_id in tasks_ids:
                try:
                    task_type = gazu.task.get_task_type(task_id)
                except gazu.exception.RouteNotFoundException:
                    continue
                if task_type.get("for_shots"):
                    gazu.task.new_task(shot, task_type)
        else:
            for task in tasks:
                task_type = gazu.task.get_task_type_by_name(task)
                if not task_type:
                    self.logger.debug("Cannot found \"%s\" task type" % task)
                else:
                    gazu.task.new_task(shot, task_type)
        return shot["id"]

    def ensure_shot_exists(self,
                           episode_name,
                           seq_name,
                           shot_name,
                           tasks=None,
                           frame_in=None,
                           frame_out=None,
                           **metadata):
        """
        Ensure shot exists in prod tracker, if not, creates it
        Same for given sequence and episode
        :param str episode_name: Episode  name
        :param str seq_name: Sequence name
        :param str shot_name: Shot name
        :param list(str) tasks: name of tasks to create
        :param int frame_in: start frame of shot
        :param int frame_out: end frame of shot
        :param metadata: Noce
        :return: Shot dict
        :rtype: dict
        """

        episode = gazu.shot.get_episode_by_name(self.project, episode_name)
        if not episode:
            episode = gazu.shot.new_episode(self.project, episode_name)
            # clear caches
            self.clear_episodes_caches()

        sequence = gazu.shot.get_sequence_by_name(self.project, seq_name, episode)
        if not sequence:
            sequence = gazu.shot.new_sequence(self.project, seq_name, episode)
            # clear caches
            self.clear_sequences_caches()

        nb_frames = None
        if frame_in is not None and frame_out is not None:
            nb_frames = frame_out - frame_in + 1
        shot = gazu.shot.get_shot_by_name(sequence, shot_name)
        if not shot:
            shot = gazu.shot.new_shot(self.project, sequence, shot_name,
                                      nb_frames=nb_frames, frame_in=frame_in,
                                      frame_out=frame_out, data=metadata)
            # clear caches
            self.clear_shots_caches()

        else:
            if frame_in or frame_out:
                self.update_shot_range(shot, frame_in, frame_out)
            if metadata:
                self.update_shot_metadata(shot, **metadata)

        if tasks is None:
            tasks_ids = gazu.project.get_project(self.project["id"])["task_types"]
            if not tasks_ids:
                tasks_ids = [task_type["id"] for task_type in gazu.task.all_task_types()]
            for task_id in tasks_ids:
                try:
                    task_type = gazu.task.get_task_type(task_id)
                except gazu.exception.RouteNotFoundException:
                    continue
                if task_type.get("for_entity") == "Shot":
                    gazu.task.new_task(shot, task_type)
        else:
            for task in tasks:
                task_type = gazu.task.get_task_type_by_name(task)
                if not task_type:
                    self.logger.debug("Cannot find \"%s\" task type" % task)
                else:
                    gazu.task.new_task(shot, task_type)
        return shot

    def ensure_episode_exists(self, episode_name):
        """
        Ensure episode exists in prod tracker, if not, creates it
        :param str episode_name: name of the episode
        :return: episode dict
        :rtype: dict
        """
        episode = gazu.shot.get_episode_by_name(self.project, episode_name)
        if episode:
            return episode
        else:
            episode = gazu.shot.new_episode(self.project, episode_name)
            return episode

    def ensure_asset_exists(self,
                            asset_name,
                            asset_type_name,
                            tasks=None,
                            episode_name=None):
        """
        Ensure asset exists in prod tracker, if not, creates it
        :param str asset_name: name of the asset
        :param str asset_type_name: type name of the asset, e.g : Prop
        :param list(str) tasks: name of tasks to create
        :param str episode_name: name of the episode to assign the asset to (Pack)
        :return: asset dict
        :rtype: dict
        """
        asset = gazu.asset.get_asset_by_name(self.project, asset_name)

        if asset:
            return asset
        asset_type = gazu.asset.get_asset_type_by_name(asset_type_name)
        if not asset_type:
            self.logger.debug("Cannot find asset type '{}' in kitsu".format(asset_type_name))
            asset_types = gazu.asset.all_asset_types()
            asset_type = asset_types[0]
            self.logger.debug("Using asset type '{}' instead for asset '{}'".format(asset_type, asset_name))

        if episode_name:
            episode = self.ensure_episode_exists(episode_name)
        else:
            episode = None
        asset = gazu.asset.new_asset(self.project, asset_type, asset_name, episode=episode)

        if tasks is None:
            tasks_ids = gazu.project.get_project(self.project["id"])["task_types"]
            if not tasks_ids:
                tasks_ids = [task_type["id"] for task_type in gazu.task.all_task_types()]
            for task_id in tasks_ids:
                try:
                    task_type = gazu.task.get_task_type(task_id)
                except gazu.exception.RouteNotFoundException:
                    continue
                if task_type.get("for_entity") == "Asset":
                    gazu.task.new_task(asset, task_type)

        else:
            for task in tasks:
                task_type = gazu.task.get_task_type_by_name(task)
                if not task_type:
                    self.logger.debug("Cannot find '{}' task type".format(task))
                else:
                    gazu.task.new_task(task, task_type)

        return asset

    def ensure_task_exists(self, task_type_name, entity_id):
        """
        Ensure task exists in prod tracker, if not, creates it
        If the given task_type_name does not exist in Kitsu, raises a TypeError
        :param str task_name: name of the task
        :param str task_type_name: name of the task type
        :param int entity_id: id of the parent entity
        :return: task
        :rtype: dict
        """
        entity = gazu.entity.get_entity(entity_id)
        task_type = gazu.task.get_task_type_by_name(task_type_name)
        if not task_type:
            raise TypeError("'{}' is not a valid task type in Kitsu".format(task_type_name))
        task = gazu.task.get_task_by_name(entity, task_type)

        if task:
            return task

        task = gazu.task.new_task(entity, task_type)

        return task

    def update_shot_range(self, shot, frame_in, frame_out):
        if not isinstance(shot, dict):
            shot = gazu.shot.get_shot(shot)
        shot["nb_frames"] = (frame_out - frame_in + 1)
        data = shot.get("data", dict())
        data.update(dict(frame_in=frame_in, frame_out=frame_out))
        shot["data"] = data
        gazu.shot.update_shot(shot)

    def update_shot_metadata(self, shot, **metadata):
        gazu.shot.update_shot_data(shot, metadata)

    def change_sequence_episode(self, sequence, new_episode):
        if isinstance(new_episode, str):
            new_episode = gazu.shot.get_episode_by_name(project=self.project, episode_name=new_episode)
        if isinstance(sequence, str):
            sequence = gazu.shot.get_sequence_by_name(project=self.project, sequence_name=sequence)

        sequence["parent_id"] = new_episode["id"]
        gazu.shot.update_sequence(sequence)

    def _update_status(self, clear_cache=False):
        """
        Sync intern Kabaret dicts from kitsu info
        This function is made to avoid requesting kitsu too much
        :param bool clear_cache: Set to True if you just updated Kitsu to have the very last info
        """
        if not self.is_connected():
            return False

        self._status = dict()
        self._status_by_name = dict()
        self._status_by_short_name = dict()
        self._all_status = dict()

        # Only the function get_project return the project status but just the ID
        if clear_cache:
            gazu.project.get_project.clear_cache()
        project_statuses = gazu.project.get_project(self.project['id'])['task_statuses']

        if not project_statuses:  # If there are no status restriction in the settings it will be empty
            project_statuses = gazu.task.all_task_statuses()  # Return a list of dict
            for status in project_statuses:
                self._status[status['id']] = status
                self._all_status[status['id']] = status
                self._status_by_short_name[status['short_name']] = status
                self._status_by_name[status['name']] = status
        else:
            for status_id in project_statuses:
                status = gazu.task.get_task_status(status_id)
                self._status[status['id']] = status
                self._status_by_short_name[status['short_name']] = status
                self._status_by_name[status['name']] = status

            project_statuses = gazu.task.all_task_statuses()
            for status in project_statuses:
                self._all_status[status['id']] = status

    def ensure_status_exists(self, short_name):
        """
        Ensure given status short name exists in kitsu project
        If not, creates it and adds it to project
        """
        short_names = self._status_by_short_name.keys()
        if short_name not in short_names:
            self.add_task_status(short_name)

    @handle_route_error
    def set_task_status(self, task_id, status_short_name, comment="", attachments=None):
        """
        Set a task's status and add a comment with the current user.
        :param task_id: ID of the task
        :param status_short_name: Status short name
        :param comment: comment to add to status change
        :param attachments: List of attachments
        """
        status_dict = gazu.task.get_task_status_by_short_name(status_short_name)
        if not status_dict:
            raise InvalidIDError("Status {} not found in task {} in Kitsu".format(status_short_name, task_id))

        if not attachments:
            attachments = []
        gazu.task.add_comment(task_id, status_dict, comment, self._current_user, attachments=attachments)

    def set_shot_task_status(self, sequence_name, shot_name, task_name, status, comment=None):
        shot_id = self.find_shot_id(sequence_name, shot_name)
        tasks = self.get_shot_tasks(shot_id)
        for task in tasks:
            if task['task_type_name'] == task_name:
                task_id = task['id']
        self.set_task_status(task_id, status)

    def get_status_by_name(self, name):
        """
        Get status dict of a project by giving the status name (or short name).
        :param name: Name of the status
        :return: Status dict
        :rtype: dict
        """
        self._update_status()
        name = name.lower()
        for status in self._status.values():
            if status["name"].lower() == name or status["short_name"].lower() == name:
                return status
        raise InvalidIDError("Cannot found {} status name or short name in the current Kitsu project {}".
                             format(name, self.project['name']))

    @handle_route_error
    def get_task_status(self, task):
        if not isinstance(task, dict):
            task_dict = gazu.client.get("/data/tasks/%s" % task)
            if not task_dict:
                raise InvalidIDError("Cannot find task {} in Kitsu".format(task))
            task = task_dict
        if task['task_status_id'] not in self._status:
            self._update_status()
        try:
            return self._status[task['task_status_id']]['short_name'].upper()
        except KeyError:
            self.logger.debug("There is no {} in project status. So we try in all project status"
                              .format(task['task_status_id']))
            try:
                return self._all_status[task['task_status_id']]['short_name'].upper()
            except KeyError:
                raise InvalidIDError("Status id {} not found in Kitsu status".format(task['task_status_id']))

    @handle_route_error
    def get_task_assigned_user(self, task):
        if isinstance(task, basestring):
            try:
                task = gazu.task.get_task(task)
            except gazu.exception.RouteNotFoundException:
                return None
        assigned = task.get("assignees")
        if assigned:
            assigned = assigned[0]
            if not isinstance(assigned, dict):
                if assigned not in self._persons:
                    self._persons[assigned] = gazu.person.get_person(assigned)
                assigned = self._persons[assigned]
            user = self.root().session().cmds.Flow.find_user(email=assigned['email'], full_name=assigned['full_name'])
            return user
        return None

    @handle_route_error
    def get_user_tasks(self, user):
        tasks = gazu.task.all_tasks_for_person(user)
        return tasks

    @handle_route_error
    def get_current_user_tasks(self):
        if self._current_user:
            tasks = gazu.task.all_tasks_for_person(self._current_user)
            result = dict()
            for task in tasks:
                result[task['id']] = dict(status=task['task_status_short_name'].upper(),
                                          name=task['task_type_name'],
                                          parent_name=task['entity_name'],
                                          is_from_shot=bool(task['sequence_name']))
            return result
        return dict()

    def get_shot_link(self, shot):
        """ Get the kitsu URL link of a given shot (can be a Kitsu dict or the Kitsu ID)
        :param shot:
        :return: Kitsu url string of the given shot
        """
        if not isinstance(shot, dict):
            try:
                shot = gazu.shot.get_shot(shot)
            except gazu.exception.RouteNotFoundException:
                raise RuntimeError("Cannot find this task(%s) in Kitsu" % shot)
        shot['project_id'] = self.project['id']
        return gazu.shot.get_shot_url(shot)

    @handle_route_error
    def get_asset_link(self, asset):
        """ Get the kitsu URL link of a given asset (can be a Kitsu dict or the Kitsu ID)
        :param asset:
        :return: Kitsu url string of the given asset
        """
        if not isinstance(asset, dict):
            try:
                asset = gazu.asset.get_asset(asset)
            except gazu.exception.RouteNotFoundException:
                raise RuntimeError("Cannot find this task(%s) in Kitsu" % asset)
        asset['project_id'] = self.project['id']
        return gazu.asset.get_asset_url(asset)

    @handle_route_error
    def get_task_link(self, task):
        """ Get the kitsu URL link of a given task (can be a Kitsu dict or the Kitsu ID)
        :param task: kitsu ID of the given task
        :return: Kitsu url string of the given task
        """
        if not isinstance(task, dict):
            try:
                task = gazu.task.get_task(task)
            except gazu.exception.RouteNotFoundException:
                raise RuntimeError("Cannot find this task(%s) in Kitsu" % task)
        task['project_id'] = self.project['id']
        return gazu.task.get_task_url(task)

    @handle_route_error
    def get_asset_casting(self, asset):
        if not isinstance(asset, dict):
            asset = gazu.asset.get_asset(asset)
        casting = []
        for casted in gazu.casting.get_asset_casting(asset):
            for i in range(casted.get("nb_occurences", 1)):
                casting.append((casted["asset_name"], casted["asset_id"]))
        return casting

    @handle_route_error
    def set_casting(self, shot, casting):
        """
        Replace kitsu casting with Kabaret casting
        """
        gazu.casting.update_shot_casting(self.project, shot, casting)

    @handle_route_error
    def get_shot_casting(self, shot):
        if not isinstance(shot, dict):
            shot = gazu.shot.get_shot(shot)
        casting = []
        for casted in gazu.casting.get_shot_casting(shot):
            for i in range(casted.get("nb_occurences", 1)):
                casting.append((casted["asset_name"], casted["asset_id"]))
        return casting

    def get_entity_from_id(self, id, type):
        if type == "shot":
            return gazu.shot.get_shot(id)["entity"]
        elif type == "asset":
            return gazu.asset.get_asset(id)["entity"]
        elif type == "task":
            return gazu.task.get_task(id)["entity"]

    def add_task_status(self, status_short_name):
        """
        Adds status to project from short name
        If status does not exist in all projects, creates it and add it to project
        :param str project_name: name of the project to add the status to
        :param str status_short_name: short name of the status to add
        """

        status_dict = gazu.task.get_task_status_by_short_name(status_short_name)
        if not status_dict:
            import random

            color = '#%02X%02X%02X' % (random.randint(0, 255), random.randint(0, 255), random.randint(0, 255))

            status_dict = gazu.task.new_task_status(status_short_name, status_short_name, color)
        gazu.project.add_task_status(self.project, status_dict)
        self._update_status(clear_cache=True)

    def get_statuses_by_short_name(self):
        if not self._status_by_short_name:
            self._update_status()
        return self._status_by_short_name

    def prod_tracker_name(self):
        """
        Name of prod tracker
        :return: name
        :rtype: str
        """
        return "Kitsu"

    def all_assets_for_project(self):
        return gazu.asset.all_assets_for_project(self.project)

    @staticmethod
    def clear_episodes_caches():
        """
        Call this every time you create a new episode in Kitsu
        to ensure we have the very last info from kitsu
        """
        gazu.shot.all_episodes_for_project.clear_cache()
        gazu.shot.get_episode_by_name.clear_cache()
        gazu.shot.get_episode.clear_cache()
        gazu.shot.get_episode_url.clear_cache()
        gazu.shot.get_episode_from_sequence.clear_cache()

    @staticmethod
    def clear_sequences_caches():
        """
        Call this every time you create a new sequence in Kitsu
        to ensure we have the very last info from kitsu
        """
        gazu.shot.all_sequences_for_episode.clear_cache()
        gazu.shot.get_sequence_from_shot.clear_cache()
        gazu.shot.get_sequence_by_name.clear_cache()
        gazu.shot.get_sequence.clear_cache()

    @staticmethod
    def clear_shots_caches():
        """
        Call this every time you create a new shot in Kitsu
        to ensure we have the very last info from kitsu
        """
        gazu.shot.all_shots_for_sequence.clear_cache()
        gazu.shot.get_shot.clear_cache()
        gazu.shot.get_shot_url.clear_cache()
        gazu.shot.get_shot_by_name.clear_cache()

    @staticmethod
    def remove_shot(shot):
        """
        Removes a shot from Kitsu's database
        Will also remove all tasks under this shot
        :param dict shot: Kitsu shot
        """

        for task in gazu.task.all_tasks_for_shot(shot):
            try:
                gazu.task.remove_task(task)
            except gazu.exception.RouteNotFoundException:
                pass

        gazu.shot.remove_shot(shot)

    @staticmethod
    def remove_sequence(sequence):
        """
        Removes a sequence from Kitsu's database
        Will also remove all shots and tasks under this sequence
        :param dict sequence: Kitsu sequence
        """

        for shot in gazu.shot.all_shots_for_sequence(sequence):
            KitsuClient.remove_shot(shot)

        gazu.shot.remove_sequence(sequence)

    def is_kitsu_project_exist(self):
        kabaret_kitsu_name = self.project_name.get()
        kitsu_info = gazu.project.get_project_by_name(kabaret_kitsu_name)
        if kitsu_info is None:
            return False
        return True

    @classmethod
    def copy_project(cls, project_source, project_destination, with_content=False):
        """
        Copy settings from a project to another
        if with_content is True, it also copy all assets and shots
        but for now this is bullshit
        """
        project_source = gazu.project.get_project(project_source["id"])
        for key in ("fps", "ratio", "resolution", "production_style"):
            project_destination[key] = project_source[key]
        gazu.project.update_project(project_destination)
        for status in gazu.task.all_task_statuses_for_project(project_source):
            gazu.project.add_task_status(project_destination, status)
        for task_type in gazu.task.all_task_types_for_project(project_source):
            gazu.project.add_task_type(project_destination, task_type, 0)
        for asset_type in project_source["asset_types"]:
            gazu.project.add_asset_type(project_destination, asset_type)
        if with_content:
            raise NotImplementedError("Copy Project will all content is not implemented")

    def create_default_project(self, project_name, project_type=""):
        """
        Create the kitsu project using Template3D project settings
        """
        if not project_type:
            project_type = ProjectKitsuTypeChoices.CHOICES[ProjectKitsuTypeChoices.DEFAULT]
        self.project_name.set(project_name)
        self.project_type.set(project_type)
        self._authenticate()
        if self.is_kitsu_project_exist():
            project = gazu.project.get_project_by_name(project_name)
            if len(gazu.task.all_task_types()) > 2:
                raise RuntimeError("This kitsu project already exist !")
        else:
            project = gazu.project.new_project(project_name, production_type=project_type)
        template = gazu.project.get_project_by_name("Template3D")
        self.copy_project(template, project)
        return project
