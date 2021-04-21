from kabaret import flow
from smks_studio.flow.organ.task import Task
from smks_studio.flow.organ.project.film.casting import FXCasting

from ..shot_task import MayaShotTaskScene


class FXTask(Task):
    shot = flow.Parent(4).ui(hidden=True)

    active = flow.Param(False).ui(editor='bool')
    casting = flow.Child(FXCasting)

    def __init__(self, parent, name):
        super(FXTask, self).__init__(parent, name)
        if len(self.casting.mapped_names()) == 0:
            self.casting.add_casting(self.shot.casting)

    def get_casting(self):
        return self.casting

    def get_shot(self):
        return self.shot

    def get_film_seq_shot_dept(self):
        shot = self.get_shot()
        seq = shot.sequence
        film = seq.film

        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()

        return film_name, seq_name, shot_name, 'FX'

    def get_settings(self):
        return self.get_shot().get_settings()

    def on_maya_load(self):
        print("Nothing to do")

    def get_duration(self):
        return int(self.get_shot().montage.last.get() - self.get_shot().montage.first.get())

    def get_scene_range(self):
        montage = self.get_montage()
        return montage.get_scene_range()

    def get_range_with_preroll(self):
        return self.get_montage().get_range_with_preroll()

    def get_maya_settings(self):
        return self.get_settings().maya

    def get_maya_settings_dict(self):
        settings = self.get_settings().get_maya_settings_dict()
        first, last = self.get_montage().get_scene_range()
        settings["start"] = first
        settings["end"] = last
        return settings

    def get_image_settings(self):
        return self.get_settings().image

    def env_namespace(self):
        return 'FX'

    def get_montage(self):
        return self.get_shot().montage

    def is_workcase(self):
        return (
                self.get_shot().sequence.name() == 'SHD' or
                'Cases' in self.get_shot().sequence.film.name()
        )

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.SIMU, UserDepartments.FX]

    def on_validate(self, product):
        super(FXTask, self).on_validate(product)

        from smks_studio.flow.burrow.project.shot.comp import CompTask
        from smks_studio.flow.burrow.products.images.render import RenderProduct

        if isinstance(product, RenderProduct):
            comp_task = self.get_shot().get_task_of_type(CompTask, create=True)
            comp_task.inputs.add_input_from_product(product)


class MayaFXScene(MayaShotTaskScene):

    _fx = flow.Parent()

    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.' + ext) or ''

        task_name = self._fx.name()

        shot = self._fx.get_shot()
        seq = shot.sequence
        film = seq.film

        shot_name = shot.name()
        seq_name = seq.name()
        film_name = film.name()

        return film_name + '_' + seq_name + '_' + shot_name + '-' + task_name + ext
