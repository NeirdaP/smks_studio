import sys
import os
import getpass
import logging
from logging.handlers import SMTPHandler

from six import text_type as unicode

from qtpy import QtWidgets, QtCore

from kabaret import flow
from kabaret.flow.object import Root

from kabaret.app.actors.flow.generic_home_flow import Home, AbstractHomeRoot, \
    ProjectsMap, CreateProjectAction, ProjectStatusChoiceValue
from kabaret.app.actors.flow.actor import Flow, FlowCmds, Cmd, Actor
from kabaret.app.ui.gui.widgets.main_window import MainWindowManager, DockWidget
from kabaret.app.ui.gui.styles import StylesManager
from kabaret.app.ui import gui
from kabaret.app import resources

from kabaret.flow_button_pages import button_home

from .style import SmksStyle
from .subtitlebar import CustomTitleBar
from .toolbar import SmksSessionToolBar


from smks_studio.resources import gui as _  # register our icons.gui resourses
from smks_studio.resources import flow as _  # register our icons.flow resourses
from smks_studio.resources import font as _  # register our icons.flow resourses

try:
    from kabaret.script_view import ScriptView
except ImportError:
    script_view = None
else:
    script_view = ScriptView


try:
    from browser_view.view import BrowserView
except ImportError:
    browser_view = None
else:
    browser_view = BrowserView


try:
    from kabaret.ingrid import ingrid_view
except ImportError:
    got_ingrid = False
else:
    got_ingrid = True


class CustomWindowManager(MainWindowManager):

    def __init__(self, session, main_window, embed_mode=False):
        super(CustomWindowManager, self).__init__(session, main_window, embed_mode)
        self._tbs = []

    def create_docked_view_dock(self, view, hidden=False, area=None):
        dock = super(CustomWindowManager, self).create_docked_view_dock(view, hidden, area)
        self._tbs.append(CustomTitleBar(self, dock, view))
        view.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        dock.setFeatures(dock.features() | dock.DockWidgetFloatable)
        return dock


class SmksFlowCmds(FlowCmds):
    pass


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
        return {
            'name': user.name(),
            'is_admin': user.is_admin()
        }


@SmksFlowCmds.cmd
class Run_Action(Cmd):
    '''
    Runs the action 'oid' with button 'button'.
    '''

    def _decode(self, oid, button):
        self.oid = oid
        self.button = button

    def _execute(self):
        o = self.actor().get_object(self.oid)
        try:
            return o.run(self.button)
        except Exception as e:
            import traceback
            import logging
            import sys

            exc_type, exc_value, exc_traceback = sys.exc_info()
            d = {'traceback': ''.join(traceback.format_exception(exc_type, exc_value, exc_traceback))}
            logging.getLogger('kabaret.smks_studio').error("Error when running %s:\n%s - %s" %
                                                           (self.oid, e.__class__.__name__, unicode(e)),
                                                           extra=d)


class UserType(flow.values.ChoiceValue):
    _user = flow.Parent()

    ARTIST, PROD, TECH, SUP, OTHER = 'Artist', 'Prod', 'Tech', 'Sup', 'Other'
    CHOICES = [ARTIST, PROD, TECH, SUP, OTHER]

    @classmethod
    def default(cls):
        return cls.CHOICES[0]

    def _fill_ui(self, ui):
        current_user = self.root().session().cmds.Flow.current_user()
        ui['editable'] = current_user['is_admin'] or not self._user.is_admin()


class AddProjectConnectAction(flow.ConnectAction):
    _projects = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = [o for o in objects
                            if isinstance(o, (flow.Object.ref_type(), flow.Object)) and not o.oid().startswith(self._projects.oid())]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s to %s' % (', '.join(labels), self._projects._parent.name())

    def run(self, objects, urls):
        for o in objects:
            project = None
            if not o.oid().startswith(self._projects.oid()):
                if isinstance(o, flow.Object.ref_type()) or isinstance(o, flow.Object):
                    project = o
                if project:
                    self._projects.add_project(project)
        self._projects.touch()


class RemoveProjectConnectAction(flow.ConnectAction):
    _projects = flow.Parent()

    def accept_label(self, objects, urls):
        removable_objects = [o for o in objects if isinstance(o, flow.Object) and self._projects.has_project(o)]
        if not removable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in removable_objects]
        return 'Remove %s from %s' % (', '.join(labels), self._projects._parent.name())

    def run(self, objects, urls):
        for o in objects:
            if isinstance(o, flow.Object) and self._projects.has_project(o):
                self._projects.remove_project(o)
        self._projects.touch()


class ProjectChoices(flow.values.MultiChoiceValue):

    _parent_task = flow.Parent(5)

    def __init__(self, name, parent):
        super(ProjectChoices, self).__init__(name, parent)
        self.projects = []

    def choices(self):
        if not self.projects:
            self.projects = self._parent_task.available_project_names()
        return self.projects

    def get_projects(self):
        return [self._parent_task.get_project(project_name) for project_name in self.get()]


class AddProjectsProject(flow.Action):

    _projects = flow.Parent()

    CANCEL, OK = "Cancel", "Add"

    new_projects = flow.Param([], ProjectChoices)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if self.new_projects.choices():
            self.message.set("Add a project:")
            return [self.CANCEL, self.OK]
        else:
            self.message.set("There is no project to add")
            return [self.CANCEL]

    def run(self, button):
        if button == self.OK:
            if self.new_projects.get():
                self._projects.add_projects(self.new_projects.get_projects())
                self._projects.touch()
            else:
                self.message.set("<font color='red'>Please choose a project</font>")
                self.get_result(close=False)
        return self.get_result()


class RemoveRefAction(flow.Action):

    _ref = flow.Parent()
    _map = flow.Parent(2)

    def allow_context(self, context):
        return isinstance(self._map, flow.Map)

    def needs_dialog(self):
        return False

    def run(self, button):
        _map = self._map
        _map.remove_ref(self._ref.get())
        _map.touch()


class GoToAction(flow.Action):
    _ref = flow.Parent()

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self._ref.get().oid())


class CrossProjectRef(flow.values.Ref):

    remove = flow.Child(RemoveRefAction)
    go_to = flow.Child(GoToAction)

    def _assert_source_compatible(self, object):
        pass

    def _validate_source_object(self, source_object):
        import inspect
        if not self.SOURCE_TYPE:
            return source_object
        if self.SOURCE_TYPE.__name__ in [_class.__name__ for _class in inspect.getmro(source_object.__class__)]:
            return source_object
        raise flow.values.RefSourceTypeError(
            'This is not a %s' % (self.SOURCE_TYPE.__name__,))

    def set(self, new_source_object):
        source_object = self.get()
        if source_object:
            source_object._mng.remove_ref(self)
        super(flow.values.Ref, self).set(None)
        super(CrossProjectRef, self).set(new_source_object)

    def set_oid(self, oid):
        source_object = self.get()
        if source_object:
            source_object._mng.remove_ref(self)
        super(flow.values.Ref, self).set(None)
        super(flow.values.Ref, self).set(oid)

    def get(self):
        if self.source_object is None:
            source_oid = self.get_source_oid()
            if source_oid is None:
                return None
            self.source_object = self.root().session().get_actor('Flow').get_object(source_oid)
        return self.source_object


class WorkingProjects(flow.Map):
    _parent = flow.Parent()
    assign_project = flow.Child(AddProjectsProject)

    PERMANENT_PROJECTS = ['SupaLab', 'SupaPractice']

    _add_project = flow.Child(AddProjectConnectAction)
    _remove_project = flow.Child(RemoveProjectConnectAction)

    def __init__(self, parent, name):
        super(WorkingProjects, self).__init__(parent, name)
        flow = self.root().session().get_actor('Flow')
        projects_info = dict(flow.get_projects_info())
        for project_name in self.PERMANENT_PROJECTS:
            if project_name in projects_info and not self.has_mapped_name(project_name):
                project_ref = self.add(project_name)
                project_ref.set(flow.get_object('/'+project_name))

    @classmethod
    def mapped_type(cls):
        return CrossProjectRef

    @classmethod
    def ref_target_type(cls):
        return flow.Object

    def key_from_object(self, flow_object):
        import hashlib
        m = hashlib.sha1()
        m.update(flow_object.oid().replace('/', ''))
        return 'K' + m.hexdigest()[:16]

    # def row(self, item):
    #     _oid, row = super(WorkingProjects, self).row(item)
    #     return item.get().oid(), row

    def add(self, name, type=None):
        if not type:
            type = self.mapped_type()
        ref = super(WorkingProjects, self).add(name, type)
        ref.set_oid(None)
        return ref

    def add_ref(self, flow_object):
        if not isinstance(flow_object, self.ref_target_type()):
            raise RuntimeError("Cannot add %s to %s. Type does not correspond" % (flow_object.name(), self.name()))
        entry_name = self.key_from_object(flow_object)
        ref = self.add(entry_name, flow.values.Ref)
        ref.set(flow_object)

    def remove_ref(self, flow_object):
        self.remove(flow_object.name())

    def add_project(self, project):
        if isinstance(project, flow.Object.ref_type()):
            project = project.get()
        elif isinstance(project, flow.Object):
            project = project
        project_ref = self.add(project.name())
        project_ref.set(project)

    def add_projects(self, projects):
        for project in projects:
            self.add_project(project)

    def remove_project(self, project):
        if isinstance(project, flow.Object.ref_type()):
            project = project.get().name()
        elif isinstance(project, flow.Object):
            project = project.name()
        project_ref = self.get_mapped(project)
        project_ref.set(None)
        self.remove(project)

    def has_project(self, project):
        if isinstance(project, flow.Object.ref_type()):
            project = project.get().name()
        elif isinstance(project, flow.Object):
            project = project.name()
        for ref in self.mapped_items():
            if ref.get().name() == project:
                return True
        return False


class User(flow.Object):

    type = flow.Param(UserType.default(), UserType)
    working_projects = flow.Child(WorkingProjects)

    def projects_list(self):
        return [project.get().name() for project in self.working_projects.mapped_items()]

    def is_manager(self):
        return self.is_admin() or self.type.get() == UserType.PROD

    def is_admin(self):
        return self.type.get() in (UserType.TECH, UserType.SUP)


class Users(flow.Map):

    def __init__(self, parent, name):
        super(Users, self).__init__(parent, name)
        self.current_user = getpass.getuser()
        if not self.has_mapped_name(self.current_user):
            self.current_user = self.add(self.current_user)
        else:
            self.current_user = self.get_mapped(self.current_user)

    @classmethod
    def mapped_type(cls):
        return User


class UsersRoot(Root):
    users = flow.Child(Users)

    def __init__(self, value_store):
        super(UsersRoot, self).__init__(value_store)
        self._session = None

    def current_user(self):
        return self.users.current_user

    def add_user(self, username):
        self.users.add(username)

    def get_users_list(self):
        return self.users.mapped_names()

    def set_session(self, session):
        self._session = session

    def session(self):
        return self._session


class SmksFlow(Flow):

    def __init__(self, session, **kwargs):
        super(SmksFlow, self).__init__(session, **kwargs)
        self.actor_name = Flow.__name__
        self._session._register_actor(self)
        self.users_root = None

    def _create_cmds(self):
        return SmksFlowCmds(self)

    def on_session_connected(self):
        super(SmksFlow, self).on_session_connected()
        self.users_root = UsersRoot(self.create_project_value_store('_Users_'))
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

    def get_users_info(self):
        users = self.users_root.users.mapped_items()
        ret = []
        for user in users:
            ret.append((
                user.oid(),
                dict(
                    name=user.name(),
                    type=user.type.get(),
                )
            ))
        return ret

    def get_user_projects(self):
        user = self.users_root.current_user()
        projects_info = super(SmksFlow, self).get_projects_info()
        if user.is_admin():
            return projects_info
        user_projects = user.projects_list()
        return [project_info for project_info in projects_info if project_info[0] in user_projects]

    def add_user(self, username):
        self.users_root.add_user(username)

    def current_user(self):
        return self.users_root.current_user()

    def get_object(self, oid):
        if oid and oid.startswith(self.users_root.users.oid()):
            try:
                return self.users_root._mng.get_object(oid)
            except (flow.MissingChildError, flow.MissingRelationError):
                raise
        return super(SmksFlow, self).get_object(oid)

    def set_project_status(self, project_name, status):
        result = super(SmksFlow, self).set_project_status(project_name, status)
        if status .lower() not in ("done", "archived"):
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


class ChooseImageAction(flow.Action):

    _value = flow.Parent()
    _project = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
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


class CreateOrganProjectAction(CreateProjectAction):
    project_type = flow.Param('smks_studio.flow.organ.project.OrganProject').ui(editable=False)


class OrganProjectMap(ProjectsMap):
    create_organ_project = flow.Child(CreateOrganProjectAction)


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
        return ['Name']

    def rows(self):
        rows = []
        users = self.root().flow_actor.get_users_info()
        for oid, info in users:
            rows.append((
                oid,
                dict(
                    Name=info['name'],
                )
            ))
        return rows


class SmksHome(button_home.ButtonHome):
    welcome = flow.Label("<h3>Welcome in Kabaret %s !</h3>" % getpass.getuser())
    projects = flow.Child(OrganProjectMap)
    projects_settings = flow.Child(ProjectsSettings).ui(hidden=True)
    users = flow.Child(UsersMap)

    def _fill_ui(self, ui):
        from smks_studio.gui.smks_home_widget import SmksButtonHomePage
        current_user = self.root().flow_actor.current_user()
        ui['editable'] = current_user.is_manager()
        if self.use_custom_page:
            ui['custom_page'] = SmksButtonHomePage.__module__ + '.' + SmksButtonHomePage.__name__


class SmksHomeRoot(AbstractHomeRoot):
    Home = flow.Child(SmksHome)


class MessageBoxLogger(logging.Handler):

    def __init__(self, window_parent=None):
        from qtpy import QtWidgets
        super(MessageBoxLogger, self).__init__()
        self.level_to_icon = {
            logging.NOTSET: QtWidgets.QMessageBox.NoIcon,
            logging.DEBUG: QtWidgets.QMessageBox.Information,
            logging.INFO: QtWidgets.QMessageBox.Information,
            logging.WARN: QtWidgets.QMessageBox.Warning,
            logging.ERROR: QtWidgets.QMessageBox.Critical,
            logging.CRITICAL: QtWidgets.QMessageBox.Critical,
        }
        self.window_parent = window_parent
        self.dialog = None

    def message_box(self):
        if self.dialog:
            return self.dialog

        from qtpy import QtWidgets

        self.dialog = QtWidgets.QMessageBox(self.window_parent)
        self.dialog.setStandardButtons(QtWidgets.QMessageBox.Ok)
        return self.dialog

    def emit(self, record):
        """
        Emit a record.
        """
        try:
            try:
                msg = record.message % record.args
            except:
                try:
                    msg = record.message
                except:
                    msg = self.format(record)
            message_box = self.message_box()
            message_box.setText(msg)
            message_box.setIcon(self.level_to_icon[record.levelno])
            if self.window_parent:
                self.window_parent.setWindowState(
                    (self.window_parent.windowState() & ~QtCore.Qt.WindowMinimized) | QtCore.Qt.WindowActive)
                self.window_parent.raise_()
                self.window_parent.activateWindow()
            message_box.exec_()
        except (KeyboardInterrupt, SystemExit):
            raise
        except:
            self.handleError(record)


class StreamRedirection(object):
    LOG_PATH = './.logs'

    def __init__(self, original_stream):
        import os
        import time

        name = ''
        for c in original_stream.name:
            if c.isalpha():
                name = name + c

        self._orig = original_stream
        self._cache = []
        self.cache_limit = (10, 20)
        self.log_file = os.path.join(self.LOG_PATH, "%s_%s_%s_.log" % (name, getpass.getuser(), int(time.time())))

        try:
            os.makedirs(self.LOG_PATH)
        except OSError:
            pass

    def __del__(self):
        self.flush(True)

    def write(self, data):
        # self._orig.write(data)
        self._cache.append(data)
        if len(self._cache) > self.cache_limit[1]:
            self.flush()

    def writelines(self, sequence_of_strings):
        self.write('\n'.join([str(arg) for arg in sequence_of_strings]))

    def flush(self, force=False):
        if force or len(self._cache) > self.cache_limit[0]:
            with open(self.log_file, 'a') as fp:
                fp.write(' '.join([str(arg) for arg in self._cache]))
            self._cache = []

    def close(self):
        self.flush(True)

    def fileno(self):
        return self._orig.fileno()


class MailLogger(SMTPHandler):

    def __init__(self, mailhost, fromaddr, toaddrs, subject,
                 credentials=None, secure=None):
        super(MailLogger, self).__init__(mailhost, fromaddr, toaddrs, subject, credentials, secure)
        self._timeout = 20.0

    def send_mail(self, msg):
        import smtplib
        try:
            smtp = smtplib.SMTP_SSL(self.mailhost, self.mailport, timeout=self._timeout)

            if self.username:
                smtp.ehlo()
                smtp.login(self.username, self.password)
            smtp.sendmail(self.fromaddr, self.toaddrs, msg)
            smtp.quit()
        except (KeyboardInterrupt, SystemExit, smtplib.SMTPException) as e:
            logging.getLogger('kabaret.smks_studio').warning(str(e))
            raise

    def emit(self, record):
        from email.utils import formatdate
        import smtplib
        import threading
        import traceback

        if not self.mailport:
            self.mailport = smtplib.SMTP_PORT

        msg = self.format(record)
        traceback = ""
        try:
            traceback = record.traceback
        except AttributeError:
            pass
        msg = "From: %s\r\nTo: %s\r\nSubject: %s\r\nDate: %s\r\n\r\n%s\r\n\r\n%s" % (
            self.fromaddr, ", ".join(self.toaddrs), self.getSubject(record), formatdate(), msg, traceback)
        threading.Thread(target=self.send_mail, args=[msg]).start()


class MessageHandlerActor(Actor):

    def __init__(self, session):
        super(MessageHandlerActor, self).__init__(session)
        self.touch_unsubscribe = None
        self.logger = logging.getLogger('kabaret.smks_studio.messenger')

    def _create_cmds(self):
        pass

    def _on_message(self, packet):
        import json
        import getpass

        data = json.loads(packet['data'])
        if 'user' not in data:
            self.logger.debug("Cannot handle data %r" % data)
            return
        user = data['user']
        if user == '*' or getpass.getuser() in user.split(';'):
            self.logger.info(data['content'])

    def on_session_connected(self):
        self.log('Subcribing to flow_touched messages.')
        self.touch_unsubscribe = self.session().channels_subscribe(
            message=self._on_message
        )

    def die(self):
        if self.touch_unsubscribe is not None:
            self.touch_unsubscribe()


class SmksGuiSession(gui.KabaretStandaloneGUISession):
    LOG_PATH = './.errors'

    def __init__(self, session_name='Standalone', tick_every_ms=10, debug=False):
        super(SmksGuiSession, self).__init__(session_name, tick_every_ms, debug)
        self._orig_stdout = sys.stdout
        self._orig_stderr = sys.stderr

    def start_log(self, debug):
        import logging
        import time
        import os
        import getpass
        import sys

        if not debug:
            sys.stdout = StreamRedirection(sys.stdout)
            sys.stderr = StreamRedirection(sys.stderr)

        try:
            os.makedirs(self.LOG_PATH)
        except OSError:
            pass

        k_logger = logging.getLogger('kabaret')
        smks_logger = logging.getLogger('kabaret.smks_studio')
        formatter = logging.Formatter("%(asctime)-15s " + self.session_uid() + " :\n%(message)s\n")

        if not debug:
            handler = MessageBoxLogger(self.main_window_manager.main_window)
            handler.setLevel(logging.INFO)
            smks_logger.addHandler(handler)
            handler = logging.StreamHandler(
                open(os.path.join(self.LOG_PATH, "%s_%s_.log" % (getpass.getuser(), int(time.time()))), 'w'))
            handler.setLevel(logging.WARN)
            handler.setFormatter(formatter)
            k_logger.addHandler(handler)
            handler = MailLogger(("smtp.gmail.com", 465), 'supa.bugs@gmail.com', ['tickets@supamonks.com'],
                                 'Error Occurred !', credentials=('supa.bugs@gmail.com', 'supamonk09,'))
            handler.setLevel(logging.ERROR)
            handler.setFormatter(formatter)
            k_logger.addHandler(handler)
        else:
            handler = logging.StreamHandler(
                open(os.path.join(self.LOG_PATH, "%s_%s_.log" % (getpass.getuser(), int(time.time()))), 'w'))
            handler.setLevel(logging.DEBUG)
            handler.setFormatter(formatter)
            k_logger.addHandler(handler)

            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(traceback)s')
            handler = logging.StreamHandler(sys.stderr)
            handler.setLevel(logging.WARN)
            handler.setFormatter(formatter)
            k_logger.addHandler(handler)

        k_logger.info("LOGGING START -> %s" % os.path.abspath(self.LOG_PATH))

    def end_log(self):
        sys.stdout.close()
        sys.stderr.close()
        sys.stdout = self._orig_stdout
        sys.stderr = self._orig_stderr
        
    def create_window_manager(self):
        return CustomWindowManager.create_window(self)

    def start(self):
        import logging
        from qtpy import QtWidgets

        app = QtWidgets.QApplication(sys.argv)

        QtWidgets.QApplication.setOrganizationName("Supamonks")
        QtWidgets.QApplication.setApplicationName("Kabaret")
        self.main_window_manager = self.create_window_manager()
        mw = self.main_window_manager.main_window

        style = SmksStyle()
        StylesManager.get().apply_style(SmksStyle.STYLE_NAME)
        style.apply(mw)
        self.main_window_manager.install()

        mw.resize(950, 700)

        self.start_log(self.debug_mode)
        timer = QtCore.QTimer(self.main_window_manager.main_window)
        timer.timeout.connect(self.tick)
        timer.start(self.tick_every_ms)

        while 1:
            try:
                app.exec_()
            except Exception as e:
                logging.getLogger('kabaret.smks_studio').critical(repr(e))
            else:
                break
        self.close()

    def close(self):
        if not self.debug_mode:
            self.end_log()
        try:
            super(SmksGuiSession, self).close()
        except Exception:
            pass

    def register_view_types(self):
        from .flow_view import SmksFlowView
        type_name = self.register_view_type(SmksFlowView)
        self.add_view(type_name)

        type_name = self.register_view_type(SmksSessionToolBar)
        self.add_view(type_name)

        if script_view:
            type_name = self.register_view_type(script_view)
            self.add_view(type_name, hidden=True, area=QtCore.Qt.RightDockWidgetArea)

        if browser_view:
            type_name = self.register_view_type(browser_view)
            self.add_view(type_name, hidden=True, area=QtCore.Qt.RightDockWidgetArea)

        if got_ingrid:
            type_name = self.register_view_type(ingrid_view.InGridView)
            self.add_view(type_name, hidden=True, area=QtCore.Qt.RightDockWidgetArea)

    def _create_actors(self):
        '''
        Instanciate the session actors.
        Subclasses can override this to install customs actors or
        replace default ones.
        '''
        SmksFlow(self, CustomHomeRootType=SmksHomeRoot)

        MessageHandlerActor(self)

    def _on_cluster_connected(self):
        super(SmksGuiSession, self)._on_cluster_connected()

    def log(self, context, *words):
        if 'cluster' in context.lower():
            return
        super(SmksGuiSession, self).log(context, *words)


def configuration_from_preset(preset_name):
    host = "192.168.1.215"
    port = "6379"
    cluster = "SMKS"
    session = "Supamonks"
    password = None
    database = '0'
    debug = False

    if preset_name == 'BETA':
        debug = True
        session = "TEST_BETA"

    return session, host, port, cluster, database, password, debug


def run_session(session_name, host, port, cluster_name, db, password, debug):
    session = SmksGuiSession(session_name=session_name, debug=debug)
    session.cmds.Cluster.connect(host, port, cluster_name, db, password)
    session.start()


if __name__ == '__main__':
    argv = sys.argv[1:]
    session_name, host, port, cluster_name, db, password, debug = configuration_from_preset(argv[0] if argv else '')
    run_session(session_name, host, port, cluster_name, db, password, debug)

