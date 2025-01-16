# lib import
import kabaret.flow as flow

from smks_kabaret.flow import SmksObject


class Montage(SmksObject):
    """
    Montage object, it contains a range information (first frame and last frame) and
    some utils to manipulate it such as scene range computation if settings are set
    to get the same start frame everywhere
    """
    _shot = flow.Parent()

    ICON = 'edit'

    index = flow.Param(0).ui(hidden=True)
    first = flow.Param(1).watched(True)
    last = flow.Param(100).watched(True)

    nb_frames = flow.Computed()

    with flow.group("simulation"):
        simulation_preroll = flow.Param(None)

    def child_value_changed(self, child_value):
        if child_value in (self.first, self.last):
            self.nb_frames.touch()
            if self._shot.is_connected():
                self._shot.connect_to_prod_tracker(update_children=False)
            return
        super(Montage, self).child_value_changed(child_value)

    def compute_child_value(self, child_value):
        if child_value is self.nb_frames:
            self.nb_frames.set(self.get_nb_frames())

    def get_nb_frames(self):
        return int(self.last.get() or 0) - int(self.first.get() or 0) + 1

    def get_range(self):
        return int(self.first.get()), int(self.last.get())

    def get_scene_range(self):
        """
        get the scene range, especially useful if the shots_start_frame setting
        is not null, it gives the actual range to set in the range using
        the same start frame everywhere
        """
        first = self._shot.get_settings().global_settings.shots_start_frame.get()
        if first is None:
            first = self.first.get()
            last = self.last.get()
        else:
            last = first + self.nb_frames.get() - 1
        return int(first), int(last)

    def get_render_range(self):
        """
        get the range used for rendering, by default, it is the same than get_scene_range
        but can be overriden to use a different render range
        """
        return self.get_scene_range()

    def get_range_in_layout(self):
        """
        get the shot range in layout, if global start is active, start to 1001 for
        the first shot then 1001 + first shot duration...
        """
        start = self._shot.get_settings().global_settings.shots_start_frame.get() or 0
        first = start + self.first.get() - 1
        last = start + self.last.get() - 1
        return int(first), int(last)

    def get_duration_in_seconds(self):
        """
        get the shot duration in seconds
        """
        frame_rate = self._shot.get_settings().image.frame_rate.get()
        return float(self.nb_frames.get())/frame_rate

    def get_range_with_preroll(self):
        """
        range for simulation bake, it takes count of the preroll settings
        """
        first, last = self.get_scene_range()
        preroll = self.get_preroll()
        return first - preroll, last

    def get_preroll(self):
        preroll = self.simulation_preroll.get()
        if preroll == "None":
            preroll = None
        if not preroll:
            preroll = self._shot.get_settings().global_settings.simulation_preroll.get()
        return preroll or 0

    def set_montage_range(self, first, last):
        self.first.set(first)
        self.last.set(last)

    def set_scene_range(self, first, last):
        """
        update the range according to the scene range, if the shots_start_frame setting
        is not null, it takes count of the global shots start
        """
        start_frame = self._shot.get_settings().global_settings.shots_start_frame.get()
        if start_frame:
            first = first - start_frame + 1
            last = last - start_frame + 1
        self.first.set(first)
        self.last.set(last)
