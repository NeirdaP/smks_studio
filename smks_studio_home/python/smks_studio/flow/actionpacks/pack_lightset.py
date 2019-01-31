
import os

from kabaret import flow

from smks_studio.flow.organ.file.path import FolderMixin
from smks_studio.flow.organ.file.maya import MayaScene



class FramingsChoice(flow.values.MultiChoiceValue):

    _pose = flow.Parent()

    @classmethod
    def default(cls):
        return []

    def choices(self):
        return self._pose.light_set.pack.actions.get_all_framings()

class LightPose(flow.Object):

    light_set = flow.Parent(2)

    framings = flow.Param(FramingsChoice.default(), FramingsChoice)
    lib_path = flow.Computed(cached=True)

    def compute_child_value(self, child_value):
        if child_value is self.lib_path:
            self.lib_path.set(
                os.path.join(self.light_set.lib_path.get(), self.name()+'.pose')
            )

class DeclareLightPoseAction(flow.Action):

    _light_poses = flow.Parent()

    light_pose_name = flow.Param('')

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set('Enter the name of the Light Pose to declare.')
        return ['Declare Light Pose']

    def run(self, button):
        name = self.light_pose_name.get().strip()
        try:
            exec('{}=None'.format(name))
        except Exception:
            import traceback
            traceback.print_exc()
            name = ''
        if not name:
            self.message.set(
                '<font color=red>Invalid name</font>'
            )
            return self.get_result(close=False)

        self._light_poses.add(name)
        self._light_poses.touch()

class LightPoses(flow.Map):

    declare_light_pose = flow.Child(DeclareLightPoseAction)

    @classmethod
    def mapped_type(cls):
        return LightPose

    def columns(self):
        return ['Name', 'Framings']

    def _fill_row_cells(self, row, item):
        row['Name'] = item.name()
        row['Framings'] = ', '.join(item.framings.get())

class LightSetScene(MayaScene):

    def path_basename(self):
        return 'LightSet_'+super(LightSetScene, self).path_basename()

class LightSet(flow.Object, FolderMixin):

    pack = flow.Parent()

    scene = flow.Child(LightSetScene)
    light_poses = flow.Child(LightPoses)

    with flow.group('Source'):
        lib_path = flow.Computed(cached=True)
        anim_set = flow.Param('all_anim_set')

    def compute_child_value(self, child_value):
        if child_value is self.lib_path:
            self.lib_path.set(
                os.path.join(self.path(), 'StudioLibrary')
            )

    def get_framing_pose_path(self, for_framing_name):
        for light_pos in self.light_poses.mapped_items():
            if for_framing_name in light_pos.framings.get():
                return light_pos.lib_path.get()
        raise ValueError(
            'Could not find a Light Pose for framing "%s"'%(for_framing_name,)
        )

