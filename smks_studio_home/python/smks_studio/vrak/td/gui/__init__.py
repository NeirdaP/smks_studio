import os

from six import string_types as basestring

from slop.app.input import FormInput
from slop.edk.gui import GuiPlugin

from vrak.entities.value_types import Color, AColor, File


class TDToolsGuiPlugin(GuiPlugin):

    def install(self, slop_app, main_window):
        super(TDToolsGuiPlugin, self).install(slop_app, main_window)

        toolbar = main_window.get_toolbar('Tools')
        if toolbar is None:
            toolbar = main_window.add_toolbar('Tools')

        toolbar.addAction('Vrak Example', self.render_test)

        try:
            import maya.cmds
            toolbar.addAction('Maya Color Picker', self.colorPicker)
            toolbar.addAction('Make VSL', self.make_vsl)
            toolbar.addAction('Export Partitions', self.export_partitions)
            toolbar.addAction('Export UV', self.export_uv)
            toolbar.addAction('Find Matching Selector', self.find_matching_selector)
        except ImportError:
            pass

        toolbar.addAction('Go to Asset', self.go_to_asset)
        toolbar.addAction('Init Shading', self.init_shading)
        toolbar.addAction('File Set', self.file_set)


        toolbar = main_window.get_toolbar('Miscellaneous')
        if toolbar is None:
            toolbar = main_window.add_toolbar('Miscellaneous')
        toolbar.hide()

    def colorPicker(self):
        import maya.cmds as cmds

        current_path = self.app.cmds.item.current.get()
        if not '.' in current_path:
            FormInput.message_box(self.app, "Color Picker", "You must select a parameter before running this action")
            return

        item_path, param_name = current_path.rsplit('.', 1)
        value = self.app.cmds.ctrl.scenes.get_data(current_path, True)['Value']

        rgb = [0.5, 0.6, 0.5]
        if isinstance(value, Color) or isinstance(value, AColor):
            rgb = value._args[:3]
        else:
            asker = FormInput('Color Picker: Warning')
            asker.add_text('The parameter you want to modify <font color="orange" style="bold">is not a color</font>,'
                           'continue anyway ?')
            asker.add_button('Yes', 1)
            asker.add_button('No', 0)
            inputs = self.get_inputs(asker)
            if inputs.result != 1:
                return
        cmds.colorEditor(rgbValue=rgb)
        if cmds.colorEditor(q=True, result=True):
            values = cmds.colorEditor(q=True, rgb=True)
            self.app.cmds.item.set_properties(item_path, [], **{param_name: Color(*values)})

    def render_test(self):

        root_path = 'UnitTest'
        shading_path = root_path + '/' + 'ASSETS'

        shading_all_path = shading_path + '/' + 'All'
        shading_test_path = shading_path + '/' + 'Test'

        assign_path = shading_all_path + '/' + 'SHADING'
        sel_path = assign_path + '/' + 'Sel'
        shad_path = assign_path + '/' + 'Mat'

        self.app.cmds.item.change_kind(assign_path, [], '', 'ShaderAssign')
        self.app.cmds.item.set_properties(assign_path, [], targets='@./Sel')
        self.app.cmds.item.set_properties(assign_path, [], shader='./Mat')

        self.app.cmds.item.change_kind(sel_path, [], '', 'Selector_V2')
        self.app.cmds.item.set_properties(sel_path, [], patterns='*')
        self.app.cmds.item.change_kind(shad_path, [], '', 'BasicShader')

        assign_path = shading_test_path + '/' + 'SHADING'
        sel_path = assign_path + '/' + 'Sel'
        shad_path = assign_path + '/' + 'Mat'

        self.app.cmds.item.change_kind(assign_path, [], '', 'ShaderAssign')
        self.app.cmds.item.set_properties(assign_path, [], targets='@./Sel')
        self.app.cmds.item.set_properties(assign_path, [], shader='./Mat')

        self.app.cmds.item.change_kind(sel_path, [], '', 'Selector_V2')
        self.app.cmds.item.set_properties(sel_path, [], patterns='$test*')
        self.app.cmds.item.change_kind(shad_path, [], '', 'BasicShader')
        self.app.cmds.item.set_properties(shad_path, [], color=Color(0.5,0.8,0.7))

        lights_path = root_path + '/' + 'LIGHTS'
        light_path = lights_path + '/' + 'a_dome_light'
        self.app.cmds.item.change_kind(light_path, [], '', 'DomeLight')
        self.app.cmds.item.set_properties(light_path, [], invisible=False)

        renderers_path = root_path + '/' + 'RENDERERS'
        render_path = renderers_path + '/' + 'rgb'
        self.app.cmds.item.change_kind(render_path, [], '', 'Render')
        self.app.cmds.item.set_properties(render_path, [], entities=lights_path + ' ' + shading_path)

        # set it as current selection
        self.app.cmds.item.current.set(root_path)

    ################################

    def go_to_asset(self):

        inputs = FormInput('Go to Asset')
        paths = []

        roots = ['ASSETS/CHAR', 'ASSETS/PROP', 'ASSETS/SET']
        for root in roots:
            family_paths = self.app.cmds.ctrl.scenes.get_children_ids(root)
            for family_path in family_paths:
                assets_paths = self.app.cmds.ctrl.scenes.get_children_ids(family_path)
                paths.extend(assets_paths)

        inputs.add_field('Assets', ('select_one', 1), value=paths)  # ('select_one', xx) => input value on double click

        inputs = self.get_inputs(inputs)

        if inputs.result != 1:
            return

        self.app.cmds.item.current.set(inputs.get_value('Assets').strip())

    ################################

    def init_shading(self):
        inputs = FormInput('Init shading')

        asset_name = 'Hugo'
        shading_name = 'HugoShading'
        asset_types = ['CHAR', 'SET', 'PROP']
        asset_type = asset_types[0]

        inputs.add_field('Select one asset type', 'select_one', value=asset_types)
        inputs.add_field('Asset Name', 'str', value=asset_name)
        inputs.add_field('Sub Group', 'str', value='')
        inputs.add_field('Shading Name', 'str', value=shading_name)

        inputs.add_button('Cancel', 0)
        inputs.add_button('Go', 1)
        inputs = self.get_inputs(inputs)

        if not inputs.result:
            return

        if inputs.get_value('Select one asset type'):
            asset_type = inputs.get_value('Select one asset type')

        asset_name = inputs.get_value('Asset Name').strip()
        sub_group = inputs.get_value('Sub Group').strip()
        shading_name = inputs.get_value('Shading Name').strip()

        asset_path = ['ASSETS', asset_type, asset_name, 'SHADING']
        if sub_group:
            asset_path.append(sub_group)
        asset_path.append(shading_name)
        asset_path = '/'.join(asset_path)

        shad_path = asset_path + '/' + 'Mat'
        self.app.cmds.item.change_kind(shad_path, [], '', 'BasicShader')

        sel_path = asset_path + '/' + 'Sel'
        self.app.cmds.item.change_kind(sel_path, [], '', 'Selector_V2')
        self.app.cmds.item.set_properties(sel_path, [], patterns='$' + asset_name + '* and *' + shading_name + '*')

        self.app.cmds.item.change_kind(asset_path, [], '', 'ShaderAssign')
        self.app.cmds.item.set_properties(asset_path, [], targets='@./Sel')
        self.app.cmds.item.set_properties(asset_path, [], shader='./Mat')

        self.app.cmds.item.current.set(sel_path)

    ################################
    def file_set(self):
        from qtpy import QtWidgets
        current_path = self.app.cmds.item.current.get()

        if not '.' in current_path:
            FormInput.message_box(self.app, "Color Picker", "You must select a parameter before running this action")
            return

        item_path, param_name = current_path.rsplit('.', 1)
        value = self.app.cmds.ctrl.scenes.get_data(current_path, True)['Value']

        file = ''
        if isinstance(value, File):
            file = value.evaluated()
        elif isinstance(value, basestring) and os.path.exists(os.path.dirname(value)):
            file = value
        else:
            asker = FormInput('File Set: Warning')
            asker.add_text('The parameter you want to modify '
                           '<font color="orange" style="bold">is not a file</font>, '
                           'continue anyway ?')
            asker.add_button('Yes', 1)
            asker.add_button('No', 0)
            inputs = self.get_inputs(asker)
            if inputs.result != 1:
                return
        fname, ok = QtWidgets.QFileDialog.getOpenFileName(None, 'VRAK File Set', file, '*', None,
                                                      QtWidgets.QFileDialog.DontUseNativeDialog)

        if fname and ok:
            if isinstance(value, File):
                file = File(fname)
            else:
                file = fname
            self.app.cmds.item.set_properties(item_path, [], **{param_name: file})

    def find_matching_selector(self):
        import maya.cmds
        selected = maya.cmds.ls(sl=True)

        if not selected:
            FormInput.message_box(self.app, "Error", "Please select maya objects you want to find related"
                                                     " selectors")
            return

        results = []
        current_paths = self.main_window.get_scene_selected_items()
        selector_ids = self.app.cmds.item.get_item_ids("Selector")
        for id in selector_ids:
            if not any([path in id for path in current_paths]):
                continue
            if self.app.cmds.item.call(id, [], 'match', selected):
                results.append(id)

        maya.cmds.select(selected)

        if results:
            FormInput.message_box(self.app, "Result",
                                  "Following selectors match the current selection:\n" +
                                  '\n'.join([' - %s' % id for id in results]))
        else:
            FormInput.message_box(self.app, "Result", "No selectors match the current selection")

    def make_vsl(self):
        results = []
        vsl_exports = self.app.cmds.item.get_item_ids("VSL_Export")
        vsl_loads = self.app.cmds.item.get_item_ids("VSL_Load")

        inputs = FormInput('Make VSL')
        inputs.add_field('Export Entity', ('pick_item', 0), value=vsl_exports)
        inputs.add_field('Import Entity', ('pick_item', 0), value=vsl_loads)
        inputs.add_button('Create', 1)
        inputs.add_button('Cancel', 0)
        inputs = self.get_inputs(inputs)
        if not inputs.result:
            return

        vsl_export = inputs.get_value('Export Entity')
        vsl_import = inputs.get_value('Import Entity')
        self.app.cmds.item.current.set(vsl_export)
        self.app.cmds.item.execute(vsl_export, [], exec_name='render')
        self.app.cmds.item.current.set(vsl_import)
        self.app.cmds.item.execute(vsl_import, [], exec_name='load_material')
        self.app.cmds.item.current.set(vsl_import)
        self.app.cmds.item.execute(vsl_import, [], exec_name='init_all_vsl_shading')

    def export_partitions(self):
        import maya.cmds
        scenename = maya.cmds.file(q=True, sn=True)
        json_filename = scenename.replace('\\', '/').replace('/_WORK_/', '/System/RVS/Repo/')\
                                 .replace('.ma', '.json').replace('setup/', 'sources/').replace('_setup', '')

        self.app.cmds.item.change_kind('EXPORTS/ExportPartitions', [], '_wathever_', 'ExportPartitions')
        self.app.cmds.item.set_properties('EXPORTS/ExportPartitions', [], filename=json_filename)
        self.app.cmds.item.set_properties('EXPORTS/ExportPartitions', [], shapes='*')

        # set it as current selection
        self.app.cmds.item.current.set('EXPORTS/ExportPartitions')

    def export_uv(self):

        import maya.cmds
        scenename = maya.cmds.file(q=True, sn=True)
        json_filename = scenename.replace('\\', '/').replace('/_WORK_/', '/System/RVS/Repo/').replace('.ma',
                                                                                                      '.json').replace(
            'setup/', 'sources/uv_').replace('_setup', '')

        self.app.cmds.item.change_kind('EXPORTS/ExportUV', [], '_wathever_', 'ExportUV')
        self.app.cmds.item.set_properties('EXPORTS/ExportUV', [], filename=json_filename)
        self.app.cmds.item.set_properties('EXPORTS/ExportUV', [], shapes='*')

        # set it as current selection
        self.app.cmds.item.current.set('EXPORTS/ExportUV')


def install_to(has_gui, plugins):
    if has_gui:
        plugins.add_gui_plugin(TDToolsGuiPlugin())
