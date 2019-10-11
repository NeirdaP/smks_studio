'''

to reload code in maya:

import smks_studio.organ.assets.maya.playblast_manager
reload(smks_studio.organ.assets.maya.playblast_manager)
import smks_studio.flow.organ.organ_procs.maya.playblast_gui
reload(smks_studio.flow.organ.organ_procs.maya.playblast_gui)

'''

import time
import traceback
import tempfile
import os

from qtpy import QtCore
from qtpy import QtGui, QtWidgets

# from . import cmds
from ..assets.maya import playblast_manager


# from smks.appli.common.view import AntiSlotCrash
# from smks.appli.common.w.ctrlwidget import CtrlWidget
# from smks.appli.modules.actions.actions_model import ExploreAction
# from smks.appli.modules.actions.viewers import PDPlayerAction, MediaPlayerClassicAction
# from smks.shell.action import PathActionContext


#def AntiSlotCrash(meth):
#    '''
#    There is a bug in PyQt under nuke and maya that
#    make the app crash when a slot receives a sip 
#    wrapper in its argument. (When the garbage collector
#    calls delete on it)
#    
#    This decorator prevents the crash by avoiding
#    the sip.delete call on those arguments.
#    It does not prevent all crashes I guess (like
#    when you keep a reference to the sip wrapper...)
#    and is a big source of leak, but it
#    will let us work until new versions of PyQt are
#    embedded in nuke and maya...
#    
#    '''
#    # Uncomment next line to desactivate AntiSlotCrash:
#    #return meth
#
#    import sip
#    from functools import wraps
#    
#    @wraps(meth)
#    def wrap(self, *args, **kwargs):
#        ret = meth(self, *args, **kwargs)
#        for a in list(args)+kwargs.values():
#            if isinstance(a, sip.simplewrapper):
#                print 'SIP DELETE', a
#                sip.setdeleted(a)
#        return ret
#    return wrap


class CtrlWidget(QtWidgets.QWidget):
    '''
    This widget can create a variety of control
    widget on itself (or, sometimes another widget).
    
    See _add_* methods
    '''
    _LABEL_W = 100
    _CTRL_W = 250
    
    def __init__(self, parent):
        super(CtrlWidget, self).__init__(parent)

    def _add_buttons(self, parent, *labels):
        bl = []
        lo = QtWidgets.QHBoxLayout()
        for label in labels:
            if label is None:
                lo.addStretch()
                continue
            b = QtWidgets.QPushButton(label, parent)
            lo.addWidget(b)
            bl.append(b)
        parent.layout().addLayout(lo)
        return bl
    
    def _add_group(self, name, in_layout=None):
        group = QtWidgets.QGroupBox(name, self)
        if in_layout is None:
            in_layout = self.layout()
        in_layout.addWidget(group)
        lo = QtWidgets.QVBoxLayout()
        group.setLayout(lo)
        return group
    
    def _make_field_lb(self, label, parent):
        lb = QtWidgets.QLabel(label, parent)
        lb.setAlignment(QtCore.Qt.AlignCenter|QtCore.Qt.AlignRight)
        lb.setMinimumWidth(self._LABEL_W)
        return lb
    
    def _add_le(self, parent, label, value=''):
        layout = QtWidgets.QHBoxLayout()
        lb = self._make_field_lb(label, parent)
        layout.addWidget(lb)
        le = QtWidgets.QLineEdit(value, parent)
        layout.addWidget(le)
        parent.layout().addLayout(layout)
        return le
    
    def _add_tools(self, parent, layout, *tools):
        if not tools:
            return None
        tool_butt = QtWidgets.QToolButton(parent)
        tool_butt.setPopupMode(tool_butt.InstantPopup)
        layout.addWidget(tool_butt)
        tool_butt._actions = {}
        for tool in tools:
            if tool is None:
                a = QtWidgets.QAction(tool_butt)
                a.setSeparator(True)
                tool_butt.addAction(a)
                continue
            a = QtWidgets.QAction(tool, tool_butt)
            tool_butt.addAction(a)
            tool_butt._actions[tool] = a
        return tool_butt
    
    def _add_combo(self, parent, label, *tools):
        layout = QtWidgets.QHBoxLayout()
        lb = self._make_field_lb(label, parent)
        layout.addWidget(lb)
        cb = QtWidgets.QComboBox(parent)
        cb.setMinimumWidth(self._CTRL_W)
        layout.addWidget(cb)
        tool_butt = self._add_tools(parent, layout, *tools)
        layout.addStretch(10)
        parent.layout().addLayout(layout)
        if tool_butt:
            return cb, tool_butt
        return cb
    
    def _add_check(self, parent, label):
        layout = QtWidgets.QHBoxLayout()
        lb = self._make_field_lb(label, parent)
        layout.addWidget(lb)
        cb = QtWidgets.QCheckBox('', parent)
        layout.addWidget(cb)
        layout.addStretch(10)
        parent.layout().addLayout(layout)
        return cb
    
    def _add_combo_check(self, parent, label, check_label):
        layout = QtWidgets.QHBoxLayout()
        lb = self._make_field_lb(label, parent)
        layout.addWidget(lb)
        cb = QtWidgets.QComboBox(parent)
        cb.setMinimumWidth(self._CTRL_W)
        layout.addWidget(cb)
        check = QtWidgets.QCheckBox(check_label, parent)
        layout.addWidget(check)
        layout.addStretch(10)
        parent.layout().addLayout(layout)
        return cb, check
    
    def _add_int_slider(self, parent, label, min_value, max_value):
        layout = QtWidgets.QHBoxLayout()
        lb = self._make_field_lb(label, parent)
        layout.addWidget(lb)
        le = QtWidgets.QLineEdit(str(min_value), parent)
        le.setValidator(QtGui.QIntValidator(min_value, max_value, parent))
        le.setMinimumWidth(self._CTRL_W)
        le.setMaximumWidth(self._CTRL_W)
        layout.addWidget(le)
        sl = QtWidgets.QSlider(QtCore.Qt.Horizontal, parent)
        sl.setMinimum(min_value)
        sl.setMaximum(max_value)
        sl.wheelEvent = lambda e: None # disable wheel event
        sl.connect(
            sl, 
            QtCore.SIGNAL('valueChanged(int)'),
            lambda v: (
                le.setText(str(v)), le.emit(QtCore.SIGNAL('textEdited(const QString&)'), str(v))
            )
        )
        layout.addWidget(sl)
        parent.layout().addLayout(layout)
        return le, sl
    
    def _add_int(self, parent, label, *tools):
        layout = QtWidgets.QHBoxLayout()
        lb = self._make_field_lb(label, parent)
        layout.addWidget(lb)
        le = QtWidgets.QLineEdit(parent)
        le.setValidator(QtGui.QIntValidator(parent))
        le.setMinimumWidth(self._CTRL_W)
        le.setMaximumWidth(self._CTRL_W)
        layout.addWidget(le)
        tool_butt = self._add_tools(parent, layout, *tools)
        layout.addStretch(10)
        parent.layout().addLayout(layout)
        if tool_butt:
            return le, tool_butt
        return le
    
    def _add_bool(self, parent, label, *tools):
        layout = QtWidgets.QHBoxLayout()
        lb = self._make_field_lb(label, parent)
        layout.addWidget(lb)
        cb = QtWidgets.QCheckBox(parent)
        cb.setMinimumWidth(self._CTRL_W)
        cb.setMaximumWidth(self._CTRL_W)
        layout.addWidget(cb)
        tool_butt = self._add_tools(parent, layout, *tools)
        layout.addStretch(10)
        parent.layout().addLayout(layout)
        if tool_butt:
            return cb, tool_butt
        return cb
    
    def _add_listbox(self, parent):
        layout = QtWidgets.QHBoxLayout()
        lb = QtWidgets.QListWidget(parent)
        lb.setFont(QtGui.QFont('Courier', 9))
        lb.setMinimumHeight(300)
        lb.setMinimumWidth(self._LABEL_W+parent.layout().spacing()+self._CTRL_W)
        layout.addWidget(lb)
        parent.layout().addLayout(layout)
        return lb


class PlayBlastHUDParams(object):

    def __init__(self):
        super(PlayBlastHUDParams, self).__init__()
        self.parent = None
        self.group = None
        self.hud_size = None
        self.font_size = None
        self.hud_background = None
        self.hud_foreground = None

        self.hud_size_values = (
            'Small',
            'Large',
        )

        self.font_size_values = (
            'Small',
            'Large',
        )

        self.hud_background_values = (
            ('None', None),
            ('Red', (1.0, 0.0, 0.0)),
            ('Green', (0.0, 1.0, 0.0)),
            ('Blue', (0.0, 0.0, 1.0)),
            ('Dark Red', (0.5, 0.0, 0.0)),
            ('Dark Green', (0.0, 0.5, 0.0)),
            ('Dark Blue', (0.0, 0.0, 0.5)),
            ('Black', (0.0, 0.0, 0.0)),
            ('Dark Grey', (0.4, 0.4, 0.4)),
            ('Light Grey', (0.6, 0.6, 0.6)),
            ('White', (1.0, 1.0, 1.0)),
        )

        self.hud_foreground_values = (
            ('Red', (1.0, 0.0, 0.0)),
            ('Green', (0.0, 1.0, 0.0)),
            ('Blue', (0.0, 0.0, 1.0)),
            ('Dark Red', (0.5, 0.0, 0.0)),
            ('Dark Green', (0.0, 0.5, 0.0)),
            ('Dark Blue', (0.0, 0.0, 0.5)),
            ('Black', (0.0, 0.0, 0.0)),
            ('Dark Grey', (0.4, 0.4, 0.4)),
            ('Light Grey', (0.6, 0.6, 0.6)),
            ('White', (1.0, 1.0, 1.0)),
        )

        self.default_hud_size = 0
        self.default_text_size = 1
        self.default_bg_color = 0
        self.default_fg_color = 8

    def add_to_ctrl_widget(self, parent):
        self.parent = parent
        self.group = parent._add_group('HUD')
        self.hud_size = parent._add_combo(self.group, 'HUD Size')
        self.font_size = parent._add_combo(self.group, 'Text Size')
        self.hud_background = parent._add_combo(self.group, 'Text Background')
        self.hud_foreground = parent._add_combo(self.group, 'Text Color')

    def _setup_and_connect(self):
        if self.parent:
            self.hud_size.addItems(self.hud_size_values)
            self.font_size.addItems(self.font_size_values)
            self.hud_background.addItems([key for key, value in self.hud_background_values])
            self.hud_foreground.addItems([key for key, value in self.hud_foreground_values])

            self.parent.connect(self.hud_background, QtCore.SIGNAL('currentIndexChanged(int)'),
                                self.on_background_changed)
            self.parent.connect(self.hud_foreground, QtCore.SIGNAL('currentIndexChanged(int)'),
                                self.on_foreground_changed)

    def on_background_changed(self, index):
        self.hud_background.setStyleSheet(
            'color: %(col)s;'%{
                'col': QtGui.QColor(*[i*255 for i in self.hud_background_values[index][1]]).name()
            }
        )

    def on_foreground_changed(self, index):
        self.hud_foreground.setStyleSheet(
            'color: %(col)s;'%{
                'col': QtGui.QColor(*[i*255 for i in self.hud_foreground_values[index][1]]).name()
            }
        )

    def set_defaults(self):
        self.hud_size.setCurrentIndex(self.default_hud_size)
        self.font_size.setCurrentIndex(self.default_text_size)
        self.hud_background.setCurrentIndex(self.default_bg_color)
        self.hud_foreground.setCurrentIndex(self.default_fg_color)

    def get_params(self):
        return {
            'blockSize': self.hud_size.currentText().lower(),
            'labelFontSize': self.font_size.currentText().lower(),
            'text_color': self.hud_foreground_values[self.hud_foreground.currentIndex()][1],
            'text_background': self.hud_background_values[self.hud_background.currentIndex()][1]
        }


class PlayBlastParams(CtrlWidget):
    class ParamError(Exception):
        def __init__(self, param_name):
            super(PlayBlastParams.ParamError, self).__init__(
                'The value for the %r parameter is not valid.'%param_name
            )
    
    _LABEL_W = 100
    _CTRL_W = 100

    def __init__(self, parent):
        super(PlayBlastParams, self).__init__(parent)
        self.playblast_panel = parent
        
        self.scale_options = (
            ('Full',1.0),
            ('50%',0.5),
            ('33%',1/3.0),
            ('25%',0.25),
        )
        
        self.bg_color_options = (
            ('Red',         (1.0, 0.0, 0.0)),
            ('Green',       (0.0, 1.0, 0.0)),
            ('Blue',        (0.0, 0.0, 1.0)),
            ('Black',       (0.0, 0.0, 0.0)),
            ('Dark Grey',     (0.4, 0.4, 0.4)),
            ('Light Grey',     (0.6, 0.6, 0.6)),
            ('White',       (1.0, 1.0, 1.0)),
        )
        
        self.display_configs = (
            (
                'Meshs Only', (
                    'NURBSSurfaces',
                    'PolyMeshes',
                    'HUD',
                )
            ),
            (
                'Meshs & Texture', (
                    'NURBSSurfaces',
                    'PolyMeshes',
                    'Textures'
                    'HUD',
                )
            ),
            (
                'Meshs & Hairs', (
                    'NURBSSurfaces',
                    'PolyMeshes',
                    'Cameras',
                    'HairSystems',
                    'HUD',
                )
            ),
            (
                'Meshs & Controlers', (
                    'NURBSSurfaces',
                    'PolyMeshes',
                    'Cameras',
                    'Handles',
                    'NURBSCurves',
                    'Deformers',
                    'HUD',
                )
            ),
            (
                'Meshs & Dynamics', (
                    'NURBSSurfaces',
                    'PolyMeshes',
                    'Dynamics',
                    'Particle Instancers',
                    'HUD',
                )
            ),
            (
                'Manja', (
                    'NURBSSurfaces',
                    'PolyMeshes',
                    'Cameras',
                    'Fluids',
                    'NParticles',
                    'HUD',
                )
            ),
            ('All', playblast_manager.ALL_DISPLAY_TYPES),
        )

        self.hud_options = PlayBlastHUDParams()
        self.display_options = [ display_option_type() for display_option_type in playblast_manager.ALL_DISPLAY_OPTION_TYPES ]

        self.default_scale_config_index = 1
        self.default_bg_color_index = 5
        self.default_display_config_index = 0

        self._build_controls()
        self._setup_and_connect()
        self.set_defaults()

    def _build_controls(self):
        self.setLayout(QtWidgets.QVBoxLayout())

        self.camera = self._add_combo(self, 'Camera')
        self.sound = self._add_combo(self, 'Sound')

        group = self._add_group('Range')
        self.start, self.range_tools = self._add_int(
            group, 'Start Frame',
            'Load Selected Time Range', 'Load Playback Range', 'Load Anim Range', 'Load Montage Range'
        )
        self.end = self._add_int(group, 'End Frame')

        group = self._add_group('Size')
        self.width, self.size_tools = self._add_int(
            group, 'Width',
            'Load Render Settings'
        )
        self.height = self._add_int(group, 'Height')
        self.scale_combo = self._add_combo(group, 'Scale')

        group = self._add_group('Display')
        self.bg_color, self.bg_color_tools = self._add_int(
            group, 'BG Color',
            *[ n for n, v in self.bg_color_options ]
        )
        self.display_combo = self._add_combo(group, 'Config')

        for display_option in self.display_options:
            display_option.build_controls(self, group)

        self.hud_options.add_to_ctrl_widget(self)

        group = self._add_group('More options')
        self.supa_distord_compatible = self._add_bool(group, 'Supa Distord Compatible')
        self.async = self._add_bool(group, 'Asynchrone')

        reset_butt, = self._add_buttons(self, 'Reset Options')
        self.connect(reset_butt, QtCore.SIGNAL('clicked(bool)'), self.set_defaults)

        self.layout().addStretch(10)
        
    def _setup_and_connect(self):
        self.connect(
            self.range_tools._actions['Load Selected Time Range'], QtCore.SIGNAL('triggered(bool)'),
            self.on_set_range_from_selection
        )
        self.connect(
            self.range_tools._actions['Load Anim Range'], QtCore.SIGNAL('triggered(bool)'),
            self.on_set_range_from_anim
        )
        self.connect(
            self.range_tools._actions['Load Playback Range'], QtCore.SIGNAL('triggered(bool)'),
            self.on_set_size_from_playback
        )
        self.connect(
            self.range_tools._actions['Load Montage Range'], QtCore.SIGNAL('triggered(bool)'),
            self.on_set_size_from_montage_range
        )
        self.connect(
            self.size_tools._actions['Load Render Settings'], QtCore.SIGNAL('triggered(bool)'),
            self.on_set_size_from_render_setting
        )
        
        self.scale_combo.addItems([ n for n, v in self.scale_options ])
        self.bg_color.setEnabled(False)
        for n, v in self.bg_color_options:
            self.connect(
                self.bg_color_tools._actions[n], QtCore.SIGNAL('triggered(bool)'),
                lambda b, col=v: self.on_set_bg_color(col)
            )

        self.camera.addItems(self.playblast_panel.manager.get_available_cameras())
        self.sound.addItems([''] + self.playblast_panel.manager.get_available_audios())

        self.display_combo.addItems([ n for n, v in self.display_configs ])

        self.hud_options._setup_and_connect()

    def set_defaults(self):
        self.set_default_range()
        self.set_default_size()
        self.scale_combo.setCurrentIndex(self.default_scale_config_index)
        self.set_default_bg_color()
        self.display_combo.setCurrentIndex(self.default_display_config_index)
        default_camera = self.playblast_panel.manager.get_default_camera()
        for i in range(self.camera.count()):
            if self.camera.itemText(i) == default_camera:
                self.camera.setCurrentIndex(i)
                break
        default_audio = self.playblast_panel.manager.get_default_audio()
        self.sound.setCurrentIndex(0)
        for i in range(self.sound.count()):
            if self.sound.itemText(i) == default_audio:
                self.sound.setCurrentIndex(i)
                break
        for display_option in self.display_options:
            display_option.set_default()
        self.hud_options.set_defaults()

    def set_default_range(self):
        if not self.on_set_range_from_selection():
            self.set_range(1, 100)
        
    def set_default_size(self):
        if not self.on_set_size_from_render_setting():
            self.set_size(320, 240)
    
    def set_default_bg_color(self):
        self.on_set_bg_color(self.bg_color_options[self.default_bg_color_index][1])
        
    def on_set_range_from_selection(self):
        ''''
        Tries to set the start and end params to the range selected
        in Maya ui.
        If it fails (nothing is selected, ui is not present...),
        uses the playback range.
        
        Returns False if both failed.
        '''
        try:
            s, e = self.playblast_panel.manager.get_selected_frame_range()
        except playblast_manager.PlayblastError:
            return self.on_set_size_from_playback()
        self.set_range(s, e)
        return True
    
    def on_set_range_from_anim(self):
        ''''
        Tries to set the start and end params to maya's animation 
        range.
        
        Returns False on fail.
        '''
        try:
            s, e = self.playblast_panel.manager.get_animation_range()
        except playblast_manager.PlayblastError:
            traceback.print_exc()
            return False
        self.set_range(s, e)
        return True
    
    def on_set_size_from_playback(self):
        ''''
        Tries to set the start and end params to maya's playback 
        range.
        
        Returns False on fail.
        '''
        try:
            s, e = self.playblast_panel.manager.get_playback_range()
        except playblast_manager.PlayblastError:
            traceback.print_exc()
            return False
        self.set_range(s, e)
        return True
    
    def on_set_size_from_montage_range(self):
        print('on_set_size_from_montage_range')
        try:
            first, last = self.playblast_panel.manager.get_montage_range()
        except Exception as err:
            print('Error getting range from Montage:\n'+str(err))
            return False
        self.set_range(first, last)
        return True
    
    def on_set_size_from_render_setting(self):
        print('on_set_size_from_render_setting')
        try:
            w, h = self.playblast_panel.manager.get_render_size()
        except Exception as err:
            print('Error getting size from Render:\n'+str(err))
            return False
        self.set_size(w, h)
        return True
    
    def on_set_bg_color(self, v):
        self.bg_color.setStyleSheet(
            'color: %(col)s; background-color: %(col)s; '%{
                'col': QtGui.QColor(*[i*255 for i in v]).name()
            }
        )
        self.bg_color.setText(','.join([str(i) for i in v]))

    def set_range(self, start, end):
        self.start.setText(str(start))
        self.end.setText(str(end))
    
    def set_size(self, width, height):
        self.width.setText(str(width))
        self.height.setText(str(height))
        
    def set_scale(self, scale):
        for i, (name, value) in enumerate(self.scale_options):
            if value == scale:
                self.scale_combo.setCurrentIndex(i)

    def get_blast_options(self):
        ret = {}
        
        try:
            ret['supa_distord_compatible'] = self.supa_distord_compatible.isChecked()
        except:
            raise self.ParamError('supa distord compatible')
        
        try:
            ret['start'] = int(self.start.text())
        except:
            raise self.ParamError('Start Frame')
        
        try:
            ret['end'] = int(self.end.text())
        except:
            raise self.ParamError('End Frame')

        try:
            ret['camera'] = self.camera.currentText()
        except Exception, e:
            raise self.ParamError('Camera')

        try:
            ret['sound'] = self.sound.currentText()
        except Exception, e:
            raise self.ParamError('Sound')

        if ret['start'] >= ret['end']:
            raise self.ParamError('Start Frame or End Frame')
        
        try:
            ret['width'] = int(self.width.text())
        except:
            raise self.ParamError('Width')
        
        try:
            ret['height'] = int(self.height.text())
        except:
            raise self.ParamError('Height')
        
        try:
            ret['scale'] = self.scale_options[self.scale_combo.currentIndex()][1]
        except:
            raise self.ParamError('Scale')
        
        try:
            ret['bg_color'] = [float(i) for i in self.bg_color.text().split(',')]
        except:
            raise self.ParamError('BG Color')
        
        try:
            ret['display_types'] = self.display_configs[self.display_combo.currentIndex()][1]
        except:
            raise self.ParamError('Display Config')
        
        try:
            ret['display_options'] = [ (display_option.__class__.__name__, display_option.active) for display_option in self.display_options ]
        except:
            raise self.ParamError('Display Options')

        try:
            ret['hud_options'] = self.hud_options.get_params()
        except:
            raise self.ParamError('Display Options')

        return ret


class PlayBlastHistory(QtWidgets.QListWidget):
    class Error(Exception):
        pass
    
    def __init__(self, playblastpanel):
        super(PlayBlastHistory, self).__init__(playblastpanel)
        self.playblast_panel = playblastpanel

        self.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)

        self.setFont(QtGui.QFont('Courier', 9))
        
        self.setContextMenuPolicy( QtCore.Qt.CustomContextMenu)
        self.connect(
            self, QtCore.SIGNAL('customContextMenuRequested(QPoint)'),
            self.on_popup
        )
        
    def on_popup(self, pos):
        item = self.itemAt(pos)
        menu = QtWidgets.QMenu(self)

        if item is not None:
            blast = self._blast_from_item(item)
            
            if blast.has_mov:
                menu.addAction(
                    'Play Movie',
                    lambda _blast=blast: self.on_play_movie(_blast)
                )
            if blast.has_seq:
                menu.addAction(
                    'View Sequence',
                    lambda _blast=blast: self.on_view_sequence(_blast)
                )
            menu.addAction(
                'BAB',
                lambda _blast=blast: self.on_view_bab(_blast)
            )
            menu.addSeparator()
            
            menu.addAction(
                'Explore',
                lambda _blast=blast: self.on_explore(_blast)
            )
            menu.addSeparator()
            
            blast_range = (blast.start, blast.end)
            menu.addAction(
                'Use Range %s->%s' % blast_range,
                lambda _range=blast_range: self.playblast_panel.param_panel.set_range(*_range)
            )

            size = (blast.width, blast.height)
            menu.addAction(
                'Use Size %sx%s' % size,
                lambda _size=size: self.playblast_panel.param_panel.set_size(*_size)
            )
            
            menu.addAction(
                'Use Scale %.2f' % blast.scale,
                lambda scale=blast.scale: self.playblast_panel.param_panel.set_scale(scale)
            )

            menu.addSeparator()
            more_menu = QtWidgets.QMenu('Actions', menu)
            action = more_menu.addAction(
                'Extract images', 
                lambda _blast=blast: self.on_extract_blast_images(_blast)
            )
            action.setEnabled(blast.has_mov)
            action = more_menu.addAction(
                'Blast missing range', 
                lambda _blast=blast: self.on_blast_missing_range(_blast)
            )
            action.setEnabled(blast.can_publish)
            action = more_menu.addAction(
                'Make movie', 
                lambda _blast=blast: self.on_make_blast_movie(_blast)
            )
            action.setEnabled(blast.has_seq)
            menu.addMenu(more_menu)
            menu.addSeparator() 
            
            menu.addAction('Delete selected blasts', self.on_delete_selected)
            menu.addSeparator()
            
            if blast.can_publish:
                menu.addAction(
                    'Publish (This will publish the scene too)',
                    lambda _blast=blast: self.on_publish(_blast)
                )
            elif blast.published_version:
                action = menu.addAction(
                    'Cannot Publish (Already published in %s)' % blast.published_version,
                )
                action.setEnabled(False)
            elif not blast.has_seq:
                action = menu.addAction(
                    'Cannot Publish (Only Seq Blasts can be published)',
                )
                action.setEnabled(False)
            elif not os.path.isfile(blast.scene_path):
                action = menu.addAction(
                    'Cannot Publish (this blast has been made asynchronously)',
                )
                action.setEnabled(False)
            menu.addSeparator()
            
        menu.addAction('Refresh', self.on_refresh)
        
        global_pos = self.mapToGlobal(pos)
        menu.exec_(global_pos)

    def on_load_selected_range(self):
        self._infos_from_item(self.currentItem())
    
    def on_delete_selected(self):
        for item in self.selectedItems():
            blast = self._blast_from_item(item)
            blast.delete()
        self.on_refresh()
        
    def _blast_from_item(self, item):
        if not hasattr(item, '_blast'):
            raise self.Error('No blast infos on item.')
        return item._blast
    
    def add_entry(self, blast):
        blast_type = '['
        blast_type += blast.has_mov and playblast_manager.MOV or '   '
        blast_type += '|'
        blast_type += blast.has_seq and playblast_manager.SEQ or '   '
        blast_type += ']:'
        display = '%s by %s %4s->%-4s (%sx%s)*%.2f on %s' % (
            blast_type, blast.user,
            blast.start, blast.end,
            blast.width, blast.height, blast.scale,
            time.ctime(blast.timestamp).rsplit(' ', 1)[0],
        )
        if blast.published_version:
            display += ' (=> %s)'%blast.published_version
            
        item = QtWidgets.QListWidgetItem(display, self)
        item._blast = blast

    def on_refresh(self):
        try:
            history = self.playblast_panel.manager.get_history()
        except playblast_manager.PlayblastError, err:
            QtWidgets.QMessageBox.critical(
                self, 'Supa Blast Error', str(err)
            )
            return
        
        self.clear()
        for blast in history:
            self.add_entry(blast)
    
    def on_play_movie(self, blast):
        self.playblast_panel.manager.view_blast_movie(blast)
            
    def on_view_sequence(self, blast):
        self.playblast_panel.manager.view_blast_seq(blast)

    def on_view_bab(self, blast):
        self.playblast_panel.manager.view_bab(blast)
        
    def on_explore(self, blast):
        self.playblast_panel.manager.explore_blast(blast)
    
    def on_extract_blast_images(self, blast):
        try:
            self.playblast_panel.manager.extract_blast_images(blast)
        except playblast_manager.PlayblastError, err:
            traceback.print_exc()
            QtWidgets.QMessageBox.information(
                self, 'Supa Blast - Extract Images',
                str(err)
            )

    def on_make_blast_movie(self, blast):
        try:
            self.playblast_panel.manager.make_blast_movie(blast)
        except playblast_manager.PlayblastError, err:
            traceback.print_exc()
            QtWidgets.QMessageBox.information(
                self, 'Supa Blast - Make Movie',
                str(err)
            )
    
    def on_blast_missing_range(self, blast):
        try:
            self.playblast_panel.manager.blast_missing_range(blast)
        except playblast_manager.PlayblastError, err:
            traceback.print_exc()
            QtWidgets.QMessageBox.information(
                self, 'Supa Blast - Blast Missing Ranges',
                str(err)
            )

    def on_publish(self, blast):
        check_message = self.playblast_panel.manager.check_blast(blast)
        if check_message:
            button = QtWidgets.QMessageBox.warning(
                self, 'Supa Blast - Publish', '<h3>' + check_message +
                                              '</h3><h4>Do you still want to publish ?\n<br/>'
                                              '(A brief message will be sent to the project director if so)</h4>',
                QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.Yes
            )
            if button == QtWidgets.QMessageBox.No:
                return
        publish_message, ok = QtWidgets.QInputDialog.getText(
            self, 'Supa Blast - Publish', 'Publish Message'
        )
        if not ok:
            return
        publish_message = str(publish_message).strip()
        if not publish_message:
            QtWidgets.QMessageBox.critical(
                self, 'Supa Blast - Publish', 'You must give a publish message!', 
            )
            return
        
        b = QtWidgets.QMessageBox.question(
            self, 'Supa Blast - Publish', 'Validate and Trigger Pipeline?', 
            buttons=QtWidgets.QMessageBox.Yes|QtWidgets.QMessageBox.No,
            defaultButton=QtWidgets.QMessageBox.No
        )
        validate = (b == QtWidgets.QMessageBox.Yes and True or False)
    

        try:
            self.playblast_panel.manager.publish_blast(blast, publish_message, validate)
        except playblast_manager.PlayblastError, err:
            traceback.print_exc()
            QtWidgets.QMessageBox.information(
                self, 'Supa Blast - Publish',
                str(err)
            )
        self.on_refresh()


class PlayBlastPanel(QtWidgets.QWidget):

    def __init__(self, parent, montage_range_value,
                 play_seq_action, play_movie_action, play_bab_action,
                 explore_action, publish_blast_action, default_camera, local_path, scene_path):
        super(PlayBlastPanel, self).__init__(parent, QtCore.Qt.Window)

        self.manager = playblast_manager.PlayBlastManager(
            montage_range_value,
            play_seq_action, play_movie_action, play_bab_action,
            explore_action, publish_blast_action, default_camera, local_path, scene_path
        )

        self.setWindowTitle('Supa Blast')
        self.setLayout(QtWidgets.QVBoxLayout())
        splitter = QtWidgets.QSplitter(self)
        self.layout().addWidget(splitter)

        self.param_panel = PlayBlastParams(self)

        self.history_panel = PlayBlastHistory(self)

        splitter.addWidget(self.param_panel)
        splitter.addWidget(self.history_panel)

        close, blast_seq, blast_mov = self.param_panel._add_buttons(
            self, 'Close', 'Blast Sequence', 'Blast Movie'
        )
        self.connect(blast_seq, QtCore.SIGNAL('clicked(bool)'), self.on_blast_seq)
        self.connect(blast_mov, QtCore.SIGNAL('clicked(bool)'), self.on_blast_mov)
        self.connect(close, QtCore.SIGNAL('clicked(bool)'), self.hide)

        self.history_panel.on_refresh()

        splitter.setStretchFactor(1, 2)
        self.resize(self.param_panel.minimumWidth()+900, self.minimumHeight())

    def refresh(self):
        self.history_panel.on_refresh()

    def get_blast_options(self):
        try:
            return self.param_panel.get_blast_options()
        except self.param_panel.ParamError, err:
            QtWidgets.QMessageBox.critical(
                self, 'Supa Blast Error', str(err)
            )
            raise
        except Exception as err:
            QtWidgets.QMessageBox.critical(
                self, 'Error:', str(err)
            )
            raise

    def watch_process(self, process, on_process_ended):
        import time
        import sys

        try:
            while process and process.returncode is None:
                time.sleep(2)
                line = process.stdout.readline()
                while line:
                    if 'FATAL' in line.upper():
                        raise RuntimeError(line)
                    sys.stdout.write(line)
                    line = process.stdout.readline()
                process.stdin.write(' \n')  # check if process is yet available
        except (OSError, IOError, RuntimeError):
            if process and process.returncode is None:
                process.terminate()
            on_process_ended()
            raise
        on_process_ended()

    def _blast_async(self, params):
        import sys
        import subprocess
        import maya.cmds
        import playblast_async  # check module
        import threading

        tmp_file = tempfile.NamedTemporaryFile(suffix='.ma', delete=False).name
        type = params.pop('type')
        blast = playblast_manager.BlastInfos.create(self.manager.local_path, tmp_file, **params)
        blast_info_path = os.path.join(blast.path, blast.info_name())
        mayapy = os.getenv('MAYAPY')
        if not mayapy:
            mayapy = os.path.join(os.path.dirname(sys.executable), 'mayapy')

        current_selection = maya.cmds.ls(selection=True)
        to_export = maya.cmds.ls(selection=True, textures=True, transforms=True)
        if not to_export:
            to_export = maya.cmds.ls(textures=True, transforms=True)
        maya.cmds.select(to_export)

        maya.cmds.file(tmp_file, exportSelected=True, force=True, type='mayaAscii')
        maya.cmds.select(current_selection)

        process = subprocess.Popen([mayapy, '-u', '-m', playblast_async.__name__, blast_info_path, tmp_file, type],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        watcher = threading.Thread(target=self.watch_process, args=(process, lambda _blast=blast: self._on_blast_ended(_blast)))
        watcher.start()
        return blast

    def _on_blast_ended(self, blast):
        blast.check_results()
        self.history_panel.on_refresh()
        if blast.has_seq:
            self.history_panel.on_view_sequence(blast)
        elif blast.has_mov:
            self.history_panel.on_play_movie(blast)

    def blast(self, params, async):
        try:
            if async:
                self._blast_async(params)
                self.history_panel.on_refresh()
                return
            else:
                blast = self.manager.blast(**params)
        except playblast_manager.PlayblastError as err:
            QtWidgets.QMessageBox.critical(
                self, 'Error:', str(err)
            )
            raise
        else:
            self._on_blast_ended(blast)

    def on_blast_mov(self, checked=None):
        params = self.param_panel.get_blast_options()
        params['type'] = playblast_manager.MOV
        print('Supa Blast Movie:', params)
        self.blast(params, async=self.param_panel.async.isChecked())

    def on_blast_seq(self, checked=None):
        params = self.param_panel.get_blast_options()
        params['type'] = playblast_manager.SEQ
        print('Supa Blast Sequence:', params)
        self.blast(params, async=self.param_panel.async.isChecked())


def show_panel(montage_range_value, play_seq_action,
               play_movie_action, play_bab_action, explore_action,
               publish_blast_action, default_camera, local_path, scene_path):
    import utils
    try:
        mw = utils.get_main_window("PlayBlast Panel creation aborted.")

        panel = PlayBlastPanel(
            mw,
            montage_range_value, play_seq_action, play_movie_action, play_bab_action,
            explore_action, publish_blast_action, default_camera, local_path, scene_path
        )
        panel.show()
    except RuntimeError as e:
        raise e
