from slop.app.input import Input
from slop.edk.gui import GuiPlugin as _GuiPlugin


class VRAKGuiPlugin(_GuiPlugin):

    def install(self, slop_app, main_window):
        super(VRAKGuiPlugin, self).install(slop_app, main_window)
        
        toolbar = main_window.get_toolbar('VRAK Render')
        if toolbar is None:
            toolbar = main_window.add_toolbar('VRAK Render')

        icon = self.app.plugins().resources().get_icon(('vrak.gui', 'execute'))
        toolbar.addAction(icon, 'Render', self.render)
                
        icon = self.app.plugins().resources().get_icon(('vrak.gui', 're_execute'))
        toolbar.addAction(icon, 'Re-Render', self.re_render)
                
        toolbar = main_window.get_toolbar('VRAK Tools')
        if toolbar is None:
            toolbar = main_window.add_toolbar('VRAK Tools')
        toolbar.addAction('Check VRAK', self.check_vrak)

        main_window.add_key_handler('\x7f', self.delete_item)  # '\x7f' = suppr
        main_window.add_key_handler('h', self.hide_item)

    def delete_item(self):
        self.app.cmds.ctrl.scenes.ui_delete_item(self.app.cmds.item.current.get(), [])

    def hide_item(self):
        activate = True
        for item_id in self.main_window.get_scene_selected_items():
            item = self.app.session().stage().scene().get(item_id)
            if item.is_active():
                activate = False
                break
        if activate:
            self.app.cmds.item.activate(self.app.cmds.item.current.get(),
                                        self.main_window.get_scene_selected_items())
        else:
            self.app.cmds.item.desactivate(self.app.cmds.item.current.get(),
                                           self.main_window.get_scene_selected_items())

    def render(self):
        render_eid = self.app.cmds.vrak.ctrl.select_render()
        if render_eid is not None:
            self.app.cmds.item.execute(render_eid, [], exec_name='render')
    
    def re_render(self):
        render_eid = self.app.cmds.vrak.ctrl.get_last_render_id()
        if render_eid is None:
            return self.render()

        if render_eid is not None:
            self.app.cmds.item.execute(render_eid, [])

    def check_vrak(self):
        result = []
        scene = self.app.session().stage().scene(refreshed=True)

        for item_id, item in scene.iteritems():
            try:
                if item.kind():
                    try:
                        item.entity()
                    except RuntimeError:
                        result.append("Item <b>%s</b> is not valid: Cannot find any entity for <b>%s</b>"
                                      % (item.path(), item.kind()))
                        continue
                    item.entity().get_report(self.app)
                if not item.scene():
                    result.append("Item <b>%s</b> is not valid: It doesn't have any scene" % (item.path()))
                if not item.kind() and not item.children_paths:
                    result.append("Item <b>%s</b> is useless" % (item.path()))
            except Exception as e:
                result.append("Item <b>%s</b> is not valid:\n%s" % (item.path(), e.message))

        Input.message_box(self.app, "Check VRAK", 'Report:' + '<br/>\n - '.join([''] + result))
