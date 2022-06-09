# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import os
import contextlib

from kabaret import flow

from smks_kabaret.flow.relation import SmksRelative
from smks_kabaret.flow.action import SmksAction
from smks_kabaret.values.choices import SmksMultiChoice


from smks_studio.flow.common.jobs.after_effects_job import AfterEffectsJob
from smks_studio.flow.common.file.after_effects import AfterEffectsScript

from smks_studio.flow.common.jobs.worker.worker import FakeWorker

from smks_studio.flow.supa_nexus.dpa.file.work_file import Work, InitializeAction

from smks_studio.utils.flow_utils import ActionMirror

from smks_studio.flow.muster import submit as muster_submit


class BuildAfterEffectsWorkJob(AfterEffectsJob):
    _work = flow.Parent(2)

    update = flow.BoolParam()
    do_publish = flow.BoolParam()
    do_validate = flow.BoolParam()
    publish_message = flow.Param()

    def __init__(self, parent, name):
        super(BuildAfterEffectsWorkJob, self).__init__(parent, name)
        self._init_tmp_path = ""

    def title(self):
        return "Make {} Job".format(self._work.type_name())

    def get_job_jsx_script(self):
        return os.path.join(os.path.dirname(__file__), "initialize.jsx")

    def handle_result(self, result):
        from smks_studio.utils.file import copy_file
        copy_file(self._init_tmp_path, self._work.file_path())
        if self.do_publish.get():
            message = self.publish_message.get() or "Build Work"
            self._work.do_publish(message, self.do_validate.get())

    def get_script_args(self):
        """
        TODO: move this code in Work class
        :return: arguments to send to the build job script
        --> work_path, task_name, settings_dict, inputs info, outputs paths
        """
        from smks_studio.flow.burrow.products.images.render import RenderProduct
        import tempfile
        task = self._work.get_task()
        self._work.file.add_to_versioning()
        settings = task.get_settings().as_dict()
        self._init_tmp_path = tempfile.NamedTemporaryFile(prefix="SMKS_INIT", suffix=".aep",
                                                          delete=False).name
        if not task.outputs:
            render_product = task.outputs.add('', RenderProduct)
            render_product.add_to_versioning()

        products = [output for output in task.get_outputs() if isinstance(output, RenderProduct)]
        outputs = []
        for product in products:
            product.folder.add_to_versioning()
            outputs.append(product.folder.path())

        return [
            self._init_tmp_path.replace('\\', '/'),
            task.name(),
            dict(
                frame_rate=settings["frame_rate"],
                width=settings["width"],
                height=settings["height"],
                ocio_config_file=settings["ocio_config_file"],
                rendering_color_space=settings["rendering_color_space"],
                duration=task.get_montage().nb_frames.get()
            ),
            [],
            outputs
        ]


class FakeAfterEffectsWorker(FakeWorker):
    pass


class TemplatesChoices(SmksMultiChoice):

    _action = flow.Parent()

    TEMPLATES_DIR = r"T:\TOOLZ\SCRIPT\_NUKE\NODEGRAPHS"

    def __init__(self, parent, name):
        super(TemplatesChoices, self).__init__(parent, name)
        self._choices = dict()

    def update_choices(self):
        self._choices = dict()
        for file in os.listdir(self.TEMPLATES_DIR):
            if file.endswith('.nk'):
                file_name = file.rsplit('.', 1)[0].replace('TEMPLATE_', '')
                self._choices[file_name] = os.path.join(self.TEMPLATES_DIR, file)

    def unfiltered_choices(self):
        self.update_choices()
        return sorted(self._choices.keys())

    def get_template_file(self):
        if not self._action.get_shot().is_master_shot():
            return []
        self.update_choices()
        return [self._choices[template] for template in self.get()]


class AfterEffectsWork(Work):

    NODE_MARGINS = (40, 60)

    # tools = flow.Child(AfterEffectsContextTools).ui(hidden=True)

    def get_after_effects_context(self):
        return self.tools

    def __init__(self, parent, name):
        super(AfterEffectsWork, self).__init__(parent, name)

    def _injection_provider(self, slot_name, default_type):
        return AfterEffectsScript

    def get_build_work_job_type(self):
        return BuildAfterEffectsWorkJob

    def update_is_available(self):
        return True

    def get_image_settings(self):
        return self._asset.get_settings().image.as_dict()

    def build(self, job, worker):
        return
