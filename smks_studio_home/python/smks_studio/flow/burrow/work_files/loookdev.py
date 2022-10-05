from kabaret import flow

from smks_studio.flow.global_resources import GlobalResourcesProject
from smks_studio.flow.supa_nexus.dpa.file.work_file import InitializeAction


class RenderSetChoices(flow.values.ChoiceValue):
    _parent = flow.Parent()
    RENDER_SET_TYPE = None

    def __init__(self, parent, name):
        super(RenderSetChoices, self).__init__(parent, name)
        self._choices = []

    def invalidate(self):
        self._choices = []

    @property
    def render_set_type(self):
        # Can be defined either by parent relation or on the class itself
        return self.RENDER_SET_TYPE or self._parent.RENDER_SET_TYPE

    def choices(self):
        if self._choices:
            return self._choices

        global_resources = self.root().session().get_actor('Flow').get_object(GlobalResourcesProject.NAME)
        render_sets = getattr(global_resources,
                              "{}_render_sets".format(self.render_set_type))

        self._choices = render_sets.mapped_names()

        # Set default value from project lookdev settings
        if not self.RENDER_SET_TYPE:
            default_value = getattr(self.root().project().settings.lookdev,
                                    "default_{}_render_set".format(self.render_set_type)).get()
            self.set_default_value(default_value)
            self.revert_to_default()

        return self._choices


def RenderSetChoicesMeta(render_set_type):
    """Dynamically creates a choice combo box of the render set type"""
    name = "{}RenderSetChoices".format(render_set_type.capitalize())
    return type(name, (RenderSetChoices,), {"RENDER_SET_TYPE": render_set_type, "ICON": render_set_type})


class InitializeLookdevAction(InitializeAction):
    """
    Generic action that initializes the lookdev
    Will fill a combo box with choices from global render sets
    """
    # Will get global resources "test_render_sets" attribute
    RENDER_SET_TYPE = "test"

    _work = flow.Parent()
    _task = flow.Parent(3)

    render_set = flow.Param(None, RenderSetChoices)  # type: RenderSetChoices

    def get_buttons(self):
        # Refresh render set choices when viewing it again
        self.render_set.invalidate()
        return super(InitializeLookdevAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return

        global_resources = self.root().session().get_actor('Flow').get_object(GlobalResourcesProject.NAME)
        render_sets = getattr(global_resources, "{}_render_sets".format(self.RENDER_SET_TYPE))
        render_set = self.render_set.get()

        self._task.inputs.add_input_from_file(render_sets[render_set], render_set)

        return super(InitializeLookdevAction, self).run(button)
