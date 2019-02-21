import os

from slop.app.input import Input
from slop.edk.gui import GuiPlugin

from vrak.entities.value_types import Color, AColor, File


def message_box(app, title, message):
    inputs = Input(title)
    inputs.add_text(message)
    inputs.add_button('Ok', 0)
    if not app.has_gui():
        print "%s: %s" % (title, message)
    app.plugins().get_gui().get_inputs(inputs)


class TDToolsGuiPlugin(GuiPlugin):

    def install(self, slop_app, main_window):
        super(TDToolsGuiPlugin, self).install(slop_app, main_window)

        toolbar = main_window.get_toolbar('Tools')
        if toolbar is None:
            toolbar = main_window.add_toolbar('Tools')

        toolbar.addAction('[SAVE]', self.forced_saving)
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
        toolbar.addAction('[auto_VSL_shading_01]', self.auto_VSL_shading_01)
        toolbar.addAction('[Duplicate]', self.duplicate)
        toolbar.addAction('[Update Selector]', self.update_selector)

        toolbar = main_window.get_toolbar('Max')
        if toolbar is None:
            toolbar = main_window.add_toolbar('Max')

        if os.environ['USERNAME'] != 'max':
            toolbar.hide()

        toolbar.addAction('Render Test', self.render_test)
        toolbar.addAction('[BDS]', self.bds)
        toolbar.addAction('[Check Shading]', self.check_shading)
        toolbar.addAction('Create Missing Shad-Render vrak', self.create_missing_shad_render_vrak)
        toolbar = main_window.get_toolbar('llt')
        if toolbar is None:
            toolbar = main_window.add_toolbar('llt')

        if os.environ['USERNAME'] != 'llt':
            toolbar.hide()

        # toolbar.addAction('Render Settings : Vrak To Maya', self.applyRenderSettings_VtoM)
        toolbar.addAction('render Settings Tool', self.renderSettingsTool)
        # toolbar.addAction('TSN', self.tsn)
        # toolbar.addAction('render Settings Tool', self.renderSettingsTool02)
        # toolbar.addAction('check_shading', self.check_shading)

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

    def addToSelector(self):

        list_usr_attr = []

        list_all_transforms = maya.cmds.ls(shapes=True, transforms=True)
        for node in list_all_transforms:
            if maya.cmds.objExists(node + '.vrayUserAttributes'):
                usr_attr = str(maya.cmds.getAttr(node + '.vrayUserAttributes'))
                if '=sel' in usr_attr:
                    list_usr_attr.append(usr_attr.split('=')[0])

        inputs = Input('addToSelector')

        inputs.add_field('Select user attribut', 'select_one', list_usr_attr)

        inputs.add_button('Yes', 1)
        inputs.add_button('No, Cancel', 0)
        inputs = self.get_inputs(inputs)

        if inputs.result != 1:
            return

        string = ''
        curr = str(self.app.cmds.item.current.get())
        print curr
        list_selected = maya.cmds.ls(sl=True)
        for node in list_selected:
            if ':' in node:
                string = string + ' ' + '*' + node.split(':')[-1] + '*'

        # usr_attribut = inputs.get_value('Select user attribut')
        if not inputs.get_value('Select user attribut'):
            self.app.cmds.item.set_properties(curr, [], patterns=string)
        else:
            usr_attribut = inputs.get_value('Select user attribut')
            self.app.cmds.item.set_properties(curr, [], patterns='$' + usr_attribut + '* and (' + string + ')')

    def init_all_vsl_shading(self):

        asker = Input('Initialize all VSL shading')
        asker.add_text('Enter the path where the ShaderAssigns will be stored')
        asker.add_field('Path', 'string', self.app.cmds.item.current.get())
        asker.add_button('Create All', 1)
        asker.add_button('Cancel', 0)

        inputs = self.get_inputs(asker)
        if inputs.result != 1:
            return

        path = inputs.get_value('Path')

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

    def auto_VSL_shading_01(self):

        list_usr_attr = []

        list_all_transforms = maya.cmds.ls(shapes=True, transforms=True)
        for node in list_all_transforms:
            if maya.cmds.objExists(node + '.vrayUserAttributes'):
                usr_attr = str(maya.cmds.getAttr(node + '.vrayUserAttributes'))
                if '=sel' in usr_attr:
                    list_usr_attr.append(usr_attr.split('=')[0])

        inputs = Input('addToSelector')

        inputs.add_field('Select user attribut', 'select_one', list_usr_attr)

        inputs.add_button('Yes', 1)
        inputs.add_button('No, Cancel', 0)
        inputs = self.get_inputs(inputs)

        if inputs.result != 1:
            return

        curr = str(self.app.cmds.item.current.get())

        # curr = str(self.app.cmds.item.current.get())
        children = self.app.cmds.ctrl.scenes.get_children_ids(curr)
        print children
        for entity in children:
            print 'entity ----> ' + entity
            if 'vsl_path' not in entity:
                current_entity_name = entity.split('/')[-1]
                current_entity_path = entity.rsplit('/', 2)[0] + '/ASSIGN'
                print current_entity_name, current_entity_path

                shading_name = current_entity_name

                ass_path = current_entity_path + '/' + shading_name

                sel_path = ass_path + '/Sel'
                sel_path = sel_path.replace('//', '/')
                self.app.cmds.item.change_kind(sel_path, [], '_wathever_', 'Selector_V2')
                self.app.cmds.item.set_properties(sel_path, [], patterns='*')

                shadName = current_entity_name
                string = ''
                node_tps = []

                if maya.cmds.objExists(shadName):
                    sels = maya.cmds.hyperShade(objects=shadName)
                    list_selected = maya.cmds.ls(sl=True)
                    for node in list_selected:
                        if ".f[" in node:
                            # print node
                            node = node.split(".f[")[0]
                        node_tps.append(node)

                        # print node_tps
                    node_tps = list(set(node_tps))

                    # node = node_tps[0]
                    for node in node_tps:
                        # select shape
                        lsShapes = maya.cmds.listRelatives(node, s=1)
                        if lsShapes > 0:
                            node = lsShapes[0]

                        if ':' in node:
                            string = string + '*' + node.replace('Deformed', '').split(':')[-1] + '*' + ' '
                        else:
                            string = string + '*' + node.replace('Deformed', '') + '*' + ' '
                else:
                    maya.cmds.error("cant find network shading : SCRIPT CANT WORK ")

                usr_attribut = inputs.get_value('Select user attribut')
                self.app.cmds.item.set_properties(sel_path, [],
                                                  patterns='$' + usr_attribut + '* and (' + string[:-1] + ')')
                '''
                else:
                        #string = '*'+node+'*'
                        string = string+' '+'*'+node+'*'
                else:
                    maya.cmds.error( "cant find network shading : SCRIPT CANT WORK " )
                #usr_attribut = inputs.get_value('Select user attribut')

                self.app.cmds.item.set_properties(sel_path, [], patterns=string)
                '''
                ass_path = ass_path.replace('//', '/')
                self.app.cmds.item.change_kind(ass_path, [], '_wathever_', 'ShaderAssign')
                self.app.cmds.item.set_properties(ass_path, [], targets='@../' + current_entity_name + '/Sel')
                self.app.cmds.item.set_properties(ass_path, [], shader='../../VSL_Load/' + current_entity_name)

                self.app.cmds.item.current.set(sel_path)

    def colorPicker(self):
        import maya.cmds as cmds

        current_path = self.app.cmds.item.current.get()
        if not '.' in current_path:
            message_box(self.app, "Color Picker", "You must select a parameter before running this action")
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

    def renderSettingsTool02(self):
        # self.renderSettingsTool_dialog()
        pass

    def bds(self):

        current_path = self.app.cmds.item.current.get()
        children = self.app.cmds.ctrl.scenes.get_children_ids(current_path)

        inputs = Input('This is an example')
        inputs.add_text('Are you sure you want to click this button?')

        # example text input
        import getpass
        inputs.add_field('Your Name', 'str', getpass.getuser())

        # example multiline input
        inputs.add_field('Your Comment', 'multiline', 'this is\nmultilne text.\nYeah!')

        # example choice:
        inputs.add_field('Select Child', 'select_one', children)

        # example multi-choice:
        inputs.add_field('Select some colors', 'select_list', ['Red', 'Green', 'Blue', 'Black', 'White'])

        # example checkbox
        inputs.add_field('Also rule the World?', 'bool', True)

        # example hidden value
        inputs.add_field('last_action', 'hidden', 'sex')

        # example buttons:
        inputs.add_button('Yes', 1)
        inputs.add_button('No, Cancel, Stahp!', 0)
        inputs = self.get_inputs(inputs)

        if inputs.result != 1:
            return

        print 'Your the boss boss'

        # create an opinion:
        path = 'This/Is/Created/By/The/BDS/Button/' + inputs.get_value('Your Name')
        self.app.cmds.item.change_kind(path, [], '_wathever_', 'Selector')
        self.app.cmds.item.set_properties(path, [], patterns='*fucked*')
        # set it as current selection
        self.app.cmds.item.current.set(path)

    def check_shading(self):
        i = 0
        # get all opinions:
        scene = self.app.session().stage().scene()
        for path, item in scene.iteritems():
            print path
            i += 1
            ops = item.get_opinions(False, False)
            for op in ops:
                print 'op:', op.path()
                op_stage = op.stage()
                print '  stage:', op_stage.filename()
                if i > 10:
                    self.app.cmds.item.current.set(path)
                    return

    ################################

    def render_test(self):

        shading_path = 'ASSETS/1All/Shading'
        sel_path = shading_path + '/Sel'
        self.app.cmds.item.change_kind(sel_path, [], '_wathever_', 'Selector_V2')
        self.app.cmds.item.set_properties(sel_path, [], patterns='*')

        shad_path = shading_path + '/Mat'
        self.app.cmds.item.change_kind(shad_path, [], '_wathever_', 'BasicShader')

        ass_path = shading_path
        self.app.cmds.item.change_kind(ass_path, [], '_wathever_', 'ShaderAssign')
        self.app.cmds.item.set_properties(ass_path, [], targets='@./Sel')
        self.app.cmds.item.set_properties(ass_path, [], shader='./Mat')

        render_path = 'Renderer/RGB'
        self.app.cmds.item.change_kind(render_path, [], '_wathever_', 'Render')
        self.app.cmds.item.set_properties(render_path, [], entities='ASSETS')

        # set it as current selection
        self.app.cmds.item.current.set(shad_path)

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

        shad_path = '/'.join((asset_path, 'Mat'))
        self.app.cmds.item.change_kind(shad_path, [], '', 'BaseShader')

        sel_path = '/'.join((asset_path, 'Sel'))
        self.app.cmds.item.change_kind(sel_path, [], '', 'Selector_V2')
        self.app.cmds.item.set_properties(sel_path, [], patterns='$' + asset_name + '* and *' + shading_name + '*')

        self.app.cmds.item.change_kind(asset_path, [], '', 'ShaderAssign')
        self.app.cmds.item.set_properties(asset_path, [], targets='@./Sel')
        self.app.cmds.item.set_properties(asset_path, [], shader='./Mat')

        self.app.cmds.item.current.set(sel_path)

    ################################

    def update_selector(self):
        # get all opinions:
        scene = self.app.session().stage().scene()
        for path, item in scene.iteritems():
            kind = item.kind()
            if kind is not None and 'Selector' in kind:
                print 'Looking to selector %s' % (path,)
                need_to_change = False
                patterns = item.properties()['patterns']
                patterns_parts = patterns.split(' ')
                to_skip = ['not', 'and', 'or']
                for pattern in patterns_parts:
                    if any(pattern == v for v in to_skip):
                        continue
                    elif '$' in pattern and str('*') in pattern:
                        print 'Nothing to do ! "%s" might be already a compatible pattern with "$" and "\*"' % (
                        pattern,)
                    elif '$' in pattern and '=' in pattern:
                        print 'Nothing to do ! "%s" might be already a compatible pattern with "$" and "="' % (pattern,)
                    elif '$' in pattern and '=' not in pattern:
                        need_to_change = True
                        patterns = patterns.replace(pattern, pattern + '*')
                        print '----->>>>>>> Pattern "%s" has been changed for "%s"' % (pattern, path)
                    elif '$' not in pattern:
                        print 'Nothing to do ! "%s" does not use vray_user_attributes...' % (pattern,)
                    elif '$' not in pattern and str('*') not in pattern:
                        print 'Are your sure "%s" has a good pattern ? "%s"' % (path, pattern)
                    elif '$' not in pattern and str('*') not in pattern and '=' in pattern:
                        print 'Not sure "%s" has a good pattern, where is the "$"? "%s"' % (path, pattern)
                    else:
                        print 'What the fuck this pattern ? "%s"' % (pattern,)
                if need_to_change is True:
                    self.app.cmds.item.set_properties(path, [], patterns=patterns)

    def file_set(self):
        from qtpy import QtWidgets
        current_path = self.app.cmds.item.current.get()

        if not '.' in current_path:
            message_box(self.app, "Color Picker", "You must select a parameter before running this action")
            return

        item_path, param_name = current_path.rsplit('.', 1)
        value = self.app.cmds.ctrl.scenes.get_data(current_path, True)['Value']

        file = ''
        if isinstance(value, File):
            file = value.evaluated()
        elif isinstance(value, basestring):
            file = value
        else:
            asker = Input('File Set: Warning')
            asker.add_text('The parameter you want to modify '
                           '<font color="orange" style="bold">is not a file or a string</font>,'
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

    def create_missing_shad_render_vrak(self):
        def ask_perm(asset_name, vrak_name):
            inputs = Input('Create Vrak Stage')
            inputs.add_text('Create missing stage for %s:\n%s' % (asset_name, vrak_name))
            inputs.add_button('Yes', 1)
            inputs.add_button('Yes to all', 2)
            inputs.add_button('No', 0)
            inputs.add_button('No to all', -1)
            inputs = self.get_inputs(inputs)
            return inputs.result

        def create_vrak(vrak_name):
            with open(vrak_name, 'w') as fh:
                fh.write(
                    '# init from tool %s.%s.create_missing_shad_render_vrak()\n# (%s)\n\n' % (
                        __name__, self.__class__.__name__, __file__
                    )
                )

        ask = True

        stage = self.app.session().stage().filename()
        if stage is None:
            inputs = Input('Create Vrak Stage')
            inputs.add_text('You must have a Stage open for me to guess the current project :/')
            inputs.add_button('Ok')
            self.get_inputs(inputs)
            return

        work = stage.split('_WORK_')[0] + '/_WORK_/'
        shad = os.path.join(work, 'Bank', '3D', 'Shad')
        asset_types = ('ACTORS', 'DECORS', 'PROPS')
        for asset_type in asset_types:
            atp = os.path.join(shad, asset_type)
            families = os.listdir(atp)
            for family in families:
                fam_path = os.path.join(atp, family)
                assets = os.listdir(fam_path)
                for asset_name in assets:
                    vrak_name = os.path.join(
                        fam_path,
                        asset_name,
                        asset_name + '-Shad-Render',
                        asset_name + '-Shad-Render.vrak',
                    )
                    if not os.path.exists(vrak_name):
                        if ask:
                            r = ask_perm(asset_name, vrak_name)
                            if r == 2:
                                ask = False
                            elif r == -1:
                                return
                            elif r == 0:
                                continue
                        create_vrak(vrak_name)

    def renderSettingsTool(self):

        current_path = self.app.cmds.item.current.get()
        children = self.app.cmds.ctrl.scenes.get_children_ids(current_path)

        inputs = Input('render Settings Tool')
        # inputs.add_text('Are you sure you want to click this button?')

        # example buttons:
        inputs.add_button('Vrak To Maya', 0)
        inputs.add_button('Maya To vrak : All settings', 1)
        inputs.add_button('Maya To vrak : LayerOverrides Only', 2)

        inputs = self.get_inputs(inputs)

        if inputs.result == 0:
            print "0"
            self.applyRenderSettings_VtoM(0)
        if inputs.result == 1:
            print "1"
            self.applyRenderSettings_VtoM(1)
        if inputs.result == 2:
            print "2"
            self.applyRenderSettings_VtoM(2)

    def applyRenderSettings_VtoM(self, mode):

        print mode
        import maya.cmds
        # import maya.cmds as maya

        currSel = self.app.cmds.item.current.get()
        # currSel = 'SETTINGS/Hair'

        # transfert all parameters tout maya render settings
        # __

        scene = self.app.session().stage().scene(refreshed=True)
        lsItem_id = []

        for item_id, item in scene.iteritems():
            # print item_id, item
            if item_id is not None:
                if currSel in item_id:
                    print item
                    lsItem_id.append(item_id)
        print lsItem_id
        print '#######_________________________'

        # dictionnary
        # SettingsColorMapping_dic = {'type': 'cmap_type'}

        SSSRaytrace_VtoM = {
            'activate': 'globopt_mtl_SSSEnabled'
        }
        SSSRaytrace_MtoV = dict([reversed(i) for i in SSSRaytrace_VtoM.items()])

        SettingsColorMapping_VtoM = {
            'adaptation_only': 'cmap_adaptationOnly',
            'affect_background': 'cmap_affectBackground',
            'bright_mult': 'cmap_brightMult',
            'clamp_level': 'cmap_clampLevel',
            'clamp_output': 'cmap_clampOutput',
            'dark_mult': 'cmap_darkMult',
            'gamma': 'cmap_gamma',
            'linearWorkflow': 'cmap_linearworkflow',
            'subpixel_mapping': 'cmap_subpixelMapping',
            'type': 'cmap_type'
        }
        SettingsColorMapping_MtoV = dict([reversed(i) for i in SettingsColorMapping_VtoM.items()])

        SettingsDMCSampler_VtoM = {
            'adaptive_amount': 'dmcs_adaptiveAmount',
            'adaptive_min_samples': 'dmcs_adaptiveMinSamples',
            'adaptive_threshold': 'dmcs_adaptiveThreshold',
            # 'path_sampler_type': 'cmap_adaptationOnly',
            'random_seed': 'dmcs_randomSeed',
            'subdivs_mult': 'dmcs_subdivsMult',
            'time_dependent': 'dmcs_timeDependent',
            'use_local_subdivs': 'dmcs_useLocalSubdivs'
        }
        SettingsDMCSampler_MtoV = dict([reversed(i) for i in SettingsDMCSampler_VtoM.items()])

        SettingsGI_VtoM = {
            'ao_amount': 'aoAmount',
            'ao_on': 'aoOn',
            'ao_radius': 'aoRadius',
            'ao_subdivs': 'aoSubdivs',
            'contrast': 'contrast',
            'contrast_base': 'contrastBase',
            'on': 'giOn',
            'primary_engine': 'primaryEngine',
            'primary_multiplier': 'primaryMultiplier',
            'ray_distance': 'giRayDist',
            'ray_distance_on': 'giRayDistOn',
            'reflect_caustics': 'reflectiveCaustics',
            'refract_caustics': 'refractiveCaustics',
            'saturation': 'saturation',
            'secondary_engine': 'secondaryEngine',
            'secondary_multiplier': 'secondaryMultiplier'
        }
        SettingsGI_MtoV = dict([reversed(i) for i in SettingsGI_VtoM.items()])

        SettingsImageSampler_VtoM = {
            'dmc_maxSubdivs': 'dmcMaxSubdivs',
            'dmc_minSubdivs': 'dmcMinSubdivs',
            'dmc_threshold': 'dmcThreshold',
            'fixed_subdivs': 'fixedSubdivs',
            'min_shade_rate': 'minShadeRate',
            'progressive_bundleSize': 'progressiveBundleSize',
            'progressive_maxSubdivs': 'progressiveMaxSubdivs',
            'progressive_maxTime': 'progressiveMaxTime',
            'progressive_minSubdivs': 'progressiveMinSubdivs',
            'progressive_threshold': 'progressiveThreshold',
            'subdivision_edges': 'subdivEdges',
            'subdivision_jitter': 'subdivJitter',
            'subdivision_maxRate': 'subdivMaxRate',
            'subdivision_minRate': 'subdivMinRate',
            'subdivision_normals': 'subdivNormalsThreshold',
            'subdivision_normals_threshold': 'subdivThreshold',
            'subdivision_threshold': 'subdivThreshold',
            'type': 'samplerType'
        }
        SettingsImageSampler_MtoV = dict([reversed(i) for i in SettingsImageSampler_VtoM.items()])

        SettingsIrradianceMap_VtoM = {
            'auto_save': 'imap_autoSave',
            'auto_save_file': 'imap_autoSaveFile2',
            'calc_interp_samples': 'imap_calcInterpSamples',
            'check_sample_visibility': 'imap_checkSampleVisibility',
            'color_threshold': 'imap_colorThreshold',
            'detail_enhancement': 'imap_detailEnhancement',
            'detail_radius': 'imap_detailRadius',
            'detail_scale': 'imap_detailScale',
            'detail_subdivs_mult': 'imap_detailSubdivsMult',
            'distance_threshold': 'imap_distanceThreshold',
            'dont_delete': 'imap_dontDelete',
            'file': 'imap_fileName2',
            'interp_frames': 'imap_interpFrames',
            'interp_samples': 'imap_interpSamples',
            'interpolation_mode': 'imap_interpolationMode',
            'lookup_mode': 'imap_lookupMode',
            'max_rate': 'imap_maxRate',
            'min_rate': 'imap_minRate',
            'mode': 'imap_mode',
            'multipass': 'imap_multipass',
            # 'multiple_views': 'dmcMaxSubdivs',
            'normal_threshold': 'imap_normalThreshold',
            'randomize_samples': 'imap_randomizeSamples',
            'show_calc_phase': 'imap_showCalcPhase',
            'show_direct_light': 'imap_showDirectLight',
            'show_samples': 'imap_showSamples',
            'subdivs': 'imap_subdivs'
        }
        SettingsIrradianceMap_MtoV = dict([reversed(i) for i in SettingsIrradianceMap_VtoM.items()])

        SettingsLightCache_VtoM = {
            'retrace_enabled': 'useRetraceThreshold',
            'retrace_threshold': 'retraceThreshold',
            'sample_size': 'sampleSize',
            'show_calc_phase': 'showCalcPhase',
            'subdivs': 'subdivs',
            'use_for_glossy_rays': 'useForGlossy'
        }
        SettingsLightCache_MtoV = dict([reversed(i) for i in SettingsLightCache_VtoM.items()])

        SettingsOptions_VtoM = {
            'geom_backfaceCull': 'useRetraceThreshold',
            'geom_displacement': 'globopt_geom_displacement',
            'geom_doHidden': 'globopt_geom_doHidden',
            'gi_dontRenderImage': 'globopt_gi_dontRenderImage',
            'gi_texFilteringMultiplier': 'texFilterScaleMultiplier',
            'light_disableSelfIllumination': 'globopt_light_disableSelfIllumination',
            'light_doDefaultLights': 'globopt_light_doDefaultLights',
            'light_doHiddenLights': 'globopt_light_doHiddenLights',
            'light_doLights': 'globopt_light_doLights',
            'light_doShadows': 'globopt_light_doShadows',
            'light_onlyGI': 'globopt_light_onlyGI',
            'misc_abortOnMissingAsset': 'abortOnMissingAsset',
            'misc_lowThreadPriority': 'sys_low_thread_priority',
            'misc_transferAssets': 'transferAssets',
            'misc_useCachedAssets': 'useCachedAssets',
            'mtl_SSSEnabled': 'globopt_mtl_SSSEnabled',
            'mtl_doMaps': 'globopt_mtl_doMaps',
            'mtl_filterMaps': 'globopt_mtl_filterMaps',
            'mtl_glossy': 'globopt_mtl_glossy',
            'mtl_limitDepth': 'globopt_mtl_limitDepth',
            'mtl_maxDepth': 'globopt_mtl_maxDepth',
            'mtl_override_on': 'globopt_mtl_override_on',
            'mtl_reflectionRefraction': 'globopt_mtl_reflectionRefraction',
            'mtl_transpCutoff': 'globopt_mtl_transpCutoff',
            'mtl_transpMaxLevels': 'globopt_mtl_transpMaxLevels',
            'num_probabilistic_lights': 'globopt_num_probabilistic_lights',
            'probabilistic_lights_on': 'globopt_probabilistic_lights_on',
            'ray_bias': 'sh_ray_bias',
            'ray_max_intensity': 'globopt_ray_maxIntens',
            'ray_max_intensity_on': 'globopt_ray_maxIntens_on',

        }
        SettingsOptions_MtoV = dict([reversed(i) for i in SettingsOptions_VtoM.items()])

        SettingsRaycaster_VtoM = {
            'dynMemLimit': 'sys_rayc_dynMemLimit',
            'embreeHair': 'sys_embreeHair',
            'embreeLowMemory': 'sys_embreeLowMemory',
            'embreeRayPackets': 'sys_embreeRayPackets',
            'embreeUse': 'sys_embreeUse',
            'embreeUseMB': 'sys_embreeUseMB'
        }
        SettingsRaycaster_MtoV = dict([reversed(i) for i in SettingsRaycaster_VtoM.items()])

        SettingsRegionsGenerator_VtoM = {
            'seqtype': 'sys_regsgen_seqtype',
            'xc': 'sys_regsgen_xc',
            'yc': 'sys_regsgen_yc'
        }
        SettingsRegionsGenerator_MtoV = dict([reversed(i) for i in SettingsRegionsGenerator_VtoM.items()])

        if mode == 0:  # Vrak To maya
            for Item_id in lsItem_id:

                # SSSRaytrace
                # --------------------
                if 'SSSRaytrace' in Item_id:
                    for term in SSSRaytrace_VtoM:
                        eval('maya.cmds.setAttr(\'vraySettings.' + SSSRaytrace_VtoM[
                            term] + '\',scene.get_entities(Item_id)[0].' + term + ')')
                    print "---------->     initializing : \"SSSRaytrace\""

                # SettingsColorMapping
                # --------------------
                if 'SettingsColorMapping' in Item_id:
                    for term in SettingsColorMapping_VtoM:
                        eval('maya.cmds.setAttr(\'vraySettings.' + SettingsColorMapping_VtoM[
                            term] + '\',scene.get_entities(Item_id)[0].' + term + ')')
                    print "---------->     initializing : \"SettingsColorMapping\""

                # SettingsDMCSampler
                # --------------------
                if 'SettingsDMCSampler' in Item_id:
                    for term in SettingsDMCSampler_VtoM:
                        eval('maya.cmds.setAttr(\'vraySettings.' + SettingsDMCSampler_VtoM[
                            term] + '\',scene.get_entities(Item_id)[0].' + term + ')')
                    print "---------->     initializing : \"SettingsDMCSampler\""
                # SettingsGI
                # --------------------
                if 'SettingsGI' in Item_id:
                    for term in SettingsGI_VtoM:
                        eval('maya.cmds.setAttr(\'vraySettings.' + SettingsGI_VtoM[
                            term] + '\',scene.get_entities(Item_id)[0].' + term + ')')
                    print "---------->     initializing : \"SettingsGI\""

                # SettingsImageSampler
                # --------------------
                if 'SettingsImageSampler' in Item_id:
                    for term in SettingsImageSampler_VtoM:
                        eval('maya.cmds.setAttr(\'vraySettings.' + SettingsImageSampler_VtoM[
                            term] + '\',scene.get_entities(Item_id)[0].' + term + ')')
                    print "---------->     initializing : \"SettingsImageSampler\""
                # SettingsIrradianceMap
                # --------------------
                if 'SettingsIrradianceMap' in Item_id:
                    for term in SettingsIrradianceMap_VtoM:
                        if term == 'auto_save_file' or term == 'file':
                            # print term
                            eval('maya.cmds.setAttr(\'vraySettings.' + SettingsIrradianceMap_VtoM[
                                term] + '\',scene.get_entities(Item_id)[0].' + term + ', type=\'string\')')
                        else:
                            # print 'pouet'
                            eval('maya.cmds.setAttr(\'vraySettings.' + SettingsIrradianceMap_VtoM[
                                term] + '\',scene.get_entities(Item_id)[0].' + term + ')')
                    print "---------->     initializing : \"SettingsIrradianceMap\""
                # SettingsLightCache
                # --------------------
                if 'SettingsLightCache' in Item_id:
                    for term in SettingsLightCache_VtoM:
                        eval('maya.cmds.setAttr(\'vraySettings.' + SettingsLightCache_VtoM[
                            term] + '\',scene.get_entities(Item_id)[0].' + term + ')')
                    print "---------->     initializing : \"SettingsLightCache\""
                # SettingsOptions
                # --------------------
                if 'SettingsOptions' in Item_id:
                    for term in SettingsOptions_VtoM:
                        eval('maya.cmds.setAttr(\'vraySettings.' + SettingsOptions_VtoM[
                            term] + '\',scene.get_entities(Item_id)[0].' + term + ')')
                    print "---------->     initializing : \"SettingsOptions\""
                # SettingsRaycaster
                # --------------------
                if 'SettingsRaycaster' in Item_id:
                    for term in SettingsRaycaster_VtoM:
                        eval('maya.cmds.setAttr(\'vraySettings.' + SettingsRaycaster_VtoM[
                            term] + '\',scene.get_entities(Item_id)[0].' + term + ')')
                    print "---------->     initializing : \"SettingsRaycaster\""
                # SettingsRegionsGenerator
                # --------------------
                if 'SettingsRegionsGenerator' in Item_id:
                    for term in SettingsRegionsGenerator_VtoM:
                        eval('maya.cmds.setAttr(\'vraySettings.' + SettingsRegionsGenerator_VtoM[
                            term] + '\',scene.get_entities(Item_id)[0].' + term + ')')
                    print "---------->     initializing : \"SettingsRegionsGenerator\""

        if mode == 1:  # maya To Vrak
            for Item_id in lsItem_id:

                # SSSRaytrace
                # --------------------
                if 'SSSRaytrace' in Item_id:
                    for term in SSSRaytrace_MtoV:
                        current_path = currSel + '/SSSRaytrace'
                        getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                        eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' + SSSRaytrace_MtoV[
                            term] + ' = ' + str(getAttrValue) + ')')
                    print "---------->     initializing : \"SSSRaytrace\""

                # SettingsColorMapping
                # --------------------
                if 'SettingsColorMapping' in Item_id:
                    for term in SettingsColorMapping_MtoV:
                        current_path = currSel + '/SettingsColorMapping'
                        # print "---->   current_path = "+current_path
                        getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                        # print getAttrValue
                        print ('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                               SettingsColorMapping_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                        eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                             SettingsColorMapping_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                    print "---------->     initializing : \"SettingsColorMapping\""

                # SettingsDMCSampler
                # --------------------
                if 'SettingsDMCSampler' in Item_id:
                    for term in SettingsDMCSampler_MtoV:
                        current_path = currSel + '/SettingsDMCSampler'
                        getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                        eval(
                            'self.app.cmds.item.set_properties(\'' + current_path + '\', [],' + SettingsDMCSampler_MtoV[
                                term] + ' = ' + str(getAttrValue) + ')')
                    print "---------->     initializing : \"SettingsDMCSampler\""

                # SettingsGI
                # --------------------
                if 'SettingsGI' in Item_id:
                    for term in SettingsGI_MtoV:
                        current_path = currSel + '/SettingsGI'
                        getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                        eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' + SettingsGI_MtoV[
                            term] + ' = ' + str(getAttrValue) + ')')
                    print "---------->     initializing : \"SettingsGI\""

                # SettingsImageSampler
                # --------------------
                if 'SettingsImageSampler' in Item_id:
                    for term in SettingsImageSampler_MtoV:
                        current_path = currSel + '/SettingsImageSampler'
                        getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                        eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                             SettingsImageSampler_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                    print "---------->     initializing : \"SettingsImageSampler\""

                # SettingsIrradianceMap
                # --------------------
                if 'SettingsIrradianceMap' in Item_id:
                    for term in SettingsIrradianceMap_MtoV:
                        current_path = currSel + '/SettingsIrradianceMap'
                        getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                        if SettingsIrradianceMap_MtoV[term] == 'auto_save_file' or SettingsIrradianceMap_MtoV[
                            term] == 'file':
                            eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                                 SettingsIrradianceMap_MtoV[term] + ' = \'' + str(getAttrValue) + '\')')
                        else:
                            eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                                 SettingsIrradianceMap_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                    print "---------->     initializing : \"SettingsIrradianceMap\""

                # SettingsLightCache
                # --------------------
                if 'SettingsLightCache' in Item_id:
                    for term in SettingsLightCache_MtoV:
                        current_path = currSel + '/SettingsLightCache'
                        getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                        eval(
                            'self.app.cmds.item.set_properties(\'' + current_path + '\', [],' + SettingsLightCache_MtoV[
                                term] + ' = ' + str(getAttrValue) + ')')
                    print "---------->     initializing : \"SettingsLightCache\""

                # SettingsOptions
                # --------------------
                if 'SettingsOptions' in Item_id:
                    for term in SettingsOptions_MtoV:
                        current_path = currSel + '/SettingsOptions'
                        getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                        eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' + SettingsOptions_MtoV[
                            term] + ' = ' + str(getAttrValue) + ')')
                    print "---------->     initializing : \"SettingsOptions\""

                # SettingsRaycaster
                # --------------------
                if 'SettingsRaycaster' in Item_id:
                    for term in SettingsRaycaster_MtoV:
                        current_path = currSel + '/SettingsRaycaster'
                        getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                        eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' + SettingsRaycaster_MtoV[
                            term] + ' = ' + str(getAttrValue) + ')')
                    print "---------->     initializing : \"SettingsRaycaster\""

                # SettingsRegionsGenerator
                # --------------------
                if 'SettingsRegionsGenerator' in Item_id:
                    for term in SettingsRegionsGenerator_MtoV:
                        current_path = currSel + '/SettingsRegionsGenerator'
                        getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                        eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                             SettingsRegionsGenerator_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                    print "---------->     initializing : \"SettingsRegionsGenerator\""

        if mode == 2:  # maya To Vrak only layersOverrides
            rlayer = maya.cmds.editRenderLayerGlobals(query=True, currentRenderLayer=True)
            rlOvrs = maya.cmds.listConnections(rlayer + '.adjustments', p=True, c=True)
            stock_Ovs = []

            print '----------> list of Overrides :'
            for Ov in rlOvrs:
                if 'vraySettings' in Ov:
                    print '     ------------------>  ' + Ov
                    stock_Ovs.append(Ov)

            for Item_id in lsItem_id:

                # SSSRaytrace
                # --------------------
                if 'SSSRaytrace' in Item_id:
                    for term in SSSRaytrace_MtoV:
                        current_path = currSel + '/SSSRaytrace'
                        # print 'term :' + term
                        for stock_Ov in stock_Ovs:
                            if stock_Ov == 'vraySettings.' + term:
                                print 'found a match : ' + stock_Ov
                                getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                                # print getAttrValue
                                print ('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                                       SSSRaytrace_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                                eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                                     SSSRaytrace_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                                print "---------->     initializing : \"SSSRaytrace\""

                # SettingsColorMapping
                # --------------------
                if 'SettingsColorMapping' in Item_id:
                    for term in SettingsColorMapping_MtoV:
                        current_path = currSel + '/SettingsColorMapping'
                        # print 'term :'+term
                        for stock_Ov in stock_Ovs:
                            if stock_Ov == 'vraySettings.' + term:
                                print 'found a match : ' + stock_Ov
                                getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                                # print getAttrValue
                                eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                                     SettingsColorMapping_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                                print "---------->     initializing : \"SettingsColorMapping\""

                # SettingsDMCSampler
                # --------------------
                if 'SettingsDMCSampler' in Item_id:
                    for term in SettingsDMCSampler_MtoV:
                        current_path = currSel + '/SettingsDMCSampler'
                        # print 'term :'+term
                        for stock_Ov in stock_Ovs:
                            if stock_Ov == 'vraySettings.' + term:
                                print 'found a match : ' + stock_Ov
                                getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                                # print getAttrValue
                                eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                                     SettingsDMCSampler_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                                print "---------->     initializing : \"SettingsDMCSampler\""

                # SettingsGI
                # --------------------
                if 'SettingsGI' in Item_id:
                    for term in SettingsGI_MtoV:
                        current_path = currSel + '/SettingsGI'
                        # print 'term :'+term
                        for stock_Ov in stock_Ovs:
                            if stock_Ov == 'vraySettings.' + term:
                                print 'found a match : ' + stock_Ov
                                getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                                # print getAttrValue
                                eval(
                                    'self.app.cmds.item.set_properties(\'' + current_path + '\', [],' + SettingsGI_MtoV[
                                        term] + ' = ' + str(getAttrValue) + ')')
                                print "---------->     initializing : \"SettingsGI\""

                # SettingsImageSampler
                # --------------------
                if 'SettingsImageSampler' in Item_id:
                    for term in SettingsImageSampler_MtoV:
                        current_path = currSel + '/SettingsImageSampler'
                        # print 'term :'+term
                        for stock_Ov in stock_Ovs:
                            if stock_Ov == 'vraySettings.' + term:
                                print 'found a match : ' + stock_Ov
                                getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                                # print getAttrValue
                                eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                                     SettingsImageSampler_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                                print "---------->     initializing : \"SettingsImageSampler\""

                # SettingsIrradianceMap
                # --------------------
                if 'SettingsIrradianceMap' in Item_id:
                    for term in SettingsIrradianceMap_MtoV:
                        current_path = currSel + '/SettingsIrradianceMap'
                        # print 'term :'+term
                        for stock_Ov in stock_Ovs:
                            if stock_Ov == 'vraySettings.' + term:
                                print 'found a match : ' + stock_Ov
                                getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                                if SettingsIrradianceMap_MtoV[term] == 'auto_save_file' or SettingsIrradianceMap_MtoV[
                                    term] == 'file':
                                    eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                                         SettingsIrradianceMap_MtoV[term] + ' = \'' + str(getAttrValue) + '\')')
                                else:
                                    eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                                         SettingsIrradianceMap_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                                print "---------->     initializing : \"SettingsIrradianceMap\""

                # SettingsLightCache
                # --------------------
                if 'SettingsLightCache' in Item_id:
                    for term in SettingsLightCache_MtoV:
                        current_path = currSel + '/SettingsLightCache'
                        # print 'term :'+term
                        for stock_Ov in stock_Ovs:
                            if stock_Ov == 'vraySettings.' + term:
                                print 'found a match : ' + stock_Ov
                                getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                                # print getAttrValue
                                eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                                     SettingsLightCache_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                                print "---------->     initializing : \"SettingsLightCache\""

                # SettingsOptions
                # --------------------
                if 'SettingsOptions' in Item_id:
                    for term in SettingsOptions_MtoV:
                        current_path = currSel + '/SettingsOptions'
                        # print 'term :'+term
                        for stock_Ov in stock_Ovs:
                            if stock_Ov == 'vraySettings.' + term:
                                print 'found a match : ' + stock_Ov
                                getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                                # print getAttrValue
                                eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                                     SettingsOptions_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                                print "---------->     initializing : \"SettingsOptions\""

                # SettingsRaycaster
                # --------------------
                if 'SettingsRaycaster' in Item_id:
                    for term in SettingsRaycaster_MtoV:
                        current_path = currSel + '/SettingsRaycaster'
                        # print 'term :'+term
                        for stock_Ov in stock_Ovs:
                            if stock_Ov == 'vraySettings.' + term:
                                print 'found a match : ' + stock_Ov
                                getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                                # print getAttrValue
                                eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                                     SettingsRaycaster_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                                print "---------->     initializing : \"SettingsRaycaster\""

                # SettingsRegionsGenerator
                # --------------------
                if 'SettingsRegionsGenerator' in Item_id:
                    for term in SettingsRegionsGenerator_MtoV:
                        current_path = currSel + '/SettingsRegionsGenerator'
                        # print 'term :'+term
                        for stock_Ov in stock_Ovs:
                            if stock_Ov == 'vraySettings.' + term:
                                print 'found a match : ' + stock_Ov
                                getAttrValue = maya.cmds.getAttr('vraySettings.' + term)
                                # print getAttrValue
                                eval('self.app.cmds.item.set_properties(\'' + current_path + '\', [],' +
                                     SettingsRegionsGenerator_MtoV[term] + ' = ' + str(getAttrValue) + ')')
                                print "---------->     initializing : \"SettingsRegionsGenerator\""


def install_to(has_gui, plugins):
    if has_gui:
        plugins.add_gui_plugin(TDToolsGuiPlugin())
