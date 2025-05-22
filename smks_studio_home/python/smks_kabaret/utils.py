import logging
import os
from typing import Iterable, Type, TypeVar

from kabaret import flow


def copy_child(relation, override_type=None, keep_order=True):
    if not override_type:
        override_type = relation.related_type
    clone = flow.Child(override_type).ui(**relation._ui)
    if keep_order:
        clone.id = relation.id
        clone.index = relation.index
    return clone


def copy_param(relation, override_type=None, keep_order=True, default_value=None):
    """
    :param flow.Param relation:
    :param flow.Object override_type:
    :param keep_order: keep the relation order/index of this param
    """
    if not override_type:
        override_type = relation.related_type
    value = default_value
    if value is None:
        value = relation.get_default_value()
    clone = flow.Param(value, override_type).ui(**relation._ui)
    if keep_order:
        clone.id = relation.id
        clone.index = relation.index
    return clone


def print_time(message=''):
    """
    Print the current time
    :param message: Optional string message
    :return: Return current time (from datetime module)
    """
    import time
    local_time = time.asctime(time.localtime(time.time()))
    print("Local time -{}- : ".format(message), local_time)
    return time.time()


def find_attr_in_parents(start_object, attribute_name, level=-1):
    """
    Check all parents to find an attribute corresponding to attribute_name
    :param start_object: object from which we check parents
    :param attribute_name: the name of attribute to find
    :param level: if non-negative, it stop the search after this number of parents
    :return: the corresponding attribute if it exists, None otherwise
    """
    parent = start_object._mng.parent
    while parent and level != 0:
        try:
            return getattr(parent, attribute_name)
        except AttributeError:
            parent = parent._mng.parent
        level -= 1
    return None


def find_closest_parent_of_type(child, object_types):
    """
    Recursively finds the closest parent of the specified type in the flow hierarchy
    Useful to reuse components in different depth so that you can still get the same parent

    object_types can be a single type or a tuple of types
    
    :param flow.Object child:
    :param Iterable[T]|type[T] object_types:
    :rtype: T
    """
    parent = child._mng.parent

    if parent:
        if isinstance(parent, object_types):
            return parent
        return find_closest_parent_of_type(parent, object_types)

    return None


def inherited(method):
    def inherited_method(*args, **kwargs):
        self = args[0]
        parent = self._mng.parent
        while parent:
            try:
                parent_method = getattr(parent, method.__name__)
            except AttributeError:
                parent = parent._mng.parent
            else:
                return parent_method(*args[1:], **kwargs)
        return method(*args, **kwargs)
    return inherited_method


class ParentLoggedFuncAction(flow.Action):

    FUNC_NAME = None # define this in subclasses
    AUTORIZED_USERS = ['dee', 'firegreen', 'max', 'zwib', 'simon']

    _parent = flow.Parent()

    recursive = flow.BoolParam(False)
    print_progress = flow.BoolParam(False)

    def __init__(self, *args, **kwargs):
        super(ParentLoggedFuncAction, self).__init__(*args, **kwargs)
        self._log_fh = None

    def allow_context(self, context):
        return self.root().session().cmds.Flow["account_name"] in self.AUTORIZED_USERS

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Go']

    def run(self, button):
        if self._log_fh is not None:
            raise Exception("LOG FH NOT NONE !!!")

        method = getattr(self._parent, self.FUNC_NAME)
        logger = self.log_progress
        self._start_log()
        try:
            method(logger, self.recursive.get())
        except Exception as err:
            traceback.print_exc()
            self.log_progress('Error: %s'%(err,))
        finally:
            self._stop_log()

    def _start_log(self):
        import os
        import time

        path = (
            self.root().project().get_work_path()
            +'/LOG_{}_{}.txt'.format(
                self.FUNC_NAME,
                time.time()
            )
        )
        if os.path.exists(path):
            time.sleep(.3)
            self._start_log()
            return

        self._log_fh = open(path, 'w')
        self.log_progress(
            'Starting ParentLoggedFuncAction {} by {} on {}'.format(
                self.oid(), self.root().session().cmds.Flow.current_user()["account_name"], time.ctime()
            )
        )

    def _stop_log(self):
        self.log_progress('Closing Log.')
        self._log_fh.close()
        self._log_fh = None

    def log_progress(self, *txt):
        stamp = '[{}]'.format(time.ctime())
        message = ' '.join(
            str(i) for i in (stamp,)+txt
        )+'\n'
        if self.print_progress.get():
            logging.getLogger('kabaret.smks_studio.utils').debug(message)
        self._log_fh.write(message)


class SyncWithDiskAction(ParentLoggedFuncAction):

    ICON = ('icons.gui', 'user-admin')

    FUNC_NAME = '_sync_with_disk'


class OnValidateOptions(flow.Object):

    def _fill_ui(self, ui):
        from smks_kabaret.flow.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        if not ui.get('hidden'):
            ui['hidden'] = UserType.get_level_of(current_user['type']) < UserType.get_level_of(UserType.LEAD_ARTIST)

    def summary(self):
        result = []
        oid = self.oid()
        session = self.root().session()
        relations, mapped_names = session.cmds.Flow.ls(oid)
        for (child_oid, name, relation_type, is_action, is_map, ui_config) in relations:
            if relation_type == 'Param':
                value = session.cmds.Flow.get_value(child_oid)
                try:
                    boolean = bool(value)
                except (ValueError, TypeError):
                    continue
                else:
                    value = "<font color='#0A0'>ON</font>" if boolean else "<font color='#A00'>OFF</font>"
                result.append("\t%s:\t%s" % (name.replace('_', ' ').title(), value))
        return '<ul>%s</ul>' % '\n'.join(['<li>%s</li>' % item for item in result])


def get_current_kabaret_environment():
    """
    When instancing a Kabaret session, some environment variables are set
    to store connexion info (see kabaret.app.actors.Cluster.smksconnect)
    This function return all variables set by Kabaret
    :return: dict of environments variables with their values
    :rtype: dict[str, str]
    """
    env = dict()
    for key, value in os.environ.items():
        if 'kabaret' in key.lower():
            if os.path.exists(value):
                value = os.path.abspath(value)
            env[key] = value
    return env


def assert_name_is_python_compatible(name):
    """
    Make sure the given string can be created as a variable in python
    This check is mandatory for Kabaret objects such as Items in Maps
    Args:
        name (str): name to assert
    Raises:
        ValueError if name is not compatible
    """
    if not name:
        raise ValueError("Name is empty")
    # Check if name starts with digit
    if type(name) is not str or 48 <= ord(name[0]) <= 57:  # digit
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
