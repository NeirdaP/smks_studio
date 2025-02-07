import os
import hashlib
import logging
import getpass
import collections
import json
import ssl

from six import string_types as basestring

from kabaret import flow

from smks_kabaret.flow import SmksAction, SmksMap, SmksDynamicMap

from smks_studio.utils.flow_utils import ActionMirror
from ldap3 import Server, Connection, ALL, SUBTREE, Tls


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

    _projects = flow.Parent(2)

    def __init__(self, name, parent):
        super(ProjectChoices, self).__init__(name, parent)
        self.projects = []
        self._value = []
        self.set([])

    def _get_projects(self):
        return self._projects

    def set(self, value):
        self._value = value
        self._mng._on_value_changed()
        self.set_default_value([name for name in self._get_projects().mapped_names() if name in self.projects])
        self.notify()

    def get(self):
        if not self._value:
            return self._default_value
        return self._value

    def choices(self):
        root = self.root()
        if not self.projects:
            self.projects = root.available_project_names()
            self.set_default_value([name for name in self._get_projects().mapped_names() if name in self.projects])
        return self.projects

    def get_projects(self):
        root = self.root()
        return [root.get_project(project_name) for project_name in self.get()]


class SetProjectsProject(SmksAction):

    _projects = flow.Parent()

    DEFAULT_MESSAGE = "Add a project:"
    CANCEL, OK = "Cancel", "Set"

    new_projects = flow.Param([], ProjectChoices).ui(default_height=300)

    def __init__(self, parent, name):
        super(SetProjectsProject, self).__init__(parent, name)
        self.USER_RESTRICTION = UserType.PROD

    def run(self, button):
        if button == self.OK:
            if self.new_projects.get():
                self._projects.set_projects(self.new_projects.get())
                self._projects.touch()
            else:
                self.message.set("<font color='#F05656'>Please choose a project</font>")
                return self.get_result(close=False)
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
        _map.remove(self._ref.name())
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
            try:
                self.source_object = self.root().session().get_actor('Flow').get_object(source_oid)
            except (AttributeError, KeyError) as e:
                logging.getLogger("kabaret.smks_studio").debug("Error when getting %s: %s" % (source_oid, e))
        return self.source_object


class WorkingProjects(flow.Map):
    _parent = flow.Parent()
    assign_project = flow.Child(SetProjectsProject)

    _add_project = flow.Child(AddProjectConnectAction)
    _remove_project = flow.Child(RemoveProjectConnectAction)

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

    def row(self, item):
        _oid, row = super(WorkingProjects, self).row(item)
        try:
            return item.get().oid(), row
        except (AttributeError, ImportError):
            return None, row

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
        if isinstance(project, basestring):
            project_name = project
            project = None
        elif isinstance(project, flow.Object.ref_type()):
            project = project.get()
            project_name = project.name()
        elif isinstance(project, flow.Object):
            project = project
            project_name = project.name()

        if not self.has_mapped_name(project_name):
            if not project:
                root = self.root()
                project = root.get_project(project_name)
            project_ref = self.add(project.name())
            project_ref.set(project)

    def add_projects(self, projects):
        for project in projects:
            self.add_project(project)

    def set_projects(self, projects):
        for project in projects:
            try:
                self.add_project(project)
            except ValueError:
                # Project is already mapped
                continue
        current = self.mapped_names()
        for name in current:
            if name not in projects:
                self.remove_project(name)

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
            project_ref = ref.get()
            if project_ref and project_ref.name() == project:
                return True
        return False


class UserType(flow.values.ChoiceValue):

    STRICT_CHOICES = False
    _user = flow.Parent()

    ARTIST, LEAD_ARTIST, TD, PROD, \
    TECH, SUP, OTHER = 'Artist', 'Lead Artist', 'TD', 'Prod', 'Tech', 'Sup', 'Other'

    CHOICES = collections.OrderedDict()
    CHOICES.update([
        (OTHER, 0),
        (ARTIST, 1),
        (LEAD_ARTIST, 2),
        (TD, 3),
        (PROD, 4),
        (SUP, 5),
        (TECH, 6)
    ])

    @classmethod
    def get_level_of(cls, user_type):
        return cls.CHOICES.get(user_type, 0)

    @classmethod
    def default(cls):
        return cls.ARTIST

    def choices(self):
        choices = self.CHOICES.keys()
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return choices
        user_level = self.CHOICES.get(current_user['type'], 0)
        return [choice for choice in choices if self.CHOICES.get(choice) <= user_level]

    def _fill_ui(self, ui):
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['editable'] = current_user['is_manager']

    def get_level(self):
        return self.CHOICES.get(self.get(), 0)


class UserDepartments(flow.values.MultiChoiceValue):

    STRICT_CHOICES = False
    _user = flow.Parent()

    MOD, SETUP, SHADING, ANIM, SIMU, LIGHTING, FX, COMPOSITING = (
        "Mod", "Setup", "Shading/Texturing",\
        "Anim", "Simulation", "Lighting", "FX", "Compositing"
    )
    CHOICES = [
        MOD,
        SETUP,
        SHADING,
        ANIM,
        SIMU,
        LIGHTING,
        FX,
        COMPOSITING
    ]

    @classmethod
    def default(cls):
        return list(cls.CHOICES)

    def choices(self):
        return self.CHOICES

    def _fill_ui(self, ui):
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['editable'] = current_user['is_admin'] or self._user.is_manager()
        ui['hidden'] = not ui['editable']


class EditUserInfoAction(flow.Action):

    CANCEL, OK = 'Cancel', 'Modify'

    user = flow.Parent()
    picture = flow.SessionParam()
    account_name = flow.SessionParam()
    full_name = flow.SessionParam()
    email = flow.SessionParam()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.picture.set(self.user.get_profile_picture())
        self.account_name.set(self.user.get_account_name())
        self.full_name.set(self.user.get_full_name())
        self.email.set(self.user.get_email())
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button == self.CANCEL:
            return
        self.user.set_profile_picture(self.picture.get())
        self.user.set_full_name(self.full_name.get())
        self.user.set_email(self.email.get())


class ProjectChoicesMirror(ProjectChoices):

    _user = flow.Parent(2)

    def _get_projects(self):
        return self._user.working_projects


class AddProjectsProjectMirror(ActionMirror):

    _user = flow.Parent()

    new_projects = flow.Param([], ProjectChoicesMirror)

    def __init__(self, parent, name):
        super(AddProjectsProjectMirror, self).__init__(parent, name)
        self.set_mirrored_action(self._user.working_projects.assign_project)

    def run(self, button):
        self._mirrored.new_projects.set(self.new_projects.get())
        return super(AddProjectsProjectMirror, self).run(button)


class ToggleHideDoneAction(flow.Action):
    _todo = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._todo.done_are_hidden.set(not self._todo.done_are_hidden.get())
        self._todo.done_are_hidden.touch()
        self._todo.touch()


class ClearTasksAction(SmksAction):

    _tasks = flow.Parent()

    OK = "Clear"
    DEFAULT_MESSAGE = "Are you sure to remove yourself from all these tasks ?"

    def run(self, button):
        if button is self.CANCEL:
            return
        self._tasks.clear()
        self.touch()


class AssignedTasks(SmksDynamicMap):

    done_are_hidden = flow.Param(True).ui(editor="bool", hidden=True)
    toggle_hide_done = flow.Child(ToggleHideDoneAction)
    clear_tasks = flow.Child(ClearTasksAction)

    def __init__(self, parent, name):
        super(AssignedTasks, self).__init__(parent, name)
        self.references = dict()

    @classmethod
    def mapped_type(cls):
        return flow.Object.ref_type()

    def clear(self):
        for name in self.mapped_names():
            task = self.references[name]
            for relation in task._mng.relations():
                attribute = getattr(task, relation.name)
                if isinstance(attribute, User.ref_type()):
                    attribute.set(None)

    def ref_of(self):
        return self._mng.parent

    def ref_source(self, ref):
        return ref._mng.parent

    def mapped_names(self, page_num=0, page_size=None):
        ref_of = self.ref_of()
        oids = ref_of._mng.refs()
        error = False
        self.references = dict()
        for oid in list(oids):
            try:
                source_object = self.root().session().get_actor('Flow').get_object(oid)
            except (flow.MappedNameError, flow.MissingChildError, flow.MissingRelationError):
                oids.remove(oid)
                error = True
            except Exception:
                import traceback
                logging.getLogger("kabaret.smks_studio.user").error(traceback.format_exc())
            else:
                task = source_object._mng.parent
                if task:
                    if isinstance(task, flow.DynamicMap):
                        task = task._mng.parent
                    self.references[hashlib.sha1(task.oid().encode()).hexdigest()] = task

        if error:  # CLEANING DEAD REFS
            ref_of._mng.value_store.set(ref_of.oid() + '.refs', oids)

        return self.references.keys()

    def get_mapped(self, name):
        if not self.has_mapped_name(name):
            raise flow.MappedNameError(self.oid(), name)
        return self.references[name]

    def mapped_items(self, page_num=0, page_size=None):

        return super(AssignedTasks, self).mapped_items(page_num, page_size)

    def columns(self):
        return ['Title', 'Type', 'Status']

    def _fill_row_cells(self, row, item):
        from smks_studio.flow.common.task import Task
        if isinstance(item, Task):
            row.update(dict(
                Title=item.title(),
                Type=item.TYPENAME,
                Status=item.status.get(),
            ))
        else:
            row.update(dict(
                Title=item.name().title(),
                Type=item.__class__.__name__
            ))
            try:
                row["Status"] = item.status.get()
            except AttributeError:
                pass


class RefreshAction(flow.Action):

    _user = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        return self.get_result(goto=self._user.oid())


class RemoveUser(flow.Action):
    _user = flow.Parent()
    _users = flow.Parent(2)

    CANCEL, OK = 'Cancel', "Remove !"

    def allow_context(self, context):
        return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Remove this user ?")
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return

        users = self._users
        flow_actor = self.root().session().get_actor("Flow")
        flow_actor.remove_user(self._user.name())
        users.touch()


class User(flow.Object):

    _users = flow.Parent()
    _profile_picture = flow.Param("")
    _account_name = flow.Param("")
    _full_name = flow.Param("")
    _email = flow.Param("")
    _current_machine = flow.Param("Unknown")

    edit_info = flow.Child(EditUserInfoAction)
    remove_user = flow.Child(RemoveUser)

    refresh = flow.Child(RefreshAction)
    sum_up = flow.Computed(cached=False).ui(editor='label', label='')

    assign_project = flow.Child(AddProjectsProjectMirror).ui(hidden=True)
    working_projects = flow.Child(WorkingProjects)
    assigned_tasks = flow.Child(AssignedTasks).ui(expanded=True, columns_width=(40, 25, 10),
                                                  auto_fit=False, default_height=300)

    with flow.group("Role"):
        type = flow.Param(UserType.default(), UserType)
        departments = flow.Param(UserDepartments.default(), UserDepartments)

    def remove_task(self, task):
        self._mng.remove_ref(task.assigned)

    def is_current_user(self):
        return self._users.current_user is self

    def projects_list(self):
        return [project.name() for project in self.working_projects.mapped_items()]

    def is_manager(self):
        return self.is_admin() or self.type.get_level() >= UserType.get_level_of(UserType.PROD)

    def is_admin(self):
        return self.type.get_level() >= UserType.get_level_of(UserType.SUP)

    def compute_child_value(self, child_value):
        if child_value is self.sum_up:
            if self.is_current_user():
                self._current_machine.set(os.getenv("HOSTNAME") or os.getenv("COMPUTERNAME", ''))
            user_info = "<h3>%s</h3>" \
                        "<h4>Machine: %s</h4>" % (self.get_full_name(), self._current_machine.get())
            sum_up = [
                '<table><tr>',
                '<td valign=\"middle\"><img src="%s" height="80"/></td>' % self.picture(),
                "<td width=\"25\"></td>"
                "<td valign=\"middle\">%s</td>" % user_info,
                "</tr>",
                "<tr><td width=\"100\"></td><td></td><td></td></tr>",
                "</table>"
            ]
            self.sum_up.set('\n'.join(sum_up))
        else:
            super(User, self).compute_child_value(child_value)

    def picture(self):
        from kabaret.app import resources

        picture = self.get_profile_picture()
        if not picture or not os.path.isfile(picture):
            picture = resources.get("icons.flow", "supa_logo_small")
        return picture

    def info(self):
        return {
            "name": self.name(),
            "account_name": self.get_account_name(),
            "full_name": self.get_full_name(),
            "email": self.get_email(),
            "is_admin": self.is_admin(),
            "is_manager": self.is_manager(),
            "type": self.type.get(),
            "departments": self.departments.get(),
            "picture": self.get_profile_picture(),
            "oid": self.oid()
        }

    def add_project(self, project):
        self.working_projects.add_project(project)

    def is_assigned_to(self, project):
        self.working_projects.has_project(project)

    def get_profile_picture(self):
        return self._profile_picture.get()

    def get_account_name(self):
        return self._account_name.get()

    def get_full_name(self):
        return self._full_name.get()

    def get_email(self):
        return self._email.get()

    def set_profile_picture(self, path):
        self._profile_picture.set(path)

    def set_account_name(self, account_name):
        self._account_name.set(account_name)

    def set_full_name(self, full_name):
        self._full_name.set(full_name)

    def set_email(self, email):
        self._email.set(email)

    @staticmethod
    def get_user_name_from_account_name(account_name):
        return account_name.lower().replace(".", "_").replace("-", "_")


class Users(flow.Map):

    def __init__(self, parent, name):
        super(Users, self).__init__(parent, name)
        self.current_user = None
        self.reset_current_user()

    def _get_mapped_item_type(self, mapped_name):
        return User

    @classmethod
    def mapped_type(cls):
        return User

    def reset_current_user(self):
        account_name = getpass.getuser().lower()
        self.current_user = User.get_user_name_from_account_name(account_name)

        # some services don't have related user
        # and return the machine name with a '$'
        if '$' in self.current_user:
            self.current_user = None
            return

        # Query active directory for user's info with ldap
        # Ciphers workaround for python3.10+ldap3 taken from https://github.com/cannatag/ldap3/issues/993#issuecomment-1066633417
        ciphers= 'ECDHE+AESGCM:ECDHE+CHACHA20:DHE+AESGCM:DHE+CHACHA20:ECDH+AESGCM:DH+AESGCM: \
                    ECDH+AES:DH+AES:RSA+AESGCM:RSA+AES:!aNULL:!eNULL:!MD5:!DSS'    
        tls_configuration = Tls(ciphers=ciphers, validate=ssl.CERT_NONE, version=ssl.PROTOCOL_TLSv1)
        server = Server(
            "supamonks.lan",
            get_info=ALL,
            use_ssl=True,
            tls=tls_configuration,
            port=636
        )
        connection = Connection(
            server=server,
            user="supa-kabaret-ldap",
            password="DTLnyq5SW9wygpG6arTmK8V259S82NX3fn8AtxEHb4",
            auto_bind=True
        )

        result = connection.search(
            "OU=Users,OU=root,DC=supamonks,DC=lan",
            "(&(objectClass=user)(sAMAccountName={}))".format(account_name),
            SUBTREE,
            attributes=["displayName", "mail", "memberOf", "role"]
        )

        display_name = ""
        mail = ""
        member_of = []
        role = ""
        if result:
            entry = connection.entries[0]
            entry_json = entry.entry_to_json()
            entry_dict = json.loads(entry_json).get("attributes")
            display_name = entry_dict.get("displayName") or ""
            mail = entry_dict.get("mail") or ""
            member_of = entry_dict.get("memberOf") or []
            role = entry_dict.get("role") or ""
            if display_name:
                display_name = display_name[0]
            if mail:
                mail = mail[0]
            if role:
                role = role[0]

        try:
            self.current_user = self.get_mapped(self.current_user)
        except flow.MappedNameError:
            self.current_user = self.add(self.current_user)

        self.current_user.set_account_name(account_name)
        self.current_user.set_full_name(display_name)
        self.current_user.set_email(mail)

        self.current_user.type.set(role)
        self.current_user.working_projects.clear()

        # Add projects contained in member_of to available projects in Kabaret
        # Also add common projects contained in the Domain User group, in the parameter accessibleFromAll

        available_projects = []
        result = connection.search(
            "CN=Users,DC=supamonks,DC=lan",
            "(&(objectClass=group)(sAMAccountName=Domain Users))",
            SUBTREE,
            attributes=["accessibleFromAll"]
        )
        if result:
            entry = connection.entries[0]
            entry_json = entry.entry_to_json()
            entry_dict = json.loads(entry_json).get("attributes")
            common_projects = entry_dict.get("accessibleFromAll") or []
            if common_projects:
                common_projects = common_projects[0]

            common_projects = common_projects.split(",")
            if common_projects:
                member_of.extend(common_projects)

        for project in member_of:
            project_name = project.split(",")[0].split("=")[-1].split("-")[0]
            if project_name in self.root().available_project_names():
                available_projects.append(project_name)

        self.current_user.working_projects.set_projects(available_projects)


class AssignmentUserChoices(flow.values.ChoiceValue):
    _task = flow.Parent(3)

    def __init__(self, name, parent):
        super(AssignmentUserChoices, self).__init__(name, parent)
        self.users = {}
        try:
            self.set(self.choices()[0])
        except IndexError:
            pass

    def choices(self):
        if not self.users:
            self.users = self._task.available_users()
        return list(self.users.keys())

    def get_user(self):
        return self.users[self.get()]


class AssignSomeone(SmksAction):
    USER_RESTRICTION = UserType.LEAD_ARTIST

    _task = flow.Parent(2)
    _assigned_user = flow.Parent()
    assigned = flow.Param("", AssignmentUserChoices)

    CANCEL, OK = "Cancel", "Set"
    DEFAULT_MESSAGE = "Assign a member:"

    def get_buttons(self):
        if self.assigned.choices():
            return super(AssignSomeone, self).get_buttons()
        else:
            self.message.set("There is no member to assign :'(")
            return [self.CANCEL]

    def run(self, button):
        if button == self.OK:
            self._assigned_user.assign(self.assigned.get_user())
            self._task.touch()


class AssignYourself(SmksAction):
    USER_RESTRICTION = UserType.LEAD_ARTIST

    _assigned_user = flow.Parent()
    _task = flow.Parent(2)

    CANCEL, OK = "Cancel", "Set"
    DEFAULT_MESSAGE = "Assign yourself ?"

    def allow_context(self, context):
        if not super(AssignYourself, self).allow_context(context):
            return False
        current_user = self.root().session().cmds.Flow.current_user()
        return current_user["name"] in self._task.available_users()

    def run(self, button):
        if button == self.OK:
            users = self._task.available_users()
            current_user = self.root().session().cmds.Flow.current_user()
            self._assigned_user.assign(users[current_user["name"]])
            self._task.touch()


class Reset(SmksAction):
    USER_RESTRICTION = UserType.TD
    _assigned_user = flow.Parent()

    CANCEL, OK = "Nope !", "Do It !"

    def allow_context(self, context):
        if not super(Reset, self).allow_context(context):
            return False
        try:
            return bool(self._assigned_user.get())
        except flow.MissingRelationError:
            return True

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set("Remove %s from this task ?" % self._assigned_user.get().name())
        return super(Reset, self).get_buttons()

    def run(self, button):
        if button == self.CANCEL:
            return

        if self._assigned_user.user.get():
            self._assigned_user.reset()


class AssignedUser(User.ref_type()):
    _task = flow.Parent()

    assign_someone = flow.Child(AssignSomeone).ui(hidden=True)
    assign_yourself = flow.Child(AssignYourself).ui(hidden=True)
    reset_action = flow.Child(Reset).ui(label="Reset", hidden=True)

    def _assert_source_compatible(self, object):
        pass

    def _validate_source_object(self, source_object):
        import inspect
        if self.SOURCE_TYPE.__name__ in [_class.__name__ for _class in inspect.getmro(source_object.__class__)]:
            return source_object
        raise flow.values.RefSourceTypeError(
            'This is not a %s' % (self.SOURCE_TYPE.__name__,))

    def set(self, new_source_object):
        source_object = self.get(False)
        if source_object:
            if source_object == new_source_object:
                return
            source_object._mng.remove_ref(self)
        super(flow.values.Ref, self).set(None)
        super(AssignedUser, self).set(new_source_object)

    def get(self, update=True):
        # if update and random.randint(0, 101) % 50 == 0:
        #     self.update_from_prod_tracker()
        if self.source_object is None:
            source_oid = self.get_source_oid()
            if source_oid is None:
                return None
            try:
                self.source_object = self.root().session().get_actor('Flow').get_object(source_oid)
            except (AttributeError, KeyError) as e:
                logging.getLogger("kabaret.smks_studio").debug("Error when getting %s: %s" % (source_oid, e))
        return self.source_object

    def assign(self, user):
        self.set(user)
        user.assigned_tasks.touch()
        self.touch()

    def reset(self):
        if not self.get(False):
            return
        self.get(False).remove_task(self._task)
        self.set(None)
        self.touch()

    def summary(self):
        user = self.get(True)
        if user:
            return "<h4>%s</h4>" % user.name()
        return "Nobody"

    def update_from_prod_tracker(self):
        prod_tracker = self.root().project().production_tracker_client()
        if prod_tracker is None:
            return
        task_id = self._task._prod_tracker_id.get()
        if not task_id:
            return
        user = prod_tracker.get_task_assigned_user(task_id)
        if user:
            try:
                user = self.root().project().get_user(user['name'])
            except flow.MappedNameError:
                user = None
            else:
                self.set(user)


class AddPeopleConnectAction(flow.ConnectAction):
    _team = flow.Parent()

    def accept_label(self, objects, urls):
        project = self._team.root().project()

        dropable_objects = []
        for o in objects:
            if isinstance(o, User):
                if not o.is_assigned_to(project):
                    dropable_objects.append(o)
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s to %s' % (', '.join(labels), project.name())

    def run(self, objects, urls):
        for o in objects:
            if isinstance(o, User):
                self._team.add_user(o)
        self._team.touch()


class AddEveryoneAction(SmksAction):

    _team = flow.Parent()
    _task = flow.Parent(2)

    DEFAULT_MESSAGE = "Do you want to add everyone from %s team ?"

    CANCEL, OK = "No laisse betton", "Yes add EVERYONE !"

    def get_parent_team(self):
        parent = self._task._mng.parent
        while parent is not None:
            try:
                return parent.get_team()
            except (AttributeError, NotImplementedError):
                parent = parent._mng.parent
        return None

    def allow_context(self, context):
        return self.get_parent_team()

    def get_buttons(self):
        team = self.get_parent_team()
        buttons = super(AddEveryoneAction, self).get_buttons()
        self.message.set(self.DEFAULT_MESSAGE % team._mng.parent.name())
        return buttons

    def run(self, button):
        if button is self.CANCEL:
            return
        team = self.get_parent_team()
        for user in team.mapped_items():
            self._team.add_user(user)


class ReferencedUsers(flow.DynamicMap):

    ICON = ('icons.gui', 'group-profile-users')

    _add_people_action = flow.Child(AddPeopleConnectAction)

    def __init__(self, parent, name):
        super(ReferencedUsers, self).__init__(parent, name)
        self.references = dict()

    @classmethod
    def mapped_type(cls):
        return User.ref_type()

    def ref_of(self):
        return self._mng.parent

    def ref_source(self, ref):
        return ref._mng.parent

    def mapped_names(self, page_num=0, page_size=None):
        ref_of = self.ref_of()
        oids = ref_of._mng.refs()
        error = False
        self.references = dict()
        for oid in list(oids):
            try:
                source_object = self.root().session().get_actor('Flow').get_object(oid)
            except (flow.MappedNameError, flow.MissingChildError):
                oids.remove(oid)
                error = True
            else:
                user = source_object
                while not isinstance(user, User) and user:
                    user = user._mng.parent
                if user:
                    self.references[user.name()] = user

        if error:  # CLEANING DEAD REFS
            ref_of._mng.value_store.set(ref_of.oid() + '.refs', oids)

        return self.references.keys()

    def get_mapped(self, name):
        if not self.has_mapped_name(name):
            raise flow.MappedNameError(self.oid(), name)
        return self.references[name]

    def _fill_ui(self, ui):
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.PROD)

    def users(self):
        return dict((name, self.references[name]) for name in self.mapped_names())

    def add_user(self, user):
        """
        :type user: smks_studio.flow.common.user.User
        """
        raise NotImplementedError()


class Team(SmksMap):
    ICON = ('icons.gui', 'group-profile-users')

    add_everyone = flow.Child(AddEveryoneAction)
    _add_people_action = flow.Child(AddPeopleConnectAction)

    def __init__(self, parent, name):
        super(Team, self).__init__(parent, name)
        self.references = dict()

    @classmethod
    def mapped_type(cls):
        return CrossProjectRef

    def _fill_ui(self, ui):
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.PROD)

    def users(self):
        return dict((name, self.get_mapped(name)) for name in self.mapped_names())

    def add_user(self, user):
        user_ref = self.add(user.name())
        user_ref.set(user)
        return user_ref
