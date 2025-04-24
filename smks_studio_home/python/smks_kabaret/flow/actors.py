"""
Override of kabaret.app.actors, it overrides especially Flow, FlowCmds and HomeRoot.
"""

import getpass
import json
import logging
import os
import sys
import threading
import redis
import time

from kabaret import flow
from kabaret.app._actor import Actor
from kabaret.app.actors.flow.actor import Flow, FlowCmds, Cmd
from kabaret.app.actors.flow.actor import ProjectRoot
from kabaret.app.actors.flow.generic_home_flow import AbstractHomeRoot
from kabaret.app.actors.flow.generic_home_flow import ProjectsMap, CreateProjectAction, \
    ProjectStatusChoiceValue
from kabaret.app.actors.cluster import ClusterCmds
from kabaret.app.actors.flow.utils import import_object
from kabaret.flow import MemoryValueStore
from kabaret.flow.object import Root
from kabaret.flow_button_pages import button_home
from kabaret.flow_button_pages.button_home import HomeSettings
from kabaret.app.actors.cluster import Connect
from six import text_type as unicode
from .user import Users, User


class SmksFlowCmds(FlowCmds):
    """
    Override of FlowCmds. In kabaret you can use "commands", which are abstract
    actions which will ask backend to do something and/or returns a result. (For now,
    this system is notrelevant anymore because frontend and backend are in the
    same programs, but would be usefull if they are separated (which was the case
    in Kabaret 1) `FlowCmds` register some commands which can be called like this

    ```python
    global_settings = self.root().session().cmds.Flow.get_global_settings()
    ```

    While the commands are planned for working in separated front and back, the
    returned data should be native type (int, bool, str, list, dict, ...)
    """


@SmksFlowCmds.cmd
class Get_Global_Settings(Cmd):
    """
    Return the cross-projects settings as a dict
    Please see smks_kabaret.flow.actors.FlowSettings which is the object
    from which we fetch the settings
    """

    def _decode(self, *args, **kwargs):
        pass

    def _execute(self):
        return self.actor().get_settings_dict()


@SmksFlowCmds.cmd
class Get_Project(Cmd):

    def __init__(self, cmds):
        super(Get_Project, self).__init__(cmds)
        self._project_name = None

    def _decode(self, *args, **kwargs):
        self._project_name = args[0] if len(args) else kwargs['project_name']

    def _execute(self):
        return self.actor().get_project_info(self._project_name)


@SmksFlowCmds.cmd
class Update_Project_Info(Cmd):

    def __init__(self, cmds):
        super(Update_Project_Info, self).__init__(cmds)
        self._project_name = None
        self.info = None

    def _decode(self, *args, **kwargs):
        self._project_name = args[0] if len(args) else kwargs['project_name']
        self.info = args[1] if len(args) > 1 else kwargs['info']

    def _execute(self):
        if 'status' in self.info:
            self.actor().set_project_status(self._project_name, self.info['status'])
        if 'settings' in self.info:
            self.actor().update_project_settings(self._project_name, self.info['settings'])


@SmksFlowCmds.cmd
class Get_Projects(Cmd):

    def _decode(self, *args, **kwargs):
        pass

    def _execute(self):
        return self.actor().get_projects_info()


@SmksFlowCmds.cmd
class Assign_User_Project(Cmd):
    """
    Assign a project to the given user
    """

    def _decode(self, username, project_name):
        self._username = username
        self._project_name = project_name

    def _execute(self):
        return self.actor().assign_user_project(self._username, self._project_name)


@SmksFlowCmds.cmd
class Get_User_Projects(Cmd):
    '''
    Returns the oid of the object pointed by 'path'.
    Path may contain . and .., have several consecutive / etc...
    If a coresponding oid of an existing object is not found, None
    is returned
    '''

    def _decode(self, *args, **kwargs):
        pass

    def _execute(self):
        return self.actor().get_user_projects()


@SmksFlowCmds.cmd
class Get_Users(Cmd):
    '''
    Returns the oid of the object pointed by 'path'.
    Path may contain . and .., have several consecutive / etc...
    If a coresponding oid of an existing object is not found, None
    is returned
    '''

    def _decode(self, *args, **kwargs):
        pass

    def _execute(self):
        return self.actor().get_users_info()


@SmksFlowCmds.cmd
class Current_User(Cmd):

    def _decode(self, *args, **kwargs):
        pass

    def _execute(self):
        user = self.actor().current_user()
        return None if not user else user.info()


@SmksFlowCmds.cmd
class Find_User(Cmd):

    def __init__(self, cmds):
        super(Find_User, self).__init__(cmds)
        self._args = []
        self._kwargs = dict()

    def _decode(self, *args, **kwargs):
        self._args = args
        self._kwargs = kwargs

    def _execute(self):
        user = self.actor().find_user(*self._args, **self._kwargs)
        if not user:
            return None
        return user.info()


@SmksFlowCmds.cmd
class Run_Action(Cmd):
    """
    Flow command to invoke action behavior, it takes two arguments: action oid and selected button
    session.cmds.Flow.run_action(action_oid, button)
    Update: This action store analytics to give information about how much an action is used and in which context
    ANALYTICS_DATA will store for each Action type a dict of usage indexed by their call time in
    seconds
    The information stored for each usage are the following:
    [
        the action oid,
        the user who ran it,
        'button' or 'script',
        error type if happened,
        the executable which ran it (python, maya, blender...)
    ]
    e.g.:
    {
        "OpenEmptyMaya": { usages: {
            125486325: ["/Quick/open_maya", "max", "button",
                "No error", "python.exe"],
            125486781: ["/BurrowTest/open_maya", "firegreen", "button",
                "Error ('yolo' is not defined)", "python.exe"]
        }, count: 0 }  /* count is not used anymore */
    }
    """

    ANALYTICS_DATA = None  # type: dict[str, dict[str, int|dict]]
    ANALYTICS_DATA_FILE = None
    ANALYTICS_FOLDER = r""  # TODO: put a new folder for analytics

    @classmethod
    def init_analytics(cls):
        """
        read analytics data to initialize the data collect
        """
        from datetime import datetime

        now = datetime.now()
        cls.ANALYTICS_DATA_FILE = os.path.join(cls.ANALYTICS_FOLDER, now.strftime("%Y-%m-%d.json"))
        cls.ANALYTICS_DATA = dict()

    @classmethod
    def save_analytics(cls):
        """
        save analytics data to store the data collect
        """
        if not cls.ANALYTICS_FOLDER:
            return
        if not os.path.isdir(cls.ANALYTICS_FOLDER):
            os.makedirs(cls.ANALYTICS_FOLDER)
        if cls.ANALYTICS_DATA_FILE:
            data = dict()
            if os.path.isfile(cls.ANALYTICS_DATA_FILE):
                with open(cls.ANALYTICS_DATA_FILE, 'r') as fp:
                    try:
                        data = json.load(fp)  # type: dict
                    except json.JSONDecodeError:
                        data = dict()
            if data:
                for action in cls.ANALYTICS_DATA:
                    if action in data and isinstance(data[action]["usages"], dict):
                        data[action]["usages"].update(cls.ANALYTICS_DATA[action]["usages"])
                    else:
                        data[action] = cls.ANALYTICS_DATA[action]
            else:
                data = cls.ANALYTICS_DATA
            with open(cls.ANALYTICS_DATA_FILE, 'w') as fp:
                json.dump(data, fp=fp)

    def _decode(self, oid, button):
        self.oid = oid
        self.button = button

        if not self.ANALYTICS_DATA:
            self.init_analytics()

    def handle_error(self, exception):
        """
        function called when the action failed
        :param Exception exception: exception thrown by the action execution
        """
        import traceback
        import logging
        import sys
        import socket

        exc_type, exc_value, exc_traceback = sys.exc_info()
        d = {
            'traceback': ''.join(traceback.format_exception(exc_type, exc_value, exc_traceback)),
            'oid': self.oid,
            'executable': sys.executable,
            'machine': socket.gethostname(),
        }
        exception_content = [str(arg) for arg in exception.args]
        logging.getLogger('kabaret.smks_studio').error("Error when running {}:\n\n<b>{}</b>".format(
            self.oid, unicode(' '.join(exception_content))
        ), extra=d)
        traceback.print_exc()

    def _execute(self):
        import sys
        import traceback
        import time

        o = self.actor().get_object(self.oid)
        is_button = "on_button" in "\n".join(traceback.format_stack()[-4:-2])
        action_name = o.__class__.__name__

        if action_name not in self.ANALYTICS_DATA:
            # count should not be used anymore
            self.ANALYTICS_DATA[action_name] = dict(usages=dict(), count=0)

        current_time = int(time.time() * 10)
        if isinstance(self.ANALYTICS_DATA[action_name]["usages"], dict):  # retro compatibility
            self.ANALYTICS_DATA[action_name]["usages"][current_time] = [
                o.oid(), self._cmds.current_user()["account_name"], "button" if is_button else "script",
                "No error", os.path.basename(sys.executable)
            ]

        try:
            return o.run(self.button)
        except Exception as e:
            self.handle_error(e)
            self.ANALYTICS_DATA[action_name]["usages"][current_time][-2] = "ERROR ({})".format(e)


@SmksFlowCmds.cmd
class Get_Object_UI(Cmd):
    """
    Returns the ui dict for the given oid
    """

    def _decode(self, oid):
        self.oid = oid

    def _execute(self):
        o = self.actor().get_object(self.oid)
        parent = o._mng.parent
        root = o.root()
        if (
                parent is None  # means o is a Root
                or parent is root  # means o is a Project
                or isinstance(parent, flow.MAP_TYPES)  # means o is a Mapped Item
        ):
            # Those object have no parent relation
            # so there is no default ui values:
            ui = {}
            o._fill_ui(ui)
        else:
            # Doing this for dynamic relations (added with SmksObject.add_relation())
            ui = {}
            for relation in parent._mng.relations():
                if relation.name == o.name():
                    ui = relation.get_ui(of=parent)
                    break
        return ui


@SmksFlowCmds.cmd
class Get_Object_Info(Cmd):
    '''
    Returns infos about the actions in the given oid.
    '''

    def _decode(self, oid, context=None):
        self.oid = oid
        self.context = context

    def _execute(self):
        parent, relation_name = self.oid.rsplit('/', 1)
        parent = self.actor().get_object(parent)

        if not isinstance(parent, flow.MAP_TYPES):
            for relation in parent._mng.relations():
                if relation.name != relation_name:
                    continue

                ui_config = relation.get_ui(parent)
                group = ui_config.get('group')
                return (
                    relation.index,
                    group,
                    (relation.name,),
                    {
                        'action_icon': relation.related_type.ICON,
                        'ui': ui_config,
                        'oid': self.oid,
                        'path': (),
                    }
                )
        else:
            o = parent.get_mapped(relation_name)
            row = parent.row(o)[1]
            ui_config = row.get('_style', {})
            group = ui_config.get('group')
            return (
                0,
                group,
                (relation_name,),
                {
                    'action_icon': ui_config.get('icon'),
                    'ui': ui_config,
                    'oid': self.oid,
                    'path': (),
                }
            )


@SmksFlowCmds.cmd
class Get_Mapped_Rows(Cmd):
    '''
    Returns all the rows shown inline for the given map.
    '''

    def _decode(self, map_oid, filter="", page_size=None):
        self.map_oid = map_oid
        self._filter = filter
        self._page_size = page_size

    def _execute(self):
        try:
            map = self.actor().get_object(self.map_oid)
        except (flow.MissingChildError, flow.MissingRelationError):
            raise
        else:
            try:
                return map.rows(filter=self._filter, page_size=self._page_size)
            except TypeError:
                pass
            return map.rows()


class UsersRoot(Root):
    users = flow.Child(Users)

    def __init__(self, value_store):
        super(UsersRoot, self).__init__(value_store)
        self._session = None

    def current_user(self):
        return self.users.current_user

    def find_user(self, login="", email="", full_name=""):
        """
        :param login:
        :param email:
        :param full_name:
        :rtype: User
        """
        if login:
            try:
                return self.users.get_mapped(login.replace(".", "_"))
            except flow.MappedNameError:
                pass
        for user in self.users.mapped_items():
            if email and email == user.get_email():
                return user
            if full_name and full_name == user.get_full_name():
                return user
        return None

    def add_user(self, username):
        self.users.add(username)

    def remove_user(self, username):
        self.users.remove(username)

    def user(self, user_name):
        return self.users.get_mapped(user_name)

    def get_users_list(self):
        return self.users.mapped_names()

    def set_session(self, session):
        self._session = session

    def session(self):
        return self._session

    def available_project_names(self):
        flow_actor = self._session.get_actor('Flow')
        return [name for name, info in flow_actor.get_projects_info()]

    def get_project(self, name):
        flow_actor = self._session.get_actor('Flow')
        return flow_actor.get_project_root(name).project()


class ChooseImageAction(flow.Action):
    _value = flow.Parent()
    _project = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        from qtpy import QtWidgets
        picture = self._value.get()
        filename = QtWidgets.QFileDialog.getOpenFileName(None, "Open Image", picture,
                                                         "Image Files (*.png *.jpg *.bmp)")
        if filename[0]:
            self._value.set(filename[0])


class ThumbnailValue(button_home.ThumbnailValue, flow.values.SessionValue):
    '''
    A Value with a preset action that generate a thumbnail resource
    identifier from a bunch of choices.
    '''
    choose_image = flow.Child(ChooseImageAction).ui(label="Choose File...")


class SessionProjectStatusChoiceValue(ProjectStatusChoiceValue):

    def __init__(self, parent, name):
        super(SessionProjectStatusChoiceValue, self).__init__(parent, name)
        self._value = None

    def set_default_value(self, value):
        super(SessionProjectStatusChoiceValue, self).set_default_value(value)
        self._value = value

    def set(self, value):
        self._value = value
        self._mng._on_value_changed()
        self.notify()

    def get(self):
        return self._value


class ProjectSettings(flow.Object):
    color = flow.SessionParam('').watched()
    thumbnail = flow.Param('', ThumbnailValue).watched()
    status = flow.Param('WIP', SessionProjectStatusChoiceValue).watched()

    def __init__(self, parent, name):
        super(ProjectSettings, self).__init__(parent, name)
        actor = self.root().flow_actor
        project_name = self.name()
        project = actor.get_project_info(project_name)
        self.status.set_default_value(project['status'])
        self.thumbnail.set_default_value(project['settings'].get('thumbnail', ''))
        self.color.set_default_value(project['settings'].get('color', ''))

    def child_value_changed(self, child_value):
        actor = self.root().flow_actor
        project_name = self.name()
        if child_value is self.status:
            actor.set_project_status(project_name, self.status.get())
        elif child_value is self.thumbnail:
            actor.set_project_setting(project_name, 'thumbnail', self.thumbnail.get())
        elif child_value is self.color:
            actor.set_project_setting(project_name, 'color', self.color.get())

    def as_dict(self):
        actor = self.root().flow_actor
        project_name = self.name()
        project = actor.get_project_info(project_name)
        return dict(
            thumbnail=project['settings'].get('thumbnail', ''),
            color=project['settings'].get('color', '')
        )


class ProjectsSettings(button_home.ProjectsSettings):

    @classmethod
    def mapped_type(cls):
        return ProjectSettings

    def _get_mapped_item_type(self, name):
        return ProjectSettings


class CreateBurrowProjectAction(CreateProjectAction):
    """
    Create a Burrow project according to some parameters
    It can also init Kitsu and Versa
    """
    _parent = flow.Parent()
    _action = flow.Parent(2)

    _post_action_message = flow.SessionParam("").ui(editor='label', wrap=True, editable=False, label='', tooltip='')

    project_type = flow.SessionParam('smks_studio.flow.burrow.project.BurrowProject').ui(
        editable=False,
        tooltip="The Project type, it define the workflow and the relations hierarchy"
    )
    projects_store = flow.SessionParam("M:/KABARET_PROJECTS").ui(
        tooltip="The root folder where projects are stored"
    )
    initialize_project = flow.BoolParam(True).ui(
        tooltip="Initialize the project, especially "
                "the folders and configure the versioning"
    )

    maya_version = flow.SessionParam("2022").ui(
        tooltip="Define the Maya version"
    )

    nuke_version = flow.SessionParam("13.2v1").ui(
        tooltip="Define the Nuke version"
    )

    width = flow.SessionParam("1920").ui(
        tooltip="Film resolution by default"
    )

    height = flow.SessionParam("1080").ui(
        tooltip="Film resolution by default"
    )

    frame_rate = flow.SessionParam("25").ui(
        tooltip="Film fps by default"
    )

    thumbnail = flow.Param('', ThumbnailValue).ui(
        tooltip="Define the thumbnail project path"
    )

    CANCEL, OK = "Cancel", "Create !"

    def __init__(self, parent, name):
        super().__init__(parent, name)
        self._thread = None

    def get_new_project(self):
        """
        :rtype: smks_studio.flow.burrow.project.BurrowProject
        """
        flow = self.root().flow_actor
        return flow.get_project_root(self.project_name.get()).project()

    def _init_process(self, project):
        # Initialize with the values given by the user
        logger = logging.getLogger("kabaret.smks_studio.project")
        logger.info("Initialize project\nprogress:35")
        # update_progress("kabaret.smks_studio.project", 35, "Initialize project\nprogress:35")
        project.store.set(self.projects_store.get())
        if self.initialize_project.get():
            project.initialize_project()
        env_maya = project.get_environment('Maya')
        env_maya.version.set(self.maya_version.get())
        env_nuke = project.get_environment('Nuke')
        env_nuke.version.set(self.nuke_version.get())
        project.get_settings().image.frame_rate.set(self.frame_rate.get())
        project.get_settings().image.width.set(self.width.get())
        project.get_settings().image.height.set(self.height.get())
        project.admin.home_settings.thumbnail.set(self.thumbnail.get())
        project.unit_test()
        logger.info("End of initialization\nprogress:100")
        # Define the user as project user
        try:
            project_name = project.name()
            current_user = self.root().flow_actor.current_user().info()
            self.root().flow_actor.assign_user_project(current_user['name'], project_name)

            project_setting = self._action.Home.projects_settings.get_project_settings(project_name)
            project_setting.thumbnail.set(self.thumbnail.get())
        except AttributeError:
            import traceback
            traceback.print_exc()
            return False

    def get_buttons(self):
        self.message.set("Create a new Project of type \"Burrow\"")
        self._post_action_message.set("")
        return [self.CANCEL, self.OK]

    def _check_name(self, name):
        """
        Check a map item name and raise an error if it's not valid

        Kabaret Map expect a name which can be a variable name because
        of historical code, we were able to do this `my_map.an_item`

        :param name:
        :raises ValueError: raise an exception if name is not valid
        """
        if not name:
            raise ValueError("Name is empty")
        # Check if name starts with digit
        if 48 <= ord(name[0]) <= 57:  # digit
            raise ValueError(f"Name '{name}' invalid. Name cannot start with a number")
        for c in name:
            code = ord(c)

            if 48 <= code <= 57:  # digit
                continue
            if 65 <= code <= 90:  # upper alpha
                continue
            if code == 95:  # underscore
                continue
            if 97 <= code <= 122:  # lower alpha
                continue

            raise ValueError(f"Cannot add name '{name}' due to '{c}'")

    def run(self, button):
        from smks_studio.utils.html_parse import error_message

        if button == self.CANCEL:
            return

        # Check for names first
        try:
            self._check_name(self.project_name.get())
        except ValueError as e:
            self._post_action_message.set(error_message(str(e)))
            return self.get_result(close=False)

        logger = logging.getLogger("kabaret.smks_studio.project")
        flow_actor = self.root().flow_actor
        flow_actor.create_project(
            self.project_name.get(),
            self.project_type.get()
        )
        logger.info("Creation project\nprogress:15")

        self._projects.touch()
        project = self.get_new_project()
        self._thread = threading.Thread(target=self._init_process, args=[project])
        self._thread.start()

    # wait for thread
    def wait_for_fred(self):
        if self._thread:
            self._thread.join()
            self._thread = None


class SmksProjectMap(ProjectsMap):
    """
    Override of kabaret ProjectsMap to add CreateBurrowProjectAction and to make
    some Map method work
    """
    create_burrow_project = flow.Child(CreateBurrowProjectAction).ui(group='Admin')
    create_project = flow.Child(CreateProjectAction).ui(group='Admin', hidden=True)

    def mapped_names(self, page_num=0, page_size=None):
        names = []
        projects_info = self.root().flow_actor.get_projects_info()
        for name, infos in projects_info:
            names.append(name)
        return names

    def get_mapped(self, project_name):
        actor = self.root().flow_actor
        return actor.get_project_root(project_name).project()
    
    def add(self, name, object_type=None):
        """
        Override of Map.add() to check the name of the new item and reformat
        automatically if possible
        :param name: new item name
        :param type object_type: type of the new item
        :return: the new item
        :rtype: flow.Object
        """
        name = name.replace(".", "_").replace(" ", "_")
        self._check_name(name)
        return super().add(name)

    @classmethod
    def _check_name(cls, name):
        """

        Check a map item name and raise an error if it's not valid

        Kabaret Map expect a name which can be a variable name because
        of historical code, we were able to do this `my_map.an_item`
        raise an exception ValueError if name is not valid
        Args:
            name(str): name to check
        """
        if not name:
            raise ValueError("Name is empty")
        # Check if name starts with digit
        if 48 <= ord(name[0]) <= 57:  # digit
            raise ValueError(f"Name '{name}' invalid. Name cannot start with a number")
        for c in name:
            code = ord(c)

            if 48 <= code <= 57:  # digit
                continue
            if 65 <= code <= 90:  # upper alpha
                continue
            if code == 95:  # underscore
                continue
            if 97 <= code <= 122:  # lower alpha
                continue

            raise ValueError(f"Cannot add name '{name}' due to '{c}'")


class AddUserAction(flow.Action):
    _users = flow.Parent()

    username = flow.Param("toto")

    CANCEL, OK = 'Cancel', "Add"

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return
        flow_actor = self.root().flow_actor
        flow_actor.add_user(self.username.get())
        self._users.touch()


class UsersMap(flow.Map):
    ICON = 'asset_family'

    add_user = flow.Child(AddUserAction).ui(group='Admin')

    def __init__(self, parent, name):
        super(UsersMap, self).__init__(parent, name)

    def columns(self):
        return ["Name", "id"]

    def mapped_items(self, page_num=0, page_size=None):
        rows = []
        users = self.root().flow_actor.get_users_info()
        for oid, info in sorted(users, key=lambda x: x[1]['name'].lower()):
            rows.append(oid.rsplit('/', 1)[-1])
        return [self.root().flow_actor.get_user(r) for r in rows]

    def get_mapped(self, name):
        return self.root().flow_actor.get_user(name)

    def rows(self):
        rows = []
        users = self.root().flow_actor.get_users_info()
        for oid, info in sorted(users, key=lambda x: x[1]['name'].lower()):
            style = dict(icon=info['picture'])
            rows.append((
                oid,
                dict(
                    Name=info['name'],
                    id=oid.rsplit('/', 1)[-1],
                    _style=style,
                    _type=info['type'],
                )
            ))
        return rows

    def _fill_ui(self, ui):
        from smks_studio.gui.map_browser_widget import MapBrowserPage
        current_user = self.root().flow_actor.current_user()
        ui['editable'] = current_user.is_manager()
        ui['custom_page'] = MapBrowserPage.__module__ + '.' + MapBrowserPage.__name__


class GoToCurrentUser(flow.Action):
    _project = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        current_user = self.root().flow_actor.current_user()
        return self.get_result(goto=current_user.oid())


class SwitchDisplayAction(flow.Action):
    ICON = ("icons.gui", "home-outline")
    _home = flow.Parent()

    def allow_context(self, context):
        from smks_kabaret.flow.user import UserType

        current_user = self.root().flow_actor.current_user()
        return current_user.type.get_level() >= UserType.get_level_of(
            UserType.PROD)

    def needs_dialog(self):
        return False

    def run(self, button):
        self._home.use_custom_page.set(not self._home.use_custom_page.get())
        return self.get_result(goto=self._home.oid())


class GoToUsersAction(flow.Action):
    ICON = ('icons.gui', 'group-profile-users')

    _home = flow.Parent()

    def allow_context(self, context):
        from smks_kabaret.flow.user import UserType

        current_user = self.root().flow_actor.current_user()
        return UserType.get_level_of(current_user.type.get()) >= UserType.get_level_of(
            UserType.PROD)

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self._home.users.oid())


class SmksHome(flow.Object):
    """
    The really first page displayed when using SmksFlow actor in a
    kabaret session
    """

    back = flow.Child(flow.Action).ui(hidden=True)
    switch_display = flow.Child(SwitchDisplayAction)
    create_burrow_project = flow.Child(CreateBurrowProjectAction) \
        .ui(label="Create Project")  # type: CreateBurrowProjectAction
    # progress_bar = flow.Child(SmksProgressBar())
    go_to_users = flow.Child(GoToUsersAction).ui(label="Users")
    go_to_workspace = flow.Child(GoToCurrentUser)

    welcome = flow.Label("<h3>Welcome in Kabaret %s !</h3>" % getpass.getuser().lower())
    projects = flow.Child(SmksProjectMap).ui(expanded=True)  # type: SmksProjectMap
    home_settings = flow.Child(HomeSettings)
    projects_settings = flow.Child(ProjectsSettings).ui(hidden=True)
    users = flow.Child(UsersMap).ui(expanded=True)

    use_custom_page = flow.BoolParam(True).ui(hidden=True)

    def get_projects_map(self):
        return self.projects

    def _fill_ui(self, ui):
        from smks_studio.gui.smks_home_widget import SmksButtonHomePage
        from smks_kabaret.flow.user import UserType

        current_user = self.root().flow_actor.current_user()
        ui['editable'] = UserType.get_level_of(current_user.type.get()) >= UserType.get_level_of(UserType.LEAD_ARTIST)
        if self.use_custom_page.get():
            ui['custom_page'] = SmksButtonHomePage.__module__ + '.' + SmksButtonHomePage.__name__


class SmksHomeRoot(AbstractHomeRoot):
    """
    Supamonks root used in SmksFlow to have a SmksHome as first page.
    see AbstractHomeRoot and kabaret.app.actors.flow.actor.Flow to learn more
    """
    Home = flow.Child(SmksHome)  # type: SmksHome


class FlowSettings(flow.Object):
    """
    Cross-projects settings, when fetching settings with FlowSettings.as_dict,
    you can find:
     * project_folder_template: path of the project folder template we can be used
     to initialize a project
    """

    _maya_licenses = flow.HashParam()
    _licenses_sheet_last_update = flow.Param(0)

    project_folder_template = flow.Param(r"L:\[KABARET_PROJECT_TEMPLATE]")

    def __init__(self, parent, name):
        super(FlowSettings, self).__init__(parent, name)

    def as_dict(self):
        return dict(
            project_folder_template=self.project_folder_template.get()
        )

    def refresh_licenses_credentials(self):
        """
        Read the configured csv to update maya credentials list stored
        in FlowSettings._maya_licenses
        """
        import time
        import logging
        import csv

        from smks_studio.utils.file import file_modification_date
        logging.getLogger("kabaret.smks_studio.actors").debug("refresh_licenses_credentials() is deprecated")

    def get_maya_license_info(self):
        """
        get the current session credential for Maya
        """
        return ""


class SettingsRoot(Root):
    settings = flow.Child(FlowSettings)  # type: FlowSettings

    def _fill_ui(self, ui):
        from smks_studio.gui.smks_home_widget import SmksButtonHomePage
        from smks_kabaret.flow.user import UserType

        current_user = self.root().flow_actor.current_user()
        ui['editable'] = current_user.type.get() >= UserType.get_level_of(UserType.LEAD_ARTIST)
        if self.use_custom_page:
            ui['custom_page'] = SmksButtonHomePage.__module__ + '.' + SmksButtonHomePage.__name__


@ClusterCmds.cmd
class Supa_Connect_From_Env(Cmd):
    '''
    Will connect using the env var values.
    '''

    def _decode(self):
        pass

    def _execute(self):
        actor = self.actor()
        actor.log('Connecting From Env...')
        try:
            host = os.environ["KABARET_HOST"]
            port = os.environ["KABARET_PORT"]
            cluster_name = os.environ["KABARET_CLUSTER_NAME"]
            db_index = os.environ["KABARET_DB"]
            username = os.environ.get("KABARET_USERNAME")
            password = os.environ.get("KABARET_PASS")

        except (KeyError, ValueError) as err:
            raise Exception(
                'Could not auto_connect the session (env value error): %s' % (err,))
        else:
            actor.log(" => Env Connection: {} port: {}, index: {}, username: {}, password: {}".format(
                host, port, db_index, username, password
            ))

        actor.host = host
        actor.port = port
        actor.db_index = db_index
        actor.username = username
        actor.password = password

        # NOTE: decode_responses is needed with python 3 who wont accept bytes as string.
        actor.set_db(
            redis.StrictRedis(
                host=host,
                port=port,
                db=db_index,
                username=username,
                password=password,
                decode_responses=True,
            ),
            cluster_name
        )

@ClusterCmds.cmd
class SmksConnect(Connect):

    def _decode(self, host, port, cluster_name, db_index, username=None, password=None):
        super()._decode(host, port, cluster_name, db_index, password)
        self.username = username or ""

    def _execute(self):
        actor = self.actor()
        actor.log('Connecting to %s port:%r, index:%r' %
                  (self.host, self.port, self.db_index))

        actor.host = self.host
        actor.port = self.port
        actor.db_index = self.db_index
        actor.username = self.username or ""
        actor.password = self.password or ""

        # We add those to environment so that subprocesses' session can use connect_from_env():
        os.environ.update(dict(
            KABARET_HOST=self.host,
            KABARET_PORT=self.port,
            KABARET_CLUSTER_NAME=self.cluster_name,
            KABARET_DB=self.db_index,
            KABARET_USERNAME=self.username or "",
            KABARET_PASS=self.password or "",
        ))
        # NOTE: decode_responses is needed with python 3 who wont accept bytes as string.
        actor.set_db(
            redis.StrictRedis(
                host=self.host,
                port=self.port,
                db=self.db_index,
                username=self.username,
                password=self.password,
                decode_responses=True,
            ),
            self.cluster_name
        )


class SmksFlow(Flow):
    """
    Override of Flow actor. This object is a controller which give essential information
    to display flow objects, especially through kabaret commands  (see SmksCmds).
    It also overrides Root object to change a custom home page and add some other
    roots objects to store cross-projects data like users and settings
    """

    def __init__(self, session):
        super(SmksFlow, self).__init__(session, SmksHomeRoot)
        self.actor_name = Flow.__name__
        self._session._register_actor(self)
        self.users_root = None
        self.settings_root = None  # type: SettingsRoot|None

    def _create_cmds(self):
        return SmksFlowCmds(self)

    def on_session_connected(self):
        from smks_studio.resources import flow as _ # Import resources, Do not remove
        from smks_studio.resources import status as _

        super(SmksFlow, self).on_session_connected()
        self.users_root = UsersRoot(self.create_project_value_store('_Users_'))
        self.settings_root = SettingsRoot(self.create_project_value_store('_Settings_'))
        self.users_root.set_session(self.session())
        self.users_root.add_object_touched_handler(self._on_object_touched)

    def get_project_info(self, project_name):
        project_type = self._project_list_value_store.hash_get_key(
            'ProjectsType', project_name
        )
        project_status = self._project_list_value_store.hash_get_key(
            'ProjectsStatus', project_name
        )
        project_settings = dict()
        if self._project_list_value_store.hash_has_key('ProjectSettings', project_name):
            project_settings = self._project_list_value_store.hash_get_key(
                'ProjectSettings', project_name
            )
        ret = dict(
            type=project_type,
            status=project_status,
            settings=project_settings
        )
        return ret

    def get_projects_info(self):
        ret = super(SmksFlow, self).get_projects_info()
        project_settings = self._project_list_value_store.get_hash_as_dict(
            'ProjectsSettings'
        )
        new_ret = []
        for project_name, info in ret:
            info['settings'] = project_settings.get(project_name, dict())
            new_ret.append((
                project_name,
                info
            ))
        return new_ret

    def get_project_settings(self, project_name):
        if self._project_list_value_store.hash_has_key('ProjectSettings', project_name):
            return self._project_list_value_store.hash_get_key(
                'ProjectSettings', project_name
            )
        return dict()

    def set_project_setting(self, project_name, setting_key, setting_value):
        settings = dict()
        if self._project_list_value_store.hash_has_key('ProjectSettings', project_name):
            settings = self._project_list_value_store.hash_get_key(
                'ProjectSettings', project_name
            )
        settings[setting_key] = setting_value
        return self._project_list_value_store.set_hash_key(
            'ProjectSettings', project_name, settings
        )

    def set_project_settings(self, project_name, settings):
        self._project_list_value_store.set_hash_key(
            'ProjectSettings', project_name, settings
        )

    def update_project_settings(self, project_name, settings):
        current_settings = dict()
        if self._project_list_value_store.hash_has_key('ProjectSettings', project_name):
            current_settings = self._project_list_value_store.hash_get_key(
                'ProjectSettings', project_name
            )
        current_settings.update(settings)
        return self._project_list_value_store.set_hash_key(
            'ProjectSettings', project_name, current_settings
        )

    def remove_project(self, project_name, clean_db=False):
        """
        remove the project from projects list from the redis database
        """
        if not self.has_project(project_name):
            raise ValueError("There is no project named \"%r\"" % project_name)

        if clean_db:
            project = self.get_project_root(project_name, reload_first=False).project()
            try:
                project._destroy()
            except AttributeError:
                import traceback
                traceback.print_exc()

        self._project_list_value_store.del_hash_key(
            'ProjectsType', project_name
        )
        self._project_list_value_store.del_hash_key(
            'ProjectsStatus', project_name
        )

    def get_settings(self):
        """
        Get cross-projects settings object
        :rtype: FlowSettings
        """
        return self.settings_root.settings

    def get_settings_dict(self):
        """
        Get cross-projects settings dict
        :rtype: dict
        """
        return self.settings_root.settings.as_dict()

    def get_users_info(self):
        users = self.users_root.users.mapped_items()
        ret = []
        for user in users:
            ret.append((
                user.oid(),
                dict(
                    name=user.get_full_name(),
                    picture=user.picture(),
                    type=user.type.get(),
                )
            ))
        return ret

    def get_user(self, user_name):
        return self.users_root.user(user_name)

    def assign_user_project(self, user_name, project_name):
        user = self.users_root.user(user_name)
        user.add_project(project_name)

    def get_user_projects(self):
        user = self.users_root.current_user()
        projects_info = super(SmksFlow, self).get_projects_info()
        user_projects = user.projects_list()
        return [project_info for project_info in projects_info if project_info[0] in user_projects]

    def add_user(self, username):
        self.users_root.add_user(username)

    def remove_user(self, username):
        self.users_root.remove_user(username)

    def current_user(self):
        return None if self.users_root is None else self.users_root.current_user()

    def find_user(self, *args, **kwargs):
        return self.users_root.find_user(*args, **kwargs)

    def get_object(self, oid):
        """
        Override for getting objects from UserRoot and SettingsRoot in addition
        to classic HomeRoot
        """
        if oid and oid.startswith(self.users_root.users.oid()):
            try:
                return self.users_root._mng.get_object(oid)
            except (flow.MissingChildError, flow.MissingRelationError):
                raise
        if oid and oid.startswith(self.settings_root.settings.oid()):
            try:
                return self.settings_root._mng.get_object(oid)
            except (flow.MissingChildError, flow.MissingRelationError):
                raise
        return super(SmksFlow, self).get_object(oid)

    def set_project_status(self, project_name, status):
        result = super(SmksFlow, self).set_project_status(project_name, status)
        if status.lower() not in ("done", "archived"):
            return result
        project = self.get_project_root(project_name).project()
        users = []
        for reference in project._mng.refs():
            try:
                source_object = self.get_object(reference)
            except (flow.MappedNameError, flow.MissingChildError):
                pass
            else:
                user = source_object._mng.parent._mng.parent
                if isinstance(user, User):
                    users.append(user)
        for user in users:
            user.working_projects.remove_project(project_name)
        return result

    def reload_project(self, project_name):
        from smks_studio.utils.python import rreload
        from smks_studio.flow import common
        rreload(common)

        if project_name in self.project_roots:
            project_module = self.project_roots[project_name].project().__module__
            self.flush_projects()
            rreload(project_module)
        self.get_project_root(project_name, reload_first=False)

    def init_memory_store(self):
        """
        Used especially for test, rather than Cluster using Redis, it instanciate
        MemoryValueStore for storing data
        """
        from kabaret.flow import MemoryValueStore

        self._home_root = SmksHomeRoot(MemoryValueStore())
        self._home_root.set_flow_actor(self)
        self._project_list_value_store = MemoryValueStore()
        self.users_root = UsersRoot(MemoryValueStore())
        self.settings_root = SettingsRoot(MemoryValueStore())

        self._project_list_value_store.set_hash_key(
            'ProjectsSettings', "0", ""
        )

    def get_project_root(self, project_name, reload_first=False):
        import traceback

        try:
            return self.project_roots[project_name]
        except Exception:
            pass
        project_type_name = self.get_project_qualified_type_name(project_name)
        try:
            ProjectType = import_object(project_type_name, reload_modules=reload_first,
                                        clear_linecache=reload_first)
        except Exception as err:
            message = 'Could not create project %r: ' \
                      'unable to load the project class %r: %s' % (
                          project_name,
                          project_type_name,
                          err
                      )
            self._session.log_error(traceback.format_exc())
            self._session.log_error(
                message
            )
            raise

        try:
            value_store = self.create_project_value_store(project_name)
        except Exception as e:
            logging.warning("Cannot store data into Database: {}".format(e))
            value_store = MemoryValueStore()

        root = ProjectRoot(value_store)
        root._project = None
        self.project_roots[project_name] = root
        root._set_session(self.session())
        project = ProjectType(root, project_name)
        root._set_project(project)

        if not isinstance(value_store, MemoryValueStore):
            root.add_object_touched_handler(self._on_object_touched)

        return root


class MessageHandlerActor(Actor):

    def __init__(self, session):
        try:
            from qtpy.QtCore import QCoreApplication
            from smks_kabaret.app.ui.sound import JobStatusSoundPlayer
        except ImportError:
            QCoreApplication = None
            JobStatusSoundPlayer = None

        super(MessageHandlerActor, self).__init__(session)
        self.touch_unsubscribe = None
        self.logger = logging.getLogger('kabaret.smks_studio.messenger')
        self.is_sound_muted = False
        self.sound_volume = 25

        # Initialize QMediaPlayer when kabaret starts, to avoid lag when first sound is played

        if JobStatusSoundPlayer:
            startup_sound = JobStatusSoundPlayer(
                parent=QCoreApplication.instance()
            )
            startup_sound.initialize_sound()

    def _create_cmds(self):
        pass

    def _on_message(self, packet):
        import json
        import getpass

        try:
            from qtpy.QtCore import QCoreApplication
            from smks_kabaret.app.ui.sound import JobStatusSoundPlayer
        except ImportError:
            QCoreApplication = None
            JobStatusSoundPlayer = None

        data = json.loads(packet['data'])
        if 'user' not in data:
            self.logger.debug("Cannot handle data %r" % data)
            return

        origin_pid = data.get("origin_pid", 0)
        if origin_pid and "python" not in sys.executable:
            # handle message in DCC only if this is the original process
            if origin_pid != os.getpid():  # or not pid_exists(origin_pid)
                return

        user = data['user']

        namespace = data.get('namespace')
        if namespace:
            logger = logging.getLogger(namespace)
        else:
            logger = logging.getLogger('kabaret.smks_studio.messenger')

        details = data.get('details', "")

        log = logger.info
        current_user = self.session().cmds.Flow.current_user()

        # Logs
        if data.get('type', 'info').lower() == 'error':
            log = logger.critical

        elif data.get('type', 'info').startswith('warn'):
            log = logger.warning

        for destination_user in user.split(';'):
            if current_user and ':' in destination_user:
                key, value = destination_user.split(':', 1)
                if current_user.get(key) == value:
                    log(data['content'], extra=dict(details=details))
            elif destination_user == '*' or current_user["account_name"] == destination_user:
                log(data['content'], extra=dict(details=details))

    def mute_sound(self):
        self.is_sound_muted = True

    def unmute_sound(self):
        self.is_sound_muted = False

    def get_is_sound_muted(self):
        return self.is_sound_muted

    def get_volume(self):
        return self.sound_volume

    def set_volume(self, volume):
        self.sound_volume = volume

    def set_mute_value(self, bool_value):
        self.is_sound_muted = bool_value

    def on_session_connected(self):
        self.log('Subcribing to flow_touched messages.')
        self.touch_unsubscribe = self.session().channels_subscribe(
            message=self._on_message
        )

    def die(self):
        if self.touch_unsubscribe is not None:
            self.touch_unsubscribe()


class JobHandlerActor(Actor):

    """
    Actor handling jobs
    """
    def __init__(self, session):

        try:
            from qtpy.QtCore import QCoreApplication
            from smks_kabaret.app.ui.sound import JobStatusSoundPlayer
        except ImportError:
            QCoreApplication = None
            JobStatusSoundPlayer = None

        super(JobHandlerActor, self).__init__(session)
        self.touch_unsubscribe = None
        self.logger = logging.getLogger('kabaret.smks_studio.messenger')
        self.is_sound_muted = False
        self.sound_volume = 25

        # Initialize QMediaPlayer when kabaret starts, to avoid lag when first sound is played

        if JobStatusSoundPlayer:
            startup_sound = JobStatusSoundPlayer(
                parent=QCoreApplication.instance()
            )
            startup_sound.initialize_sound()

    def _create_cmds(self):
        pass

    def _on_job_finished(self, packet):
        import json
        try:
            from qtpy.QtCore import QCoreApplication
            from smks_kabaret.app.ui.sound import JobStatusSoundPlayer
        except ImportError:
            QCoreApplication = None
            JobStatusSoundPlayer = None
        main_window = self.session().main_window_manager
        data = json.loads(packet["data"])
        if "user" not in data:
            self.logger.debug("Cannot handle data %r" % data)
            return

        origin_pid = data.get("origin_pid", 0)
        if origin_pid and "python" not in sys.executable:
            # handle message in DCC only if this is the original process
            if origin_pid != os.getpid():  # or not pid_exists(origin_pid)
                return

        user = data["user"]
        namespace = data.get("namespace")
        if namespace:
            logger = logging.getLogger(namespace)
        else:
            logger = logging.getLogger("kabaret.smks_studio.messenger")

        current_user = self.session().cmds.Flow.current_user()

        # Logs
        if data.get("type", "info").lower() == "error":
            log = logger.critical

        elif data.get("type", "info").startswith("warn"):
            log = logger.warning

        # Sound
        # TODO: should be a logging handler ?

        origin_user = data.get("user").lower()

        run_sound = (
            JobStatusSoundPlayer
            and origin_user == current_user["account_name"]
            and "python" in sys.executable
            and not self.get_is_sound_muted()
        )
        if run_sound:
            media = JobStatusSoundPlayer(
                parent=QCoreApplication.instance(), toolbar=self.session().tool_bar
            )
            if data.get("type", "info").lower() == "error":
                media.play_error()

            elif data.get("type", "info").startswith("warn"):
                media.play_warning()

            elif "DONE" in data.get("message"):
                media.play_valid()

        for destination_user in user.split(';'):
            if current_user and ':' in destination_user:
                key, value = destination_user.split(':', 1)
                if current_user.get(key) == value:
                    main_window.display_job(data)
            elif destination_user == '*' or current_user["account_name"] == destination_user:
                main_window.display_job(data)

    def mute_sound(self):
        self.is_sound_muted = True

    def unmute_sound(self):
        self.is_sound_muted = False

    def get_is_sound_muted(self):
        return self.is_sound_muted

    def get_volume(self):
        return self.sound_volume

    def set_volume(self, volume):
        self.sound_volume = volume

    def set_mute_value(self, bool_value):
        self.is_sound_muted = bool_value

    def on_session_connected(self):
        self.log('Subcribing to jobs messages.')
        self.touch_unsubscribe = self.session().channels_subscribe(
            job=self._on_job_finished
        )

    def die(self):
        if self.touch_unsubscribe is not None:
            self.touch_unsubscribe()
