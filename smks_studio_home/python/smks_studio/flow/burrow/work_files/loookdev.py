from kabaret import flow
from smks_studio.flow.supa_nexus.dpa.file.work_file import InitializeAction


class RenderSetChoices(flow.values.ChoiceValue):
    _parent = flow.Parent()

    def choices(self):
        global_resources = self.root().session().get_actor('Flow').get_object("/GLOBAL_RESOURCES")
        render_sets = getattr(global_resources, "{}_render_sets".format(self._parent.RENDER_SET_TYPE))
        return render_sets.mapped_names()


class InitializeLookdevAction(InitializeAction):
    """
    Generic action that initializes the lookdev
    Will fill a combo box with choices from global render sets
    """
    # Will get global resources "test_render_sets" attribute
    RENDER_SET_TYPE = "test"

    _work = flow.Parent()
    _task = flow.Parent(3)

    render_set = flow.Param(None, RenderSetChoices)

    def run(self, button):
        if button is self.CANCEL:
            return

        global_resources = self.root().session().get_actor('Flow').get_object("/GLOBAL_RESOURCES")
        render_sets = getattr(global_resources, "{}_render_sets".format(self.RENDER_SET_TYPE))
        render_set = self.render_set.get()

        self._task.inputs.add_input_from_file(render_sets[render_set], render_set)

        return super(InitializeLookdevAction, self).run(button)
