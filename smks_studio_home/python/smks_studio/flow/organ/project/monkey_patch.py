"""
Monkey Patch Module
A MonkeyPatch allow to tweak any page of Kabaret. A page is an kabaret.flow.Object
(https://kabaret.readthedocs.io/en/latest/flow_reference_guide.html#object), if you monkey patch
a page, you will manipulate the corresponding object with ``self``. Once you validate the monkey patch,
the script will be executed each time you go in the page of the same type.

:Example:

This code is set on a Lighting page

.. code-block:: python

    ### Monkey patch of smks_studio.flow.organ.project.film.shot.Shot

    from kabaret import flow

    from smks_studio.flow.organ.project.film.lighting import Lighting

    class CustomLighting(Lighting):
        def hook_init_lighting(self):
            print("Yolo World %r" % self.name())

    self.set_relation("lighting", flow.Child(CustomLighting))


    ### Monkey patch of smks_studio.flow.organ.project.film.lighting.Lighting

    def my_hook(self):
        print("Yolo World %r" % self.name())

    self.set_method("hook_init_lighting", my_hook)

    def hook_maya_load(self):
        print("Loading of %r " % self.oid())

    self.set_method("on_maya_load", hook_maya_load)
"""

from smks_kabaret.flow import SmksObject

from kabaret import flow


class MonkeyOverride(flow.Object):
    overridden_class = flow.Param("").ui(editable=False)
    code = flow.Param("").ui(editor="textarea")


class MonkeyOverrides(flow.Map):

    @classmethod
    def mapped_type(cls):
        return MonkeyOverride

    @classmethod
    def get_key_from_class(cls, class_type):
        import hashlib
        name = class_type.__module__ + '.' + class_type.__name__
        m = hashlib.sha1()
        m.update(name.encode('ascii'))
        return 'O' + m.hexdigest()[:16]

    def add_override(self, class_type):
        override = self.add(self.get_key_from_class(class_type))
        override.overridden_class.set(class_type.__module__ + '.' + class_type.__name__)
        return override

    def get_override(self, class_type):
        key = self.get_key_from_class(class_type)
        if not self.has_mapped_name(key):
            return None
        return self.get_mapped(key)

    def columns(self):
        return ["Class"]

    def _fill_row_cells(self, row, item):
        row["Class"] = item.overridden_class.get()


class MonkeyPatch(SmksObject):
    ICON = 'monkey_patch'
    overrides = flow.Child(MonkeyOverrides)

    def _fill_ui(self, ui):
        from smks_studio.flow.common.user import UserType
        try:
            current_user = self.root().session().cmds.Flow.current_user()
        except AttributeError:
            return
        ui['hidden'] = UserType.get_level_of(current_user['type']) <= UserType.get_level_of(UserType.PROD)

