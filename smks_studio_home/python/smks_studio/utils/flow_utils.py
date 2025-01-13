# """
# .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import getpass
import logging
import time
import traceback

from kabaret import flow


class ParentLoggedFuncAction(flow.Action):
    FUNC_NAME = None  # define this in subclasses
    AUTORIZED_USERS = ['dee', 'firegreen', 'max', 'zwib', 'simon']

    _parent = flow.Parent()

    recursive = flow.BoolParam(False)
    print_progress = flow.BoolParam(False)

    def __init__(self, *args, **kwargs):
        super(ParentLoggedFuncAction, self).__init__(*args, **kwargs)
        self._log_fh = None

    def allow_context(self, context):
        return self.root().session().cmds.Flow.current_user()["account_name"] in self.AUTORIZED_USERS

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
            self.log_progress('Error: %s' % (err,))
        finally:
            self._stop_log()

    def _start_log(self):
        import time
        import os

        path = (
                self.root().project().get_work_path()
                + '/LOG_{}_{}.txt'.format(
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
            str(i) for i in (stamp,) + txt
        ) + '\n'
        if self.print_progress.get():
            logging.getLogger('kabaret.smks_studio.utils').debug(message)
        self._log_fh.write(message)


class SyncWithDiskAction(ParentLoggedFuncAction):
    ICON = ('icons.gui', 'user-admin')

    FUNC_NAME = '_sync_with_disk'


class OnValidateOptions(flow.Object):

    def __init__(self, parent, name):
        super(OnValidateOptions, self).__init__(parent, name)
        for rel in self._mng.relations():
            if rel._ui.get('editor_type') == 'bool':
                rel.watched()

    def child_value_changed(self, child_value):
        self.touch()
        self._mng.parent.touch()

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
                if ui_config.get("editor_type") == "bool":
                    try:
                        value = bool(value)
                    except (ValueError, TypeError):
                        continue
                    else:
                        value = "<font color='#0A0'>ON</font>" if value \
                            else "<font color='#A00'>OFF</font>"
                else:
                    value = "<b>{}</b>".format(value)
                result.append("\t{}:\t{}".format(name.replace('_', ' ').title(), value))
        return '<ul>{}</ul>'.format('\n'.join(['<li>{}</li>'.format(item) for item in result]))


class ActionMirror(flow.Action):

    def allow_context(self, context):
        if context and 'sub' in context.rsplit('.', 1)[-1]:
            return False
        if not self._mirrored:
            logging.getLogger('kabaret').debug("No mirrored action set for %r!" % self.oid())
            return False
        return self._mirrored.allow_context(context)

    def __init__(self, parent, name):
        super(ActionMirror, self).__init__(parent, name)
        self._mirrored = None

    def set_mirrored_action(self, action):
        self._mirrored = action
        for attr in dir(self._mirrored.__class__):
            if attr.isupper():
                setattr(self.__class__, attr, getattr(self._mirrored.__class__, attr))

    def needs_dialog(self):
        return self._mirrored.needs_dialog()

    def get_buttons(self):
        result = self._mirrored.get_buttons()
        self.message.set_default_value(self._mirrored.message.get())
        return result

    def run(self, button):
        for relation in self._mng.relations():
            attribute = getattr(self, relation.name)
            if isinstance(attribute, flow.values.Value):
                try:
                    mirror_attribute = getattr(self._mirrored, relation.name)
                except AttributeError:
                    pass
                else:
                    mirror_attribute.set(attribute.get())
        result = self._mirrored.run(button)
        self.message.set_default_value(self._mirrored.message.get())
        return result

    def _fill_ui(self, ui):
        if not self._mirrored:
            return
        ui['icon'] = self._mirrored.ICON
        self._mirrored._fill_ui(ui)


def convert_to_flow_param(value):
    """
    Converts any value to the proper flow.Param instance
    """
    cast_dict = {
        int: flow.IntParam,
        str: flow.StringParam,
        bool: flow.BoolParam,
        float: flow.FloatParam
    }

    value_type = type(value)

    if value_type in cast_dict:
        return cast_dict[value_type](value)

    return flow.Param(value)


def convert_dict_to_flow_tree(name, dic):
    """
    Converts a dictionary to a Flow class hierarchy

    Example:
        dic = {
          "root": {
            "integer": 0,
            "custom_type": CustomChoiceValue
          }
        }

        convert_dict_to_flow_tree("CustomParameters", dic)

        class CustomParameters:
          root = flow.Child(<type root>)

        class parent:
          integer = flow.IntParam(0)
          custom_type = flow.Param(CustomChoiceValue)
    """
    props = {}

    for key, value in dic.items():
        if type(value) is dict:
            props[key] = convert_dict_to_flow_tree(key, value)
        else:
            if isinstance(value, type) and issubclass(value, flow.values.Value):
                props[key] = flow.Param(None, value)
            else:
                props[key] = convert_to_flow_param(value)

    return flow.Child(type(name, (flow.Object,), props))
