from kabaret import flow

from smks_studio.flow.supa_nexus.dpa.file.work_file import InitializeWorkAction


class RenderSetChoices(flow.values.ChoiceValue):
    _turn = flow.Parent(2)
    _parent = flow.Parent()

    """Uses the main dcc from project settings"""
    USE_DEFAULT_VALUE = True

    def __init__(self, parent, name):
        super(RenderSetChoices, self).__init__(parent, name)
        self._choices = []

    def invalidate(self):
        self._choices = []

    def choices(self):

        if self._choices:
            return self._choices

        common_resources = self.root().project().common_resources
        render_sets = common_resources.render_sets

        self._choices = [""] + render_sets.mapped_names()
        return self._choices

    def get_render_set(self):

        value = self.get()
        if not value:
            default_render_set = self.root().project().common_resources.render_sets.get_default()
            value = default_render_set

        return value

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
