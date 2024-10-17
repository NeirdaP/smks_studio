"""
Kabaret Flow override

This module contains some Relations, basic Action/Object, and an override of flow.Object
"""
import json
import logging
import os
import re
import tempfile

import time
from typing import TypeVar

import six
from kabaret import flow
from smks_kabaret.utils import copy_param
from smks_studio.utils.color import (
    GREEN_BUTTON_COLOR, RED_BUTTON_COLOR,
    ORANGE_BUTTON_COLOR, GRAY_BUTTON_COLOR
)

CAP_MATCHER = re.compile('[A-Z][^A-Z]*')

T = TypeVar('T')


class VirtualChild(flow.Child):
    """
    Child of which related_type can be overridden anytime
    """

    @classmethod
    def type_relation_name(cls, name):
        return "_%s_TYPE_" % name.upper()

    @classmethod
    def override_child_type(cls, child, new_type):
        """
        This function change the related_type of a VirtualChild
        Example usage:: `VirtualChild.override_child_type(self.my_virtual_child, CustomObject)`
        """
        child_name = child.name()
        parent = child._mng.parent
        type_relation_name = VirtualChild.type_relation_name(child_name)
        try:
            type_name = parent._mng.get_existing_child(type_relation_name)
        except flow.MissingChildError:
            type_name = flow.values.StringValue(parent, type_relation_name)

        if issubclass(new_type, flow.Object):
            object_type = new_type
            new_type = new_type.__module__ + '.' + new_type.__name__
            if 'flow.organ.action.' in new_type:  # workaround for kabaret refactor transition
                new_type.replace('flow.organ.action.', 'flow.common.action.')
        else:
            object_type = parent._mng.qualified_type_name_to_type(type_name.get())

        if new_type == type_name.get():
            return

        relations = parent._mng.relations()
        relation = [rel for rel in relations if rel.name == child_name][0]
        if relation.related_type:
            if not issubclass(object_type, relation.related_type):
                raise RuntimeError("Cannot cast %s from %r into %r" % (child.oid(), relation.related_type, new_type))

        type_name.set(new_type)

        try:
            parent._mng.destroy_child(child_name)
        except flow.MissingChildError:
            pass

    def _create_object(self, parent):
        type_relation_name = self.type_relation_name(self.name)
        try:
            type_name = parent._mng.get_existing_child(type_relation_name)
        except flow.MissingChildError:
            type_name = flow.values.StringValue(parent, type_relation_name)

        try:
            object_type = parent._mng.qualified_type_name_to_type(type_name.get())
        except:
            object_type = self.related_type

        try:
            related = object_type(parent, self.name)
        except Exception as e:
            logger = logging.getLogger("kabaret.flow")
            logger.error(
                "Creating related object: {}({}, {}), {}".format(
                    object_type.__name__, parent.oid(), self.name, e
                )
            )

            logger.error(str(e))
            raise
        return related


def indexed_relation(relation, index):
    relation.index = index
    return relation


class HelpAction(flow.Action):
    ICON = "help"

    _parent = flow.Parent()

    def allow_context(self, context):
        if context and "sub" in context.rsplit('.', 1)[-1]:
            return False
        try:
            if self._parent.HELP_LINK is not None:
                return True
        except AttributeError:
            return False
        else:
            return False  # bool(self._parent.__doc__)

    def doc_link(self):
        class_ = self._parent.__class__
        return "https://smks.gitlab.io/smks_studio/%s/.%s.html" % \
               (class_.__module__.replace('.', '/'), class_.__name__)

    def _fill_ui(self, ui):
        super(HelpAction, self)._fill_ui(ui)
        if ui.get("tooltip") is None:
            if self._parent.HELP_LINK is not None:
                ui["tooltip"] = self._parent.HELP_LINK
            elif self._parent.__doc__:
                ui["tooltip"] = self.doc_link()

    def needs_dialog(self):
        return False

    def run(self, button):
        if self._parent.HELP_LINK is not None:
            os.startfile(self._parent.HELP_LINK)
        elif self._parent.__doc__:
            os.startfile(self.doc_link())


class SmksObjectType(flow.object.ObjectType):

    def __new__(cls, class_name, bases, class_dict):
        relations = []
        for base in bases:
            try:
                base_relations = base._relations
            except AttributeError:
                pass
            else:
                relations.extend([rel for rel in base_relations if rel.name not in class_dict])

        relation_index = len(relations)
        relations_doc = []  # ['\n:Relation:']
        relations_by_type = dict()

        for name, o in class_dict.items():
            if isinstance(o, flow.relations._Relation):
                if not o.index:
                    o.index = relation_index
                relation_index += 1

                if name.startswith("_"):
                    continue

                type = o.__class__.__name__
                if type not in relations_by_type:
                    relations_by_type[type] = []
                o.name = name
                relations_by_type[type].append(o)

        for type, rels in relations_by_type.items():
            documented_relations = []
            for rel in rels:
                doc = ""
                try:
                    doc = rel._ui.get("tooltip") or ""
                except AttributeError:
                    pass
                try:
                    doc = ':py:class:`{}.{}`\n\n{}'.format(
                        rel.related_type.__module__, rel.related_type.__name__, doc
                    )
                except AttributeError:
                    pass
                if doc and rel.name:
                    rel.__doc__ = "type: :py:class:`{}`".format(rel.related_type.__name__)
                    rel_full_name = "{}.{}.{}".format(
                        class_dict.get("__module__", ""), class_name, rel.name
                    )
                    documented_relations.append(
                        ":py:attr:`{} <{}>`".format(rel.name, rel_full_name)
                    )
            if documented_relations:
                relations_doc.append(
                    "\n\t**{}s** {}".format(type, ", ".join(documented_relations))
                )

        doc = class_dict.get("__doc__", '')
        if relations_doc:
            doc = "Relations\n---------\n{}\n\n" \
                  "Docs\n-----\n{}\n".format("\n".join(relations_doc), doc)
        class_dict["__doc__"] = doc

        instance = super(SmksObjectType, cls).__new__(cls, class_name, bases, class_dict)
        return instance


class SmksDocumented(six.with_metaclass(flow.object.ObjectType, object)):
    HELP_LINK = None

    help__ = flow.Child(HelpAction).ui(label="Help")

    def __init__(self, *args, **kwargs):
        super(SmksDocumented, self).__init__(*args, **kwargs)


class EditMonkeyPatch(flow.Action):
    """
    Modify Workflow/Dataflow by adding code to Kabaret
    """

    ICON = "monkey_patch"
    SEPARATOR = '\n\n\n# Code Start\n'
    HELP_LINK = "https://smks.gitlab.io/smks_studio/smks_studio/flow/organ/project/monkey_patch.html"

    _object = flow.Parent()

    help__ = indexed_relation(flow.Child(HelpAction), 1).ui(label="Help")

    code = flow.Param("").ui(editor="textarea")

    CANCEL, EDIT, OK = "Cancel", "Edit", "Patch !"

    def __init__(self, parent, name):
        super(EditMonkeyPatch, self).__init__(parent, name)
        self._temp_script = ''
        self._process = None
        self._watch_thread = None

    def _fill_ui(self, ui):
        ui["tooltip"] = self.__doc__

    def allow_context(self, context):
        from smks_kabaret.flow.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return False
        return UserType.get_level_of(current_user["type"]) >= UserType.get_level_of(UserType.TD)

    def needs_dialog(self):
        return True

    def run_script_editor(self):
        import subprocess
        import threading

        from smks_studio.flow.common.action.edit_action import SublimeTextEditor
        editor = SublimeTextEditor.get_default_executable()

        if self._process and self._process.poll() is None:
            subprocess.Popen([editor, self._temp_script])
            return

        if self._watch_thread:
            self._watch_thread.join()
        _process = subprocess.Popen([editor, "-w", self._temp_script])
        self._process = _process
        self._watch_thread = threading.Thread(target=self.watch_process)
        self._watch_thread.start()

    def stop_process(self):
        import subprocess

        from smks_studio.flow.common.action.edit_action import SublimeTextEditor
        editor = SublimeTextEditor.get_default_executable()

        if self._process and self._process.poll() is None:
            subprocess.Popen([editor, "--command", "openInCurrentTab %s" % self._temp_script]).wait()
            subprocess.Popen([editor, "--command", "close"]).wait()
            self._process = None
            self._watch_thread.join()

    def watch_process(self):
        import time
        from smks_studio.utils.file import file_modification_date
        last_update = file_modification_date(self._temp_script)

        while self._process and self._process.poll() is None:
            update = file_modification_date(self._temp_script)
            if update > last_update + 0.5:
                last_update = update
                self.update_code_from_editor()
            time.sleep(1)

        if file_modification_date(self._temp_script) > last_update + 0.5:
            self.update_code_from_editor()
        self._process = None

    def update_code_from_editor(self):
        with open(self._temp_script) as fd:
            code = fd.read().split(self.SEPARATOR, 1)[-1]
        self.code.set(code)
        return code

    def get_buttons(self):
        import tempfile

        patch = self.root().project().get_object_monkey_patch(self._object)
        self.code.set(patch)

        if not self._process:
            if not patch:
                patch = 'print ("%s say \\"Yolo World\\"" % self.oid())'
            script_file = tempfile.NamedTemporaryFile("w", suffix='.py', delete=False)
            with open(os.path.join(os.path.dirname(__file__), "monkey_patch_example.py")) as example:
                script_file.write('"""\n\tExample:\n%s\n"""\n%s%s' % (example.read(), self.SEPARATOR, patch))
            script_file.close()
            self._temp_script = script_file.name
            self.run_script_editor()

        return [self.CANCEL, self.EDIT, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return

        if button is self.EDIT:
            self.run_script_editor()
            return self.get_result(close=False)

        if self._process:
            code = self.update_code_from_editor()
        else:
            code = self.code.get()

        try:
            _locals = locals()
            _locals["self"] = self._object
            six.exec_(code, globals(), _locals)
        except Exception as e:
            import traceback
            logging.getLogger("kabaret.smks_kabaret").error(traceback.format_exc())
            return self.get_result(close=False)
        else:
            self.root().project().set_object_monkey_patch(self._object, code)
            if self._watch_thread:
                self.stop_process()
            os.remove(self._temp_script)
            self._temp_script = ''


class SmksObject(six.with_metaclass(SmksObjectType, flow.Object, SmksDocumented)):
    """
    Override of flow.Object which contain Help and Monkey patch actions
    """
    USER_RESTRICTION = None

    _BACKUP = dict(LAST_SAVE=0.0)  # type: dict[str, float|str]
    """dict to backup deleted data in case of..."""

    # not used for now
    # with flow.group("Tech"):
    #     monkey_patch = indexed_relation(flow.Child(EditMonkeyPatch), 50).ui(label="Monkey Patch...")

    help__ = indexed_relation(flow.Child(HelpAction), 1).ui(label="Help", hidden=True)
    _DERIVED = []  # for with_default_values()

    def __init__(self, parent, name):
        super(SmksObject, self).__init__(parent, name)
        self._logger = None
        # self._execute_monkey_patch()
        if len(SmksObject._BACKUP) > 5 and time.time() - SmksObject._BACKUP["LAST_SAVE"] > 60:
            self._save_backup()

    def __del__(self):
        if len(SmksObject._BACKUP) > 5 and time.time() - SmksObject._BACKUP["LAST_SAVE"] > 60:
            self._save_backup()

    @classmethod
    def backup(cls, key, value):
        SmksObject._BACKUP[key] = repr(value)

    @classmethod
    def _save_backup(cls):
        backup_file = os.path.join(
            tempfile.gettempdir(), "backup_kabaret_{}_.json".format(time.time())
        )
        with open(backup_file, 'w') as fp:
            json.dump(dict(SmksObject._BACKUP), fp)
        SmksObject._BACKUP["LAST_SAVE"] = time.time()

    @classmethod
    def with_default_values(cls, class_suffix=None, **values):
        bases = [cls] + list(cls.__bases__)
        attributes = dict()
        for rel in cls.__dict__:
            try:
                default_value = values[rel]
            except KeyError:
                continue
            rel = getattr(cls, rel)
            if isinstance(rel, flow.relations.Param):
                attributes[rel.name] = copy_param(rel, default_value=default_value)

        class_suffix = class_suffix or str(len(cls._DERIVED) + 1)
        new_class = type(
            cls.__name__ + class_suffix, tuple(bases), attributes
        )

        cls._DERIVED.append(new_class)
        return new_class

    def get_global_resources(self):
        """
        Returns the global resource project instance
        """
        from smks_studio.flow.global_resources import GlobalResourcesProject
        return self.root().session().get_actor("Flow").get_object(
            GlobalResourcesProject.NAME
        )

    def _execute_monkey_patch(self):
        try:
            monkey_override = self.root().project().get_object_monkey_patch(self)
        except Exception as e:
            pass
        else:
            if monkey_override:
                locals_dict = locals()
                locals_dict["self"] = self
                try:
                    six.exec_(monkey_override, globals(), locals_dict)
                except Exception:
                    import traceback
                    traceback.print_exc()

    def _destroy(self):
        for rel in self._mng.relations():
            if isinstance(rel, flow.Parent):
                continue
            try:
                child = getattr(self, rel.name)
            except Exception:
                continue
            if isinstance(child, SmksObject) or isinstance(child, SmksAction) or isinstance(child, SmksMap):
                logging.getLogger("kabaret.smks_studio").debug("DEL %s" % rel.name)
                child._destroy()
            elif isinstance(child, flow.values.Value):
                logging.getLogger("kabaret.smks_studio").debug("DEL %s" % rel.name)
                try:
                    SmksObject.backup(child.oid(), child.get())
                except Exception as e:
                    self.logger.debug(str(e))
                child._mng.value_store.delete(child.oid())

    def __repr__(self):
        return "%s <%s>" % (self.__class__.__name__, self.name())

    def __hash__(self):
        """
        Process a unique id from oid (Object ID)
        """
        import hashlib
        hash_object = hashlib.md5(self.oid().encode())
        return int(hash_object.hexdigest(), 16)

    @property
    def logger(self):
        """
        property which return a logger with a name depending on the module
        :rtype: logging.Logger
        """
        if not self._logger:
            module = self.__module__
            self._logger = logging.getLogger(
                "kabaret." + module
            )
        return self._logger

    def hex_hash(self):
        """
        Process a unique id from oid (Object ID) as string
        """
        import hashlib
        hash_object = hashlib.md5(self.oid().encode())
        return hash_object.hexdigest()

    def unit_test(self):
        """
        Should be implemented in subclasses to check the efficiency of the object
        """
        return

    def find_closest_parent_of_type(self, parent_type):
        """
        Recursively finds the closest parent of the specified type in the flow hierarchy
        Useful to reuse components in different depth so that you can still get the same parent

        object_types can be a single type or a tuple of types
        :param Iterable[type[T]]|type[T] parent_type:
        :rtype: T
        """
        current = self
        parent = current._mng.parent

        if parent:
            if isinstance(parent, parent_type):
                return parent
            return parent.find_closest_parent_of_type(parent_type)

        return None

    def find_child_of_type(self, child_type, recursive=True):
        """
        find a child of this type
        :param Iterable[type[T]]|type[T] child_type:
        :param bool recursive:
        :rtype: T|None
        """
        for rel in self._mng.relations():
            if not isinstance(rel, flow.Child) and not isinstance(rel, flow.Param):
                continue
            if not issubclass(rel.related_type, child_type):
                continue
            child = getattr(self, rel.name)
            if isinstance(child, child_type):
                return child
        if not recursive:
            return None
        for rel in self._mng.relations():
            if not isinstance(rel, flow.Child) and not isinstance(rel, flow.Param):
                continue
            child = getattr(self, rel.name)
            try:
                child.find_child_of_type
            except AttributeError:
                continue
            else:
                sub_child = child.find_child_of_type(child_type)
                if sub_child:
                    return sub_child
        return None

    def add_relation(self, name, relation):
        """
        Add a new relation
        """
        relation = relation
        relation.name = name
        self._relations = list(self._relations)
        self._relations.append(relation)
        setattr(self, name, relation._create_object(self))

    def set_relation(self, name, new_relation):
        """
        Override an existing relation
        """
        new_relation.name = name
        try:
            del self._mng.children[name]
        except:
            pass
        _new_relations = []
        added = False
        for relation in self._relations:
            if relation.name == name:
                _new_relations.append(new_relation)
                added = True
            else:
                _new_relations.append(relation)
        if not added:
            _new_relations.append(new_relation)
        self._relations = _new_relations
        setattr(self, name, new_relation._create_object(self))

    def set_method(self, name, function):
        """
        Override an existing method
        """
        import types
        setattr(self, name, types.MethodType(function, self))

    def get_child_relative_oid(self, relation):
        """
        Used in combination with :py:class:`smks_kabaret.flow.SmksRelative`, it allows to
        reference another existing flow object as a child of this one

        :param relation: the relation which will reference to the object
        :return: the oid of the referenced object
        :rtype: None|str
        """
        raise NotImplementedError()

    def get_report(self):
        """
        Function used for InGrid formatting
        """
        return self.summary()

    def get_ui_icon(self):
        ui = dict()
        self._fill_ui(ui)
        return ui.get("icon", "") or self.ICON

    def _fill_ui(self, ui):
        from smks_kabaret.flow.user import UserType

        ui["icon"] = self.ICON
        if self.USER_RESTRICTION and not ui.get("hidden"):
            try:
                current_user = self.root().session().cmds.Flow.current_user()
            except AttributeError:
                return False
            ui["hidden"] = UserType.get_level_of(current_user["type"]) < UserType.get_level_of(self.USER_RESTRICTION)


class SmksAction(six.with_metaclass(SmksObjectType, flow.Action, SmksDocumented)):
    """
    Override of flow.Action
    If you use this class, you can define DEFAULT_MESSAGE, CANCEL and OK attributes to have default
    behavior for Action (you don't have to implements needs_dialog and get_buttons)
    if DEFAULT_MESSAGE is not empty, the action will use a dialog
    Use USER_RESTRICTION to restrict action to a certain type of user (e.g. USER_RESTRICTION = UserType.LEAD_ARTIST)

    """
    CANCEL, OK = "Cancel", "Run"
    DEFAULT_MESSAGE = ''
    USER_RESTRICTION = None

    help__ = indexed_relation(flow.Child(HelpAction), 1).ui(label="Help", hidden=True)

    message = flow.SessionParam()\
        .ui(editor='label', wrap=True)\
        .ui(editable=False, label='', tooltip='')

    _post_action_message = flow.SessionParam("")\
        .ui(editor='label', wrap=True)\
        .ui(editable=False, label='', tooltip='')

    @classmethod
    def make_button(cls, run_oid="run", button_text="Run", button_icon="",
                    button_background="", button_foreground=""):
        """
        :param str run_oid:
        :param str button_text:
        :param str button_background:
        :param str button_foreground:
        :param str|[str,str] button_icon:
        :return: dict of these keys
        """
        return dict(
            run_oid=run_oid,
            text=button_text,
            background=button_background,
            foreground=button_foreground,
            icon=button_icon
        )

    @classmethod
    def make_warning_button(cls, run_oid="run", button_text="Run", button_icon=""):
        """
        :param str run_oid:
        :param str button_text:
        :param str|[str,str] button_icon:
        :return: dict of these keys
        """
        from smks_studio.utils.color import ORANGE_BUTTON_COLOR
        return dict(
            run_oid=run_oid,
            text=button_text,
            background=ORANGE_BUTTON_COLOR,
            foreground="white",
            icon=button_icon
        )

    def __init__(self, parent, name):
        super(SmksAction, self).__init__(parent, name)
        self._logger = None
        self._original_get_buttons = self.get_buttons
        self.get_buttons = lambda: self._buttons_wrapper(self._original_get_buttons())
        self._need_dialog_by_default = False

    def find_child_of_type(self, child_type, recursive=True):
        """
        find a child of this type
        :param T child_type:
        :param bool recursive:
        :rtype: T|None
        """
        for rel in self._mng.relations():
            if not isinstance(rel, flow.Child) and not isinstance(rel, flow.Param):
                continue
            if not issubclass(rel.related_type, child_type):
                continue
            child = getattr(self, rel.name)
            if isinstance(child, child_type):
                return child
        if not recursive:
            return None
        for rel in self._mng.relations():
            if not isinstance(rel, flow.Child) and not isinstance(rel, flow.Param):
                continue
            child = getattr(self, rel.name)
            try:
                child.find_child_of_type
            except AttributeError:
                continue
            else:
                sub_child = child.find_child_of_type(child_type)
                if sub_child:
                    return sub_child
        return None

    def _buttons_wrapper(self, buttons):
        new_buttons = []
        green_words = [
            "add", "valid", "run", "init", "build", "submit", "update"
        ]
        red_words = [
            "remove", "delete", "clear"
        ]
        warning_words = [
            "override"
        ]
        for button in buttons:
            if isinstance(button, dict):
                new_buttons.append(button)
            elif button == self.CANCEL:
                new_buttons.append(self.make_button(
                    run_oid="", button_text=button, button_background=GRAY_BUTTON_COLOR,
                ))
            elif any(word in button.lower() for word in green_words):
                new_buttons.append(self.make_button(
                    button_text=button, button_background=GREEN_BUTTON_COLOR,
                    button_foreground="white"
                ))
            elif any(word in button.lower() for word in red_words):
                new_buttons.append(self.make_button(
                    button_text=button, button_background=RED_BUTTON_COLOR,
                    button_foreground="white"
                ))
            elif any(word in button.lower() for word in warning_words):
                new_buttons.append(self.make_button(
                    button_text=button, button_background=ORANGE_BUTTON_COLOR,
                    button_foreground="white"
                ))
            else:
                new_buttons.append(self.make_button(button_text=button))

        if len(buttons) > 1 and self.ICON != "action":
            ui = dict()
            self._fill_ui(ui)
            icon = ui.get("icon") or self.ICON
            if not new_buttons[-1].get("icon"):
                new_buttons[-1]["icon"] = icon

        return new_buttons

    @property
    def logger(self):
        if not self._logger:
            module = self.__module__
            self._logger = logging.getLogger(
                "kabaret." + module
            )
        return self._logger

    def allow_context(self, context):
        from smks_kabaret.flow.user import UserType

        if context and "sub" in context.rsplit('.', 1)[-1]:
            return False

        if context and ">" in context:  # disable value actions displayed in parents
            return False

        if self.USER_RESTRICTION:
            try:
                current_user = self.root().session().cmds.Flow.current_user()
            except AttributeError:
                return False
            return UserType.get_level_of(current_user["type"]) >= UserType.get_level_of(self.USER_RESTRICTION)
        self._need_dialog_by_default = self.needs_dialog()
        return True

    def _destroy(self):
        """
        remove from the database the keys of this object
        """
        for rel in self._mng.relations():
            if isinstance(rel, flow.Parent):
                continue
            try:
                child = getattr(self, rel.name)
            except Exception:
                continue
            if isinstance(child, SmksObject) or isinstance(child, SmksAction) or isinstance(child, SmksMap):
                logging.getLogger("kabaret.smks_studio").debug("DEL %s" % rel.name)
                child._destroy()
            elif isinstance(child, flow.values.Value):
                logging.getLogger("kabaret.smks_studio").debug("DEL %s" % rel.name)
                try:
                    SmksObject.backup(child.oid(), child.get())
                except Exception as e:
                    self.logger.debug(str(e))
                child._mng.value_store.delete(child.oid())

    def needs_dialog(self):
        self._post_action_message.set("")
        return bool(self.DEFAULT_MESSAGE)

    def unit_test(self):
        raise NotImplementedError()

    def get_buttons(self):
        self._post_action_message.set("")
        if self.DEFAULT_MESSAGE:
            self.message.set(self.DEFAULT_MESSAGE)
        return [self.CANCEL, self.OK]

    def get_ui_icon(self):
        ui = dict()
        self._fill_ui(ui)
        return ui.get("icon", "") or self.ICON

    def _fill_ui(self, ui):
        """
        Define a default style
        use a "delete" icon if the action's name reference to an act of deletion ('remove, "delete")
        make a tooltip from the `action_brief` method
        if the action needs a dialog, it adds '...' to the label
        """
        super(SmksAction, self)._fill_ui(ui)

        icon = ui.get("icon", "")
        if not icon or icon == "action":
            name = self.name()
            if "remove" in name or "delete" in name:
                ui["icon"] = "delete"
            if "clean" in name or "clear" in name:
                ui["icon"] = "clean"
            if "add" in name or "create" in name:
                ui["icon"] = "add"

        if ui.get("tooltip") is None:
            ui["tooltip"] = self.action_brief()

        if ui.get("label") is None and self._need_dialog_by_default:
            title = self.name().rsplit('.', 1)[-1].replace("_", ' ')
            titles = CAP_MATCHER.findall(title)
            if titles:
                title = ' '.join(titles)
            ui["label"] = title.title() + '...'

    def action_brief(self):
        """
        :return: a string describing what's the purpose of the action, by default, it returns the action
        docstring
        """
        if self.__class__.__doc__:
            return self.__class__.__doc__.split('Relations\n')[0]
        return ""

    def set_error_message(self, message):
        """
        set a formatted string to the `message` param
        """
        from smks_studio.utils.html_parse import error_message
        self._post_action_message.set(error_message(message) if message else "")
        return self.get_result(close=False)

    def set_warning_message(self, message, solution=""):
        """
        set a formatted string to the `message` param
        you can set a second parameter to indicate how to tackle the warning
        """
        from smks_studio.utils.html_parse import warning_message
        if message:
            message = "%s<br/><b>%s</b>" % (warning_message(message), solution)
        self._post_action_message.set(message)

    def set_success_message(self, message, solution=""):
        """
        set a formatted string to the `message` param
        you can set a second parameter to indicate how to tackle the warning
        """
        from smks_studio.utils.html_parse import success_message
        if message:
            message = "%s<br/><b>%s</b>" % (success_message(message), solution)
        self._post_action_message.set(message)


class AddItemAction(flow.Action):
    _map = flow.Parent()

    new_name = flow.Param()

    ICON = "add"
    CANCEL, OK = "Cancel", "Ok"

    def _fill_ui(self, ui):
        from smks_studio.utils.python.string import titlelized

        super(AddItemAction, self)._fill_ui(ui)
        ui["label"] = "Add New %s" % titlelized(self._map.mapped_type().__name__)

    def allow_context(self, context):
        return self._map.allow_default_add_action()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return [self.CANCEL, self.OK]

    def run(self, button):
        if button is self.CANCEL:
            return
        self._map.add(self.new_name.get())
        self._map.touch()


class GenericRemoveFromMapAction(SmksAction):
    """
    Add this action as child on any SmksMap item and it will provide a Remove action
    """
    _item = flow.Parent(1)
    _map = flow.Parent(2)  # type: SmksMap

    OK = "Remove"
    DEFAULT_MESSAGE = "Remove this item?"

    def needs_dialog(self):
        return True

    def run(self, button):
        if button is self.CANCEL:
            return

        # Save it here because it will no longer exist
        map = self._map
        self._map.remove(self._item.name())

        # Update the view
        map.touch()


class SmksMap(six.with_metaclass(SmksObjectType, flow.Map, SmksDocumented)):
    USER_RESTRICTION = None

    add_action = flow.Child(AddItemAction)  # type: AddItemAction

    with flow.group("Tech"):
        monkey_patch = flow.Child(EditMonkeyPatch).ui(label="Monkey Patch...")

    def __init__(self, parent, name):
        super(SmksMap, self).__init__(parent, name)
        self._logger = None
        try:
            monkey_override = self.root().project().get_object_monkey_patch(self)
        except Exception as e:
            pass
        else:
            if monkey_override:
                locals_dict = locals()
                locals_dict["self"] = self
                try:
                    six.exec_(monkey_override, globals(), locals_dict)
                except Exception:
                    import traceback
                    traceback.print_exc()

    @property
    def logger(self):
        """
        property which return a logger with a name depending on the module
        :rtype: logging.Logger
        """
        if not self._logger:
            module = self.__module__
            self._logger = logging.getLogger(
                "kabaret." + module
            )
        return self._logger

    def _item_cmp(self, name1, name2):
        return name1.__cmp__(name2)

    def allow_default_add_action(self):
        return False

    def unit_test(self):
        raise NotImplementedError()

    def _destroy(self):
        self.clear()

        for rel in self._mng.relations():
            if isinstance(rel, flow.Parent):
                continue
            try:
                child = getattr(self, rel.name)
            except Exception:
                continue
            if isinstance(child, SmksObject) or isinstance(child, SmksAction) or isinstance(child, SmksMap):
                logging.getLogger("kabaret.smks_studio").debug("DEL %s" % rel.name)
                child._destroy()
            elif isinstance(child, flow.values.Value):
                logging.getLogger("kabaret.smks_studio").debug("DEL %s" % rel.name)
                try:
                    SmksObject.backup(child.oid(), child.get())
                except Exception as e:
                    self.logger.debug(str(e))
                child._mng.value_store.delete(child.oid())

    def remove(self, name):
        object = self.get_mapped(name)
        try:
            object._destroy()
        except AttributeError:
            pass
        self.touch()
        super(SmksMap, self).remove(name)

    def empty(self):
        """
        Remove all elements but do not destroy them
        """

        try:
            SmksObject.backup(self._mapped_names.oid(), self._mapped_names.get())
        except Exception as e:
            self.logger.debug(str(e))
        self._mapped_names._mng.value_store.delete(self._mapped_names.oid())
        try:
            SmksObject.backup(self._mapped_types.oid(), self._mapped_types.get())
        except Exception as e:
            self.logger.debug(str(e))
        self._mapped_types._mng.value_store.delete(self._mapped_types.oid())

    def clear(self):
        '''
        Remove all Objects from the Map.
        '''
        items = self.mapped_items()

        self.empty()

        for item in items:
            if isinstance(item, SmksObject) or isinstance(item, SmksAction) or isinstance(item, SmksMap):
                item._destroy()
            try:
                self._mng.destroy_child(item.name())
            except flow.MissingChildError:
                pass

    def _filter_item(self, item_name, filters, extra_filters):
        """
        return the corresponding item if it match to the filters, else return None
        :param item_name:
        :param (list) filters: list of string filtering the name
        :param (dict) extra_filters: extra dict defined by rows_extra_filters method
        :return:
        """
        if not filters or '*' in filters or all(filter in item_name.lower() for filter in filters):
            return self.get_mapped(item_name)
        return None

    def rows_extra_filters(self):
        """
        Define filters according to some custom Param
        """
        return dict()

    def rows(self, filter='', page_size=None):
        page_num = self.current_page_num()
        page_size = page_size or self.page_size()
        filters = str(filter).lower().split(' ')
        extra_filters = self.rows_extra_filters()
        map_length = len(self)
        count = 0

        if '*' in filters:
            page_size = None

        i = 0

        if page_size:
            while count < page_size:
                if page_num * page_size > map_length:
                    return
                for name in self.mapped_names(page_num, page_size):
                    item = self._filter_item(name, filters, extra_filters)
                    if item:
                        yield self.row(item)
                        count += 1
                    elif i % 5 == 0:
                        yield '', None
                    i += 1
                page_num += 1
        else:
            for name in self.mapped_names(page_num, page_size):
                item = self._filter_item(name, filters, extra_filters)
                if item:
                    yield self.row(item)
                elif i % 5 == 0:
                    yield '', None
                i += 1

    def change_type(self, mapped_name, object_type):
        mapped_names = []
        if mapped_name:
            mapped_name = mapped_name.replace(".", "_").replace(" ", "_")
            if not self._mapped_types.has_key(mapped_name):
                raise ValueError("Cannot find %r in %r" % (mapped_name, self.oid()))
            mapped_names = [mapped_name]
        else:
            mapped_names = self.mapped_names()
        qualified_type_name = self._mng.get_qualified_type_name(object_type) if object_type else ''
        for name in mapped_names:
            if name in self._mng.children:
                del self._mng.children[name]
            if self._mapped_types.get_key(name) != qualified_type_name:
                self._mapped_types.set_key(name, qualified_type_name)

    def get_mapped_type(self, mapped_name):
        """
        new public method to get an item type and keep this method for compatibility with flow.Map
        To change its behavior, override the get_mapped_type method rather than this one
        """
        mapped_name = mapped_name.replace(".", "_").replace(" ", "_")

        try:
            object_qualified_type_name = self._mapped_types.get_key(mapped_name)
        except KeyError:
            self.logger.debug("Cannot find {} type".format(mapped_name))
            object_qualified_type_name = None
        if not object_qualified_type_name:
            return self.mapped_type()
        try:
            return super(SmksMap, self)._get_mapped_item_type(mapped_name)
        except Exception:
            import traceback
            traceback.print_exc()
        return self.mapped_type()

    def _get_mapped_item_type(self, mapped_name):
        """
        Override to make get_mapped_type() public and keep this method for compatibility with flow.Map
        To change its behavior, override the get_mapped_type method rather than this one
        """
        return self.get_mapped_type(mapped_name)

    def add_relation(self, name, relation):
        relation.name = name
        self._relations = self._relations[:]  # cannot use list.copy before 3.3
        self._relations.append(relation)
        setattr(self, name, relation._create_object(self))

    def set_relation(self, name, new_relation):
        new_relation.name = name
        try:
            del self._mng.children[name]
        except:
            pass
        _new_relations = []
        added = False
        for relation in self._relations:
            if relation.name == name:
                _new_relations.append(new_relation)
                added = True
            else:
                _new_relations.append(relation)
        if not added:
            _new_relations.append(new_relation)
        self._relations = _new_relations
        setattr(self, name, new_relation._create_object(self))

    def get_mapped(self, name):
        name = name.replace(".", "_").replace(" ", "_")
        return super(SmksMap, self).get_mapped(name)

    def has_mapped_name(self, name):
        name = name.replace(".", "_").replace(" ", "_")
        return super(SmksMap, self).has_mapped_name(name)

    @classmethod
    def _check_name(cls, name):
        """
        Check a map item name and raise an error if it's not valid

        Kabaret Map expect a name which can be a variable name because
        of historical code, we were able to do this `my_map.an_item`

        :param name:
        :raises ValueError: raise an exception if name is not valid
        """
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

            raise ValueError("Cannot add name {} due to '{}'".format(name, c))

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
        return super(SmksMap, self).add(name, object_type)

    def set_mapped_score(self, name, score):
        name = name.replace(".", "_").replace(" ", "_")
        self._mapped_names.set_score(name, score)

    def mapped_names(self, page_num=0, page_size=None):
        if page_size is not None:
            first = (page_num * page_size)
            last = first + page_size - 1
            return self._mapped_names.get_range(first, last)
        return self._mapped_names.get()

    def mapped_items(self, page_num=0, page_size=None):
        """
        Override to make items loading faster (does not check each name availability)
        """
        names = self.mapped_names(page_num, page_size)
        ret = []
        for name in names:
            try:
                ret.append(self._mng.get_existing_child(name))
            except flow.MissingChildError:
                pass  # not yet instanced
            else:
                continue
            try:
                object_type = self._get_mapped_item_type(name)
            except KeyError:
                self.logger.debug("Cannot find {} type".format(name))
                continue
            ret.append(self._create_child(name, object_type))
        return ret

    def _fill_ui(self, ui):
        from smks_kabaret.flow.user import UserType

        ui["icon"] = self.ICON
        if self.USER_RESTRICTION and not ui.get("hidden"):
            try:
                current_user = self.root().session().cmds.Flow.current_user()
            except AttributeError:
                return False
            ui["hidden"] = UserType.get_level_of(current_user["type"]) < UserType.get_level_of(self.USER_RESTRICTION)


class SmksDynamicMap(six.with_metaclass(SmksObjectType, flow.DynamicMap, SmksDocumented)):

    def _filter_item(self, item_name, filters, extra_filters):
        """
        return the corresponding item if it match to the filters, else return None
        :param item_name:
        :param (list) filters: list of string filtering the name
        :param (dict) extra_filters: extra dict defined by rows_extra_filters method
        :return:
        """
        if not filters or any(filter in item_name.lower() for filter in filters):
            return self.get_mapped(item_name)
        return None

    def rows_extra_filters(self):
        return dict()

    def rows(self, filter='', page_size=None):
        page_num = self.current_page_num()
        page_size = page_size or self.page_size()
        filters = str(filter).lower().split(' ')
        extra_filters = self.rows_extra_filters()
        map_length = len(self)
        count = 0

        if '*' in filters:
            page_size = None

        if page_size:
            while count < page_size:
                if page_num * page_size > map_length:
                    return
                for name in self.mapped_names(page_num, page_size):
                    item = self._filter_item(name, filters, extra_filters)
                    if item:
                        yield self.row(item)
                        count += 1
                page_num += 1
        else:
            for name in self.mapped_names(page_num, page_size):
                item = self._filter_item(name, filters, extra_filters)
                if item:
                    yield self.row(item)

    def unit_test(self):
        raise NotImplementedError()


class RemoveMapItemAction(SmksAction):
    _item = flow.Parent()
    _map = flow.Parent(2)

    DEFAULT_MESSAGE = 'You are about to remove {} from {}'
    OK = "Remove !"

    def get_buttons(self):
        buttons = super(RemoveMapItemAction, self).get_buttons()
        self.message.set(self.DEFAULT_MESSAGE.format(self._item.name(), self._map.name()))
        return buttons

    def run(self, button):
        if button is self.CANCEL:
            return

        map = self._map  # store it because the relation will no longer be valid after remove!
        map.remove(self._item.name())
        map.touch()


def _smks_ref(ref_type):
    class SmksRef(flow.values.Ref):

        def __init__(self, parent, name):
            super(SmksRef, self).__init__(parent, name)
            self._ref_type = ref_type

        def get(self):
            source_oid = self.get_source_oid()
            if self.source_object is None or self.source_object.oid() != source_oid:
                if source_oid is None:
                    return None
                project_name = source_oid.split('/', 2)[1]
                project = self.root().project()
                if project.name() == project_name:
                    root = self
                else:
                    # Cross Project reference
                    root = self.root().session().get_actor("Flow").get_project_root(project_name)
                try:
                    self.source_object = root._mng.get_object(source_oid)
                except (flow.MissingChildError, flow.MissingRelationError):
                    logging.getLogger("kabaret.smks_studio.flow").debug(
                        "The reference %s does not exist anymore" % source_oid
                    )
                    return None

            return self.source_object

        def _assert_source_compatible(self, object):
            return True

        def _validate_source_object(self, source_object):
            if source_object is not None:
                if self._ref_type is not None and not isinstance(source_object, self._ref_type):
                    raise flow.RefSourceTypeError('This is not a %s' % self._ref_type.__name__)
            return source_object

    return SmksRef


class SmksConnection(flow.Connection):

    def __init__(self, related_type=None, ref_type=None):
        super(SmksConnection, self).__init__(ref_type=ref_type or _smks_ref(related_type))


class SmksRelative(flow.Relative):
    """
    Override of flow.Relative which asks parent for the object to reference
    Implements get_child_relative_oid in parent to make this relation works
    get_child_relative_oid should take this relation as parameter and
    should return the oid of the referenced object (this oid can be relative to itself)

    class MyFlowObject(flow.Object):
         child = flow.Child(CustomObject)
         mirror = SmksRelative()

         def get_child_relative_oid(self, relation):
             if relation is MyFlowObject.mirror:
                 # be sure to use correctly class attributes cause it refer to the Relation
                 return self.child.real_action.oid()
    """
    _cache_dict = dict()

    def __init__(self, cached=True, default_type=flow.Object):
        """
        :param cached: if True, store once the relative oid and will not recompute the
        get_child_relative_oid from parent
        """
        super(SmksRelative, self).__init__(None)
        self._cached = cached
        self.related_type = default_type

    def get_relative_oid(self, owner):
        oid = '{}/{}'.format(owner.oid(), self.name)
        if oid in self._cache_dict and self._cached:
            return self._cache_dict[oid]

        try:
            self._relative_oid = owner.get_child_relative_oid(self)
        except (AttributeError, NotImplementedError) as e:
            import traceback
            traceback.print_exc()
            raise NotImplementedError("Please implement get_child_relative_oid in {}\n"
                                      "def get_child_relative_oid(self, relation): -> str\n"
                                      "({})".format(owner, e))
        if isinstance(self._relative_oid, flow.Object):
            self._relative_oid = self._relative_oid.oid()
        if self._cached:
            self._cache_dict[oid] = self._relative_oid
        return self._relative_oid

    def get_ui(self, of=None):
        ui = dict()
        if of is not None:
            related = self.__get__(of)
            if related:
                if not ui.get("icon"):
                    ui["icon"] = related.ICON
                related._fill_ui(ui)
        for key, value in self._ui.items():
            if value:
                ui[key] = value
        return ui


class SetMapItemAsDefault(SmksAction):
    """
    Action to set as default an item of a map.
    All items of the map must inherit from DefaultMapItem
    """
    ICON = 'check'

    parent_item = flow.Parent()
    parent_map = flow.Parent(2)

    def run(self, button):
        try:
            self.parent_item.is_default.set(True)
            self.parent_map.touch()
        except NotImplementedError:
            raise TypeError(
                f"Item {self.parent_item} must be inheriting from {DefaultMapItem.__name__} to be set as default.")
        return super(SetMapItemAsDefault, self).run(button)


class DefaultMapItem(flow.Object):
    """
    Inherit this to be able to set an item of a map as default (you can mix it with other things)
    All items of the map this item is contained
    must be inheriting from DefaultMapItem (in case you have multiple types in your map)
    When an item is set as default, the is_default parameter of all other items in the map
    will be set to False
    """
    _map = flow.Parent()
    is_default = flow.BoolParam().watched().ui(editable=False)
    set_as_default = flow.Child(SetMapItemAsDefault)

    def child_value_changed(self, child_value):
        if child_value.get():
            for item in self._map.mapped_items():
                if not isinstance(item, DefaultMapItem):
                    raise TypeError(f"Item {item} must be inheriting from {self.__class__}")
                if item is not self:
                    item.is_default.set(False)


class SmksMapWithDefault(SmksMap):
    """
    Map that contains DefaultMapItems (all items must be inheriting from DefaultMapItem or be mixed with it)
    call get_default method to retrieve the default item.
    All DefaultMapItem have an "is_default" parameter and an action to set it as the default item.
    """
    def mapped_type(cls):
        return DefaultMapItem

    def get_default(self):
        for item in self.mapped_items():
            try:
                if item.is_default.get():
                    return item
            except AttributeError:
                raise AttributeError(
                    f"Could not set item {item} as default, make sure it inherits from {DefaultMapItem.__name__}"
                )

    def add(self, name, object_type=None):
        """
        Override of add to set added item to be the default one if there is no default yet
        """
        item = super().add(name, object_type)  # type: DefaultMapItem
        if not self.get_default():
            item.is_default.set(True)
        return item

    def remove(self, name):
        """
        Override of remove to set the first item to be default if there is no default anymore
        """
        super().remove(name)
        if not self.get_default():
            mapped_items = self.mapped_items()
            if mapped_items:
                mapped_items[0].is_default.set(True)

    def columns(self):
        return ["Name", "Default"]

    def _fill_row_style(self, style, item, row):
        if item.is_default.get():
            style['Default_icon'] = ('icons.flow', 'check')
