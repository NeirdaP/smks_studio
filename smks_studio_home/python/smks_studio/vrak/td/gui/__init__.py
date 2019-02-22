import os

from slop.app.input import Input
from slop.edk.gui import GuiPlugin

from vrak.entities.value_types import Color, AColor, File


class TDToolsGuiPlugin(GuiPlugin):

    def install(self, slop_app, main_window):
        super(TDToolsGuiPlugin, self).install(slop_app, main_window)

        toolbar = main_window.get_toolbar('Tools')
        if toolbar is None:
            toolbar = main_window.add_toolbar('Tools')

        toolbar.addAction('[SAVE]', self.forced_saving)
        toolbar.addAction('[Vrak Example]', self.render_test)

        try:
            import maya.cmds
            toolbar.addAction('[Color Picker]', self.colorPicker)
            toolbar.addAction('[Export Partitions]', self.export_partitions)
            toolbar.addAction('[Export UV]', self.export_uv)
        except ImportError:
            pass

        toolbar.addAction('[Go to Asset]', self.go_to_asset)
        toolbar.addAction('[Init Shading]', self.init_shading)
        toolbar.addAction('[File Set]', self.file_set)
        toolbar.addAction('[Initialize all VSL shading]', self.init_all_vsl_shading)
        toolbar.addAction('[Duplicate]', self.duplicate)

        toolbar = main_window.get_toolbar('Miscellaneous')
        if toolbar is None:
            toolbar = main_window.add_toolbar('Miscellaneous')
        toolbar.hide()

    def duplicate(self):

        current_oid = self.app.cmds.item.current.get()
        entities_eid = [current_oid]
        entities = self.app.session().stage().scene().get_entities(current_oid)
        print entities
        for entity in entities:
            if entity:
                print entity.eid
                entities_eid.append(entity.eid)
        print entities_eid

        inputs = Input('Duplicate')
        inputs.add_field('Asset Name', 'str', '%s_New' % (current_oid,))

        inputs.add_button('Yes', 1)
        inputs.add_button('No, Cancel', 0)
        inputs = self.get_inputs(inputs)

        if inputs.result != 1:
            return

        if not inputs.get_value('Asset Name'):
            print 'Error value'
        else:
            new_main_entity = current_oid.replace(current_oid, inputs.get_value('Asset Name'))
            for eid in entities_eid:
                if not '.' in eid:
                    item = self.app.session().stage().scene().get(eid)
                    entity_kind = item.kind()
                    entity_properties = item.properties()
                    new_entity = eid.replace(current_oid, new_main_entity)
                    self.app.cmds.item.change_kind(new_entity, [], '_wathever_', entity_kind)
                    for prop, value in entity_properties.iteritems():
                        self.app.cmds.item.set_properties(new_entity, [], **{prop: value})
            self.app.cmds.item.current.set(new_main_entity)

    def init_all_vsl_shading(self):

        asker = Input('Initialize all VSL shading')
        asker.add_text('Enter the group path where the ShaderAssigns will be stored')
        asker.add_field('Path', 'string', self.app.cmds.item.current.get())
        asker.add_button('Create All', 1)
        asker.add_button('Cancel', 0)

        inputs = self.get_inputs(asker)
        if inputs.result != 1:
            return

        path = inputs.get_value('Path').split('.', 1)[0]

        scene = self.app.session().stage().scene(refreshed=True)

        to_update = []
        for item_id, item in scene.iteritems():
            if item.kind() == 'VSL_Material':
                to_update.append((item_id, item))

        for _, item in to_update:
            item.entity().create_vsl_assign(self.app, path)

        to_update = [item_id for item_id, _ in to_update]
        self.app.cmds.ctrl.opinions.refresh('', to_update)
        self.app.cmds.ctrl.scenes.refresh('', to_update)

    def colorPicker(self):
        import maya.cmds as cmds

        current_path = self.app.cmds.item.current.get()
        if not '.' in current_path:
            Input.message_box(self.app, "Color Picker", "You must select a parameter before running this action")
            return

        item_path, param_name = current_path.rsplit('.', 1)
        value = self.app.cmds.ctrl.scenes.get_data(current_path, True)['Value']

        rgb = [0.5, 0.6, 0.5]
        if isinstance(value, Color) or isinstance(value, AColor):
            rgb = value._args[:3]
        else:
            asker = Input('Color Picker: Warning')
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

    def forced_saving(self):
        self.app.session().save(forced=True)
    ################################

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

        inputs = Input('Go to Asset')
        paths = []

        roots = ['ASSETS/CHAR', 'ASSETS/PROP', 'ASSETS/SET']
        for root in roots:
            family_paths = self.app.cmds.ctrl.scenes.get_children_ids(root)
            for family_path in family_paths:
                assets_paths = self.app.cmds.ctrl.scenes.get_children_ids(family_path)
                paths.extend(assets_paths)

        inputs.add_field('Assets', ('select_one', 1), paths)  # ('select_one', xx) => input value on double click

        inputs = self.get_inputs(inputs)

        if inputs.result != 1:
            return

        self.app.cmds.item.current.set(inputs.get_value('Assets'))

    ################################

    def init_shading(self):
        inputs = Input('Init shading')

        asset_name = 'Hugo'
        shading_name = 'HugoShading'
        asset_types = ['CHAR', 'SET', 'PROP']
        asset_type = asset_types[0]

        inputs.add_field('Select one asset type', 'select_one', asset_types)
        inputs.add_field('Asset Name', 'str', asset_name)
        inputs.add_field('Sub Group', 'str', '')
        inputs.add_field('Shading Name', 'str', shading_name)

        inputs.add_button('Cancel', 0)
        inputs.add_button('Go', 1)
        inputs = self.get_inputs(inputs)

        if not inputs.result:
            return

        if inputs.get_value('Select one asset type'):
            asset_type = inputs.get_value('Select one asset type')

        asset_name = inputs.get_value('Asset Name')
        sub_group = inputs.get_value('Sub Group')
        shading_name = inputs.get_value('Shading Name')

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
            Input.message_box(self.app, "Color Picker", "You must select a parameter before running this action")
            return

        item_path, param_name = current_path.rsplit('.', 1)
        value = self.app.cmds.ctrl.scenes.get_data(current_path, True)['Value']

        file = ''
        if isinstance(value, File):
            file = value.evaluated()
        elif isinstance(value, basestring) and os.path.exists(os.path.dirname(value)):
            file = value
        else:
            asker = Input('File Set: Warning')
            asker.add_text('The parameter you want to modify '
                           '<font color="orange" style="bold">is not a file</font>, '
                           'continue anyway ?')
            asker.add_button('Yes', 1)
            asker.add_button('No', 0)
            inputs = self.get_inputs(asker)
            if inputs.result != 1:
                return
        fname = QtWidgets.QFileDialog.getOpenFileName(None, 'VRAK File Set', file, '*', None,
                                                      QtWidgets.QFileDialog.DontUseNativeDialog)

        if fname:
            if isinstance(value, File):
                file = File(fname[0])
            else:
                file = fname[0]
            self.app.cmds.item.set_properties(item_path, [], **{param_name: file})

    def export_partitions(self):

        import maya.cmds
        scenename = maya.cmds.file(q=True, sn=True)
        json_filename = scenename.replace('\\', '/').replace('/_WORK_/', '/System/RVS/Repo/')\
                                 .replace('.ma', '.json').replace('setup/', 'sources/').replace('_setup', '')

        self.app.cmds.item.change_kind('ExportPartitions', [], '_wathever_', 'ExportPartitions')
        self.app.cmds.item.set_properties('ExportPartitions', [], filename=json_filename)
        self.app.cmds.item.set_properties('ExportPartitions', [], shapes='*')

        # set it as current selection
        self.app.cmds.item.current.set('ExportPartitions')

    def export_uv(self):

        import maya.cmds
        scenename = maya.cmds.file(q=True, sn=True)
        json_filename = scenename.replace('\\', '/').replace('/_WORK_/', '/System/RVS/Repo/').replace('.ma',
                                                                                                      '.json').replace(
            'setup/', 'sources/uv_').replace('_setup', '')

        self.app.cmds.item.change_kind('ExportUV', [], '_wathever_', 'ExportUV')
        self.app.cmds.item.set_properties('ExportUV', [], filename=json_filename)
        self.app.cmds.item.set_properties('ExportUV', [], shapes='*')

        # set it as current selection
        self.app.cmds.item.current.set('ExportUV')


def install_to(has_gui, plugins):
    if has_gui:
        plugins.add_gui_plugin(TDToolsGuiPlugin())
