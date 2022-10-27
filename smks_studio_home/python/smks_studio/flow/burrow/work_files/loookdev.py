from kabaret import flow

from smks_studio.flow.supa_nexus.dpa.file.work_file import InitializeAction


class RenderSetChoices(flow.values.ChoiceValue):
    _turn = flow.Parent(2)
    _parent = flow.Parent()
    RENDER_SET_TYPE = None
    inherit_from_project = True
    use_default_value = True

    def __init__(self, parent, name):
        super(RenderSetChoices, self).__init__(parent, name)
        self._choices = []

    def invalidate(self):
        self._choices = []

    @property
    def render_set_type(self):
        # Use the project settings value
        if self.inherit_from_project:
            return self.root().project().settings.global_settings.main_dcc.get()

        # Can be defined either by parent relation or on the class itself
        return (self.RENDER_SET_TYPE or self._parent.RENDER_SET_TYPE).lower()

    def choices(self):
        from smks_studio.flow.global_resources import GlobalResourcesProject

        if self._choices:
            return self._choices

        global_resources = self.root().session().get_actor('Flow').get_object(GlobalResourcesProject.NAME)
        render_sets = getattr(global_resources,
                              "{}_render_sets".format(self.render_set_type.lower()))

        self._choices = render_sets.mapped_names()

        # Set default value from project lookdev settings and turn name
        if self.use_default_value and not self.RENDER_SET_TYPE:
            default_value = self.root().project().settings.lookdev.get_render_set_for(
                self._turn.name(),
                inherit_from_project=self.inherit_from_project
            )

            self.set_default_value(default_value)
            self.revert_to_default()

        return self._choices


def RenderSetChoicesMeta(render_set_type, inherit_from_project=False, use_default_value=True):
    """Dynamically creates a choice combo box of the render set type"""
    name = "{}RenderSetChoices".format(render_set_type.capitalize())

    props = {
        "RENDER_SET_TYPE": render_set_type,
        "inherit_from_project": inherit_from_project,
        "use_default_value": use_default_value
    }

    if render_set_type:
        props["ICON"] = render_set_type

    return type(name, (RenderSetChoices,), props)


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
        from smks_studio.flow.global_resources import GlobalResourcesProject

        if button is self.CANCEL:
            return

        global_resources = self.root().session().get_actor('Flow').get_object(GlobalResourcesProject.NAME)
        render_sets = getattr(global_resources, "{}_render_sets".format(self.RENDER_SET_TYPE))
        render_set = self.render_set.get()

        self._task.inputs.add_input_from_file(render_sets[render_set], render_set)

        return super(InitializeLookdevAction, self).run(button)
