# lib import
import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject


class Montage(SmksObject):
    _shot = flow.Parent()

    ICON = 'edit'

    index = flow.Param(0).ui(hidden=True)
    first = flow.Param(1)
    fade_in = flow.Param(0).ui(hidden=True)
    last = flow.Param(100)
    fade_out = flow.Param(0).ui(hidden=True)
    nb_frames = flow.Computed()
    with flow.group("simulation"):
        simulation_preroll = flow.Param(None)

    def child_value_changed(self, child_value):
        if child_value in (self.first, self.last):
            self.nb_frames.touch()
            return
        super(Montage, self).child_value_changed(child_value)

    def compute_child_value(self, child_value):
        if child_value is self.nb_frames:
            self.nb_frames.set(self.get_nb_frames())

    def get_nb_frames(self):
        return int(self.last.get() or 0) - int(self.first.get() or 0) + 1

    def get_range(self):
        return self.first.get(), self.last.get()

    def get_scene_range(self):
        first = self._shot.get_settings().global_settings.shots_start_frame.get()
        if first is None:
            first = self.first.get()
            last = self.last.get()
        else:
            last = first + self.nb_frames.get() - 1
        return first, last

    def get_range_with_preroll(self):
        first, last = self.get_scene_range()
        preroll = self.simulation_preroll.get()
        if not preroll:
            preroll = self._shot.get_settings().global_settings.simulation_preroll.get()
        return first - preroll, last

    def set_scene_range(self, first, last):
        start_frame = self._shot.get_settings().global_settings.shots_start_frame.get()
        if start_frame:
            first = first - start_frame
            last = last - start_frame
        self.first.set(first)
        self.last.set(last)
