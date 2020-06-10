from smks_studio.flow.organ.task import Task


class FXTask(Task):

    def get_shot(self):
        raise NotImplementedError()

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
