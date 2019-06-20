import os

from slop.app.input import FormInput
from slop.edk.gui import GuiPlugin as _GuiPlugin

from kabaret.app.ui.gui.styles import Style, StylesManager


class MyStyle(Style):
    '''
    This is to show how to add a style to the app, and make it the default one.
    Beware that a style needs more than this to be readable (tabbed dock window and
    splitters need some luvin'!)
    '''

    STYLE_NAME = 'Kabaret_2_Default'

    def __init__(self):
        super(MyStyle, self).__init__(MyStyle.STYLE_NAME)
        self.targets = set()

    def apply(self, widget):
        from qtpy import QtWidgets, QtCore, QtGui

        settings = QtCore.QSettings()

        if settings.value('style', ''):
            QtWidgets.QApplication.setStyle(QtWidgets.QStyleFactory.create(settings.value('style')))

        settings.beginGroup('colors')

        # setup the palette
        palette = QtWidgets.QApplication.palette()
        # A color to indicate a selected item or the current item. By default, the highlight color is Qt.darkBlue.
        palette.setColor(QtGui.QPalette.Highlight, settings.value('highlight', QtGui.QColor(80, 25, 25)))
        palette.setColor(QtGui.QPalette.HighlightedText, settings.value('highlighted_text', QtGui.QColor(220, 240, 240)))
        palette.setColor(QtGui.QPalette.WindowText, settings.value('window_text', QtGui.QColor(210, 210, 210)))
        palette.setColor(QtGui.QPalette.Disabled, QtGui.QPalette.WindowText,
                         settings.value('window_text', QtGui.QColor(170, 170, 170)))
        palette.setColor(QtGui.QPalette.Window, settings.value('window', QtGui.QColor(60, 60, 60)))
        palette.setColor(QtGui.QPalette.Disabled, QtGui.QPalette.Window,
                         settings.value('window', QtGui.QColor(125, 125, 125)))
        palette.setColor(QtGui.QPalette.Text, settings.value('text', QtGui.QColor(200, 200, 200)))
        palette.setColor(QtGui.QPalette.Base, settings.value('base', QtGui.QColor(42, 42, 42)))
        palette.setColor(QtGui.QPalette.Disabled, QtGui.QPalette.Base,
                         settings.value('text', QtGui.QColor(70, 70, 70)))
        palette.setColor(QtGui.QPalette.Dark, settings.value('dark', QtGui.QColor(35, 35, 35)))
        palette.setColor(QtGui.QPalette.Light, settings.value('light', QtGui.QColor(70, 60, 60)))
        palette.setColor(QtGui.QPalette.Mid, settings.value('mid', QtGui.QColor(60, 28, 35)))
        palette.setColor(QtGui.QPalette.Midlight, settings.value('midlight', QtGui.QColor(225, 210, 215)))
        palette.setColor(QtGui.QPalette.Button, settings.value('button', QtGui.QColor(60, 60, 62)))
        palette.setColor(QtGui.QPalette.ButtonText, settings.value('button_text', QtGui.QColor(220, 220, 220)))

        settings.endGroup()

        widget.setPalette(palette)

        self.apply_css(widget, self.get_css())

        font = QtGui.QFont(QtWidgets.QApplication.font().family(), 10)
        font = settings.value('font', font)
        widget.setFont(font)

        QtWidgets.QApplication.setStyle(QtWidgets.QStyleFactory.create("Plastique"))

        self.targets.add(widget)

    def update(self):
        for target in self.targets:
            self.apply(target)

    def get_css(self):
        import os
        from kabaret.app.ui.gui.styles import dark

        dark_folder = os.path.dirname(dark.__file__)
        css_file = os.path.join(dark_folder, 'dark_style.css')
        with open(css_file, 'r') as r:
            css = r.read()

        this_folder = os.path.dirname(__file__)
        css_file = os.path.join(this_folder, 'override.css')
        with open(css_file, 'r') as r:
            css = '\n\n'.join((css, r.read()))

        return css


class VRAKGuiPlugin(_GuiPlugin):

    def install(self, slop_app, main_window):
        from qtpy import QtGui

        super(VRAKGuiPlugin, self).install(slop_app, main_window)

        try:
            import maya.cmds
        except ImportError:
            style = MyStyle()
            StylesManager.get().apply_style(MyStyle.STYLE_NAME)
            style.apply(main_window)
        else:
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
        main_window.add_key_handler('F5', self.refresh_item)

        main_window.setWindowIcon(QtGui.QIcon(os.path.join(os.path.dirname(__file__), 'VrakIcon')))

    def delete_item(self):
        self.app.cmds.ctrl.scenes.ui_delete_item(self.app.cmds.item.current.get(),
                                                 self.main_window.get_scene_selected_items())

    def refresh_item(self):
        self.app.cmds.ctrl.opinions.refresh(self.app.cmds.item.current.get(), self.main_window.get_scene_selected_items())
        self.app.cmds.ctrl.scenes.refresh(self.app.cmds.item.current.get(), self.main_window.get_scene_selected_items())
        self.app.cmds.ctrl.item_opinions.refresh(self.app.cmds.item.current.get(), self.main_window.get_scene_selected_items())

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
        from qtpy import QtWidgets, QtCore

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
                if 'shapes' in item.properties():
                    result.append("Warning: Item <b>%s</b> has the property \"shapes\", should be targets" % (item.path()))
            except Exception as e:
                result.append("Item <b>%s</b> is not valid:\n%s" % (item.path(), e.message))
        if not result:
            result = ['No error found']
        messageBox = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Information, "Check Vrak",
                                           'Report:' + '<br/>\n - '.join([''] + result), QtWidgets.QMessageBox.Ok,
                                           self.main_window)
        messageBox.setWindowFlags(QtCore.Qt.Window | QtCore.Qt.CustomizeWindowHint)
        messageBox.setWindowModality(QtCore.Qt.NonModal)
        messageBox.show()
