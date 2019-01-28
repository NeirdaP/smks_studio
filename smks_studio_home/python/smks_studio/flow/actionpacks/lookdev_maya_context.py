


from kabaret import flow

from .studiolibrary_tools import StudioLibraryTools


class LoadLightPoseAction(flow.Action):

    ICON = ('icons.gui', 'open-folder')

    _pose = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        pose_name = self._pose.name()
        return ['Confirm loading "{}" Light Pose'.format(pose_name)]

    def run(self, button):
        self._pose.do_load_pose()

class SaveLightPoseAction(flow.Action):

    ICON = ('icons.gui', 'heart-shape-outline')

    _pose = flow.Parent()

    backup_previouse = flow.BoolParam(True)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        pose_name = self._pose.name()
        return ['Confirm Overriding "{}" Light Pose'.format(pose_name)]

    def run(self, button):
        self._pose.do_save_pose(self.backup_previouse.get())

class MayaLightPose(flow.Object):

    _poses = flow.Parent()
    lookdev_tools = flow.Parent(2)

    load_light_pose = flow.Child(LoadLightPoseAction)
    save_light_pose = flow.Child(SaveLightPoseAction)

    def get_light_pose(self):
        anim = self.lookdev_tools.tools._anim
        return anim.asset.pack.lightset.light_poses.get_mapped(
            self.name()
        )

    def _get_lightset_selection_set(self):
        # FIXME: lightset_namespace should be defined once, in the lightset for exemple...
        lightset = self.lookdev_tools.tools._anim.asset.pack.lightset
        lightset_namespace = lightset.name() + '_id0'
        selection_set = lightset_namespace + ':' + lightset.anim_set.get()
        return selection_set

    def do_load_pose(self):
        light_pose = self.get_light_pose()
        lib_path = light_pose.lib_path.get()
        selection_set = self._get_lightset_selection_set()
        self._poses._studio_library_tools.load_pose(
            selection_set, lib_path
        )


    def do_save_pose(self, backup_first):
        light_pose = self.get_light_pose()
        lib_path = light_pose.lib_path.get()
        selection_set = self._get_lightset_selection_set()
        self._poses._studio_library_tools.save_pose(
            backup_first, selection_set, lib_path
        )


class DeclareLightPoseAction(flow.Action):

    _light_poses = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set(
            '<h2>To do that, you need to use the Pack\'s Light Poses List.<br>Goto there ?</h2>'
        )
        return ['Yes', 'No']

    def run(self, button):
        if button != 'Yes':
            return

        anim = self._light_poses.lookdev_tools.tools._anim
        goto_oid = anim.asset.pack.lightset.oid()
        return self.get_result(
            goto=goto_oid,
            goto_target_type='Context'
        )

class LightPoses(flow.DynamicMap):

    lookdev_tools = flow.Parent()

    _studio_library_tools = flow.Child(StudioLibraryTools)

    if 0: # confusing
        declare_light_pose = flow.Child(DeclareLightPoseAction)

    @classmethod
    def mapped_type(cls):
        return MayaLightPose

    def mapped_names(self, page_num=0, page_size=None):
        anim = self.lookdev_tools.tools._anim
        return anim.asset.pack.lightset.light_poses.mapped_names()

    def columns(self):
        return ['Name', 'Framings']

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Name=item.name(),
            Framings=', '.join(
                item.get_light_pose().framings.get()
            ),
        ))

    # def _fill_row_style(self, style, item, row):
    #     status_icon = ('icons.status', item.status.get())
    #     style['Status_icon'] = status_icon

        # if item.get_exists():
        #     style['Exists_icon'] = ('icons.gui', 'correct-symbol')
        # else:
        #     style['Exists_icon'] = ('icons.gui', 'cross-mark-on-a-black-circle-background')


class LoadLightSetAction(flow.Action):

    _lookdev_tools = flow.Parent()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        #TODO: chekc if maya.cmds importable ?
        self.message.set(
            'This will ensure the LightSet is referenced in this scene.'
        )
        return ['Load LightSet']

    def run(self, button):
        if button.endswith('...'):
            return

        lightset = self._lookdev_tools.tools._anim.asset.pack.lightset
        scene_path = lightset.scene.get_valid_filename()

        import smks_studio.flow.organ.organ_procs.assets as assets_module
        try:
            assets_module.ensure_is_casted(
                bank_name='Bank', asset_type='LightSet',
                asset_name=lightset.name(), ref_index=0,
                ref_namespace=lightset.name()+'_id0',
                for_anim_scene=scene_path,
                messager=None,
            )
        except Exception as err:
            import traceback
            traceback.print_exc()
            self.message.set(
                '<font color=red>Error adding LightSet :/</font><br>%s'%(err,)
            )
            return self.get_result(close=False)

class UnloadAssetAction(flow.Action):

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set(
            '<h2>'
            'Let\'s say you go to <i>"File > Reference Editor"</i><br>'
            'and remove it yourself ? :D'
            '</h2>'
        )
        return ['Ok...']

    def run(self, button):
        pass

class LookDevTools(flow.Object):

    tools = flow.Parent()

    lr = flow.Label('<h3>LightSet Reference</h3>')
    load_lightset = flow.Child(LoadLightSetAction)
    unload_lightset = flow.Child(UnloadAssetAction)


    lp = flow.Label('<h3>Light Poses</h3>')
    light_poses = flow.Child(LightPoses)
    lb = flow.Label('<h4>(NB: You need to declare your Light Poses in the Pack...)</h4>')