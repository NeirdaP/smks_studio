from kabaret import flow

from smks_studio.flow.supa_nexus.dpa.file.work_file import InitializeWorkAction


class RenderSetChoices(flow.values.ChoiceValue):
    _turn = flow.Parent(2)
    _parent = flow.Parent()

    """The RenderSet type either 'Blender' or 'Maya'"""
    RENDER_SET_TYPE = None

    """Uses the main dcc from project settings"""
    USE_PROJECT_MAIN_DCC_TYPE = True
    USE_DEFAULT_VALUE = True

    def __init__(self, parent, name):
        super(RenderSetChoices, self).__init__(parent, name)
        self._choices = []

    def invalidate(self):
        self._choices = []

    def get_render_set_type(self):
        # Use the project settings value
        if self.USE_PROJECT_MAIN_DCC_TYPE:
            return self.root().project().settings.global_settings.main_dcc.get()

        # Can be defined either by parent relation or on the class itself
        return (self.RENDER_SET_TYPE or self._parent.RENDER_SET_TYPE).lower()

    def choices(self):
        from smks_studio.flow.global_resources import GlobalResourcesProject

        if self._choices:
            return self._choices

        global_resources = self.root().session().get_actor('Flow').get_object(GlobalResourcesProject.NAME)
        render_sets = getattr(global_resources,
                              "{}_render_sets".format(self.get_render_set_type().lower()))

        self._choices = [""] + render_sets.mapped_names()
        return self._choices

    def get_render_set(self):
        from smks_studio.flow.global_resources import GlobalResourcesProject

        value = self.get()
        if not value:
            settings = self.root().project().settings
            value = settings.shading.get_render_set_for(self.name(), "maya")

        return GlobalResourcesProject.instance(self.root().session()).get_maya_render_set(value)

    def get(self):
        if not self._choices:
            self.choices()
        value = super().get()
        if value not in self._choices:
            return ""
        return value


class MayaRenderSetChoice(RenderSetChoices):
    RENDER_SET_TYPE = "Maya"


class BlenderRenderSetChoices(RenderSetChoices):
    RENDER_SET_TYPE = "Blender"


class InitializeShadingAction(InitializeWorkAction):
    """
    Generic action that initializes the shading
    Will fill a combo box with choices from global render sets
    """
    # Will get global resources "test_render_sets" attribute
    RENDER_SET_TYPE = "test"

    _work = flow.Parent()
    _task = flow.Parent(3)

    render_set = flow.Param("", RenderSetChoices)  # type: RenderSetChoices

    def get_buttons(self):
        # Refresh render set choices when viewing it again
        self.render_set.invalidate()
        return super(InitializeShadingAction, self).get_buttons()

    def run(self, button):
        from smks_studio.flow.global_resources import GlobalResourcesProject

        if button is self.CANCEL:
            return

        render_set_name = self.render_set.get()
        if render_set_name:
            global_resources = self.root().session().get_actor('Flow').get_object(
                GlobalResourcesProject.NAME
            )
            render_sets = getattr(global_resources, "{}_render_sets".format(self.RENDER_SET_TYPE))
            render_set = render_sets[render_set_name]
            self._task.inputs.add_input_from_file(render_set, render_set_name)

        return super(InitializeShadingAction, self).run(button)
