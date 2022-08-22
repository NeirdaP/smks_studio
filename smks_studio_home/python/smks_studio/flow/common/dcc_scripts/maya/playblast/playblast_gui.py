import time

import traceback
import logging
import os
import math

from datetime import datetime

from qtpy import QtCore
from qtpy import QtGui, QtWidgets
from smks_studio.utils import color

from . import playblast_manager
from smks_studio.flow.burrow.project.shot.anim import AnimTask
from smks_studio.flow.burrow.project.shot.anim.layout import LayoutTask
from kabaret.app import resources

TEXT_COLOR = color.LIGHT_YELLOW
HIGHLIGHT_COLOR = color.INFO_COLOR
PRIMARY_COLOR = color.BLACK_ROCK
SECONDARY_COLOR = color.MIDNIGHT_EXPRESS
TERTIARY_COLOR = color.VALHALLA
LIGHTER_COLOR = color.GUN_POWDER


class CtrlWidget(QtWidgets.QWidget):
    """
    This widget can create a variety of control
    widget on itself (or, sometimes another widget).
    
    See _add_* methods
    """
    _LABEL_W = 100
    _CTRL_W = 250
    
    def __init__(self, parent):
        super(CtrlWidget, self).__init__(parent)

    def add_buttons(self, parent, *labels):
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
    
    def add_group(self, name, in_layout=None):
        group = QtWidgets.QGroupBox(name, self)
        if in_layout is None:
            in_layout = self.layout()
        in_layout.addWidget(group)
        lo = QtWidgets.QVBoxLayout()
        group.setLayout(lo)
        return group
    
    def make_field_lb(self, label, parent):
        lb = QtWidgets.QLabel(label, parent)
        lb.setAlignment(QtCore.Qt.AlignCenter|QtCore.Qt.AlignRight)
        lb.setMinimumWidth(self._LABEL_W)
        return lb
    
    def add_le(self, parent, label, value=""):
        layout = QtWidgets.QHBoxLayout()
        lb = self.make_field_lb(label, parent)
        layout.addWidget(lb)
        le = QtWidgets.QLineEdit(value, parent)
        layout.addWidget(le)
        parent.layout().addLayout(layout)
        return le
    
    def add_tools(self, parent, layout, *tools):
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
    
    def add_combo(self, parent, label, *tools):
        layout = QtWidgets.QHBoxLayout()
        lb = self.make_field_lb(label, parent)
        layout.addWidget(lb)
        cb = QtWidgets.QComboBox(parent)
        cb.setMinimumWidth(self._CTRL_W)
        layout.addWidget(cb)
        tool_butt = self.add_tools(parent, layout, *tools)
        layout.addStretch(10)
        parent.layout().addLayout(layout)
        if tool_butt:
            return cb, tool_butt
        return cb
    
    def add_check(self, parent, label):
        layout = QtWidgets.QHBoxLayout()
        lb = self.make_field_lb(label, parent)
        layout.addWidget(lb)
        cb = QtWidgets.QCheckBox("", parent)
        layout.addWidget(cb)
        layout.addStretch(10)
        parent.layout().addLayout(layout)
        return cb
    
    def add_combo_check(self, parent, label, check_label):
        layout = QtWidgets.QHBoxLayout()
        lb = self.make_field_lb(label, parent)
        layout.addWidget(lb)
        cb = QtWidgets.QComboBox(parent)
        cb.setMinimumWidth(self._CTRL_W)
        layout.addWidget(cb)
        check = QtWidgets.QCheckBox(check_label, parent)
        layout.addWidget(check)
        layout.addStretch(10)
        parent.layout().addLayout(layout)
        return cb, check
    
    def add_int_slider(self, parent, label, min_value, max_value):
        layout = QtWidgets.QHBoxLayout()
        lb = self.make_field_lb(label, parent)
        layout.addWidget(lb)
        le = QtWidgets.QLineEdit(str(min_value), parent)
        le.setValidator(QtGui.QIntValidator(min_value, max_value, parent))
        le.setMinimumWidth(self._CTRL_W)
        layout.addWidget(le)
        sl = QtWidgets.QSlider(QtCore.Qt.Horizontal, parent)
        sl.setMinimum(min_value)
        sl.setMaximum(max_value)
        sl.wheelEvent = lambda e: None # disable wheel event
        sl.connect(
            sl, 
            QtCore.SIGNAL("valueChanged(int)"),
            lambda v: (
                le.setText(str(v)), le.emit(QtCore.SIGNAL("textEdited(const QString&)"), str(v))
            )
        )
        layout.addWidget(sl)
        parent.layout().addLayout(layout)
        return le, sl
    
    def add_int(self, parent, label, *tools):
        layout = QtWidgets.QHBoxLayout()
        lb = self.make_field_lb(label, parent)
        layout.addWidget(lb)
        le = QtWidgets.QLineEdit(parent)
        le.setValidator(QtGui.QIntValidator(parent))
        le.setMinimumWidth(self._CTRL_W)
        layout.addWidget(le)
        tool_butt = self.add_tools(parent, layout, *tools)
        layout.addStretch(10)
        parent.layout().addLayout(layout)
        if tool_butt:
            return le, tool_butt
        return le
    
    def add_bool(self, parent, label, *tools):
        layout = QtWidgets.QHBoxLayout()
        lb = self.make_field_lb(label, parent)
        layout.addWidget(lb)
        cb = QtWidgets.QCheckBox(parent)
        cb.setMinimumWidth(self._CTRL_W)
        layout.addWidget(cb)
        tool_butt = self.add_tools(parent, layout, *tools)
        layout.addStretch(10)
        parent.layout().addLayout(layout)
        if tool_butt:
            return cb, tool_butt
        return cb
    
    def add_listbox(self, parent):
        layout = QtWidgets.QHBoxLayout()
        lb = QtWidgets.QListWidget(parent)
        lb.setFont(QtGui.QFont("Courier", 9))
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
        self.safe_zone = None

        self.hud_size_values = (
            "Small",
            "Large",
        )

        self.font_size_values = (
            "Small",
            "Large",
        )

        self.hud_background_values = (
            ("None", None),
            ("Red", (1.0, 0.0, 0.0)),
            ("Green", (0.0, 1.0, 0.0)),
            ("Blue", (0.0, 0.0, 1.0)),
            ("Dark Red", (0.5, 0.0, 0.0)),
            ("Dark Green", (0.0, 0.5, 0.0)),
            ("Dark Blue", (0.0, 0.0, 0.5)),
            ("Black", (0.0, 0.0, 0.0)),
            ("Dark Grey", (0.4, 0.4, 0.4)),
            ("Light Grey", (0.6, 0.6, 0.6)),
            ("White", (1.0, 1.0, 1.0)),
        )

        self.hud_foreground_values = (
            ("Red", (1.0, 0.0, 0.0)),
            ("Green", (0.0, 1.0, 0.0)),
            ("Blue", (0.0, 0.0, 1.0)),
            ("Dark Red", (0.5, 0.0, 0.0)),
            ("Dark Green", (0.0, 0.5, 0.0)),
            ("Dark Blue", (0.0, 0.0, 0.5)),
            ("Black", (0.0, 0.0, 0.0)),
            ("Dark Grey", (0.4, 0.4, 0.4)),
            ("Light Grey", (0.6, 0.6, 0.6)),
            ("White", (1.0, 1.0, 1.0)),
        )

        self.default_hud_size = 0
        self.default_text_size = 1
        self.default_bg_color = 0
        self.default_fg_color = 8

    def add_to_ctrl_widget(self, parent):
        self.parent = parent
        self.group = parent.add_group("HUD")
        self.hud_size = parent.add_combo(self.group, "HUD Size")
        self.font_size = parent.add_combo(self.group, "Text Size")
        self.hud_background = parent.add_combo(self.group, "Text Background")
        self.hud_foreground = parent.add_combo(self.group, "Text Color")
        self.safe_zone = parent.add_bool(self.group, "Safe Zone")

    def _setup_and_connect(self):
        if self.parent:
            self.hud_size.addItems(self.hud_size_values)
            self.font_size.addItems(self.font_size_values)
            self.hud_background.addItems([key for key, value in self.hud_background_values])
            self.hud_foreground.addItems([key for key, value in self.hud_foreground_values])

            self.parent.connect(self.hud_background, QtCore.SIGNAL("currentIndexChanged(int)"),
                                self.on_background_changed)
            self.parent.connect(self.hud_foreground, QtCore.SIGNAL("currentIndexChanged(int)"),
                                self.on_foreground_changed)

    def on_background_changed(self, index):
        self.hud_background.setStyleSheet(
            "color: %(col)s;"%{
                "col": QtGui.QColor(*[i*255 for i in self.hud_background_values[index][1]]).name()
            }
        )

    def on_foreground_changed(self, index):
        self.hud_foreground.setStyleSheet(
            "color: %(col)s;"%{
                "col": QtGui.QColor(*[i*255 for i in self.hud_foreground_values[index][1]]).name()
            }
        )

    def set_defaults(self):
        self.hud_size.setCurrentIndex(self.default_hud_size)
        self.font_size.setCurrentIndex(self.default_text_size)
        self.hud_background.setCurrentIndex(self.default_bg_color)
        self.hud_foreground.setCurrentIndex(self.default_fg_color)
        self.safe_zone.setChecked(True)

    def get_params(self):
        return {
            "blockSize": self.hud_size.currentText().lower(),
            "labelFontSize": self.font_size.currentText().lower(),
            "text_color": self.hud_foreground_values[self.hud_foreground.currentIndex()][1],
            "text_background": self.hud_background_values[self.hud_background.currentIndex()][1],
            "safe_zone": self.safe_zone.isChecked()
        }


class PlayBlastParams(CtrlWidget):
    class ParamError(Exception):
        def __init__(self, param_name):
            super(PlayBlastParams.ParamError, self).__init__(
                "The value for the %r parameter is not valid."%param_name
            )
    
    _LABEL_W = 100
    _CTRL_W = 100

    def __init__(self, parent):
        super(PlayBlastParams, self).__init__(parent)
        self.playblast_panel = parent
        self.scale_options = (
            ("Full", 1.0),
            ("50%", 0.5),
            ("33%", 1/3.0),
            ("25%", 0.25),
        )
        
        self.bg_color_options = (
            ("Red",         (1.0, 0.0, 0.0)),
            ("Green",       (0.0, 1.0, 0.0)),
            ("Blue",        (0.0, 0.0, 1.0)),
            ("Black",       (0.0, 0.0, 0.0)),
            ("Dark Grey",     (0.4, 0.4, 0.4)),
            ("Light Grey",     (0.6, 0.6, 0.6)),
            ("White",       (1.0, 1.0, 1.0)),
        )
        
        self.display_configs = (
            (
                "Meshs Only", (
                    "NURBSSurfaces",
                    "PolyMeshes",
                    "HUD",
                )
            ),
            (
                "Meshs & Texture", (
                    "NURBSSurfaces",
                    "PolyMeshes",
                    "Textures"
                    "HUD",
                )
            ),
            (
                "Meshs & Hairs", (
                    "NURBSSurfaces",
                    "PolyMeshes",
                    "Cameras",
                    "HairSystems",
                    "HUD",
                )
            ),
            (
                "Meshs & Controlers", (
                    "NURBSSurfaces",
                    "PolyMeshes",
                    "Cameras",
                    "Handles",
                    "NURBSCurves",
                    "Deformers",
                    "HUD",
                )
            ),
            (
                "Meshs & Dynamics", (
                    "NURBSSurfaces",
                    "PolyMeshes",
                    "Dynamics",
                    "Particle Instancers",
                    "HUD",
                )
            ),
            (
                "Manja", (
                    "NURBSSurfaces",
                    "PolyMeshes",
                    "Cameras",
                    "Fluids",
                    "NParticles",
                    "HUD",
                )
            ),
            ("All", playblast_manager.ALL_DISPLAY_TYPES),
        )
        self.hud_options = PlayBlastHUDParams()
        self.display_options = [display_option_type()
                                for display_option_type in playblast_manager.ALL_DISPLAY_OPTION_TYPES]

        self.default_scale_config_index = 0
        self.default_bg_color_index = 5
        self.default_display_config_index = 1

        self._build_controls()
        self._setup_and_connect()
        self.set_defaults()

    def _build_controls(self):
        self.setLayout(QtWidgets.QVBoxLayout())
        group = self.add_group("Video")
        self.use_sequencer = self.add_bool(group, "Use Sequencer")

        self.camera = self.add_combo(group, "Camera")
        self.sound = self.add_combo(group, "Sound")

        group = self.add_group("Range")
        self.start, self.range_tools = self.add_int(
            group, "Start Frame",
            "Load Selected Time Range", "Load Playback Range", "Load Anim Range", "Load Montage Range"
        )
        self.end = self.add_int(group, "End Frame")

        group = self.add_group("Size")
        self.width, self.size_tools = self.add_int(
            group, "Width",
            "Load Render Settings"
        )
        self.height = self.add_int(group, "Height")
        self.scale_combo = self.add_combo(group, "Scale")

        group = self.add_group("Display")
        self.bg_color, self.bg_color_tools = self.add_int(
            group, "BG Color",
            *[ n for n, v in self.bg_color_options ]
        )
        self.display_combo = self.add_combo(group, "Config")

        for display_option in self.display_options:
            display_option.build_controls(self, group)

        self.display_grid = self.add_bool(group, "Display grid")

        self.hud_options.add_to_ctrl_widget(self)

        group = self.add_group("More options")
        self.supa_distord_compatible = self.add_bool(group, "Supa Distord Compatible")

        reset_butt, = self.add_buttons(self, "Reset Options")
        self.connect(reset_butt, QtCore.SIGNAL("clicked(bool)"), self.set_defaults)

        self.layout().addStretch(10)

    def _use_sequencer_changed(self):
        enabled = not self.use_sequencer.isChecked()
        self.camera.setEnabled(enabled)
        self.sound.setEnabled(enabled)
        
    def _setup_and_connect(self):
        self.use_sequencer.stateChanged.connect(self._use_sequencer_changed)

        self.connect(
            self.range_tools._actions["Load Selected Time Range"], QtCore.SIGNAL("triggered(bool)"),
            self.on_set_range_from_selection
        )
        self.connect(
            self.range_tools._actions["Load Anim Range"], QtCore.SIGNAL("triggered(bool)"),
            self.on_set_range_from_anim
        )
        self.connect(
            self.range_tools._actions["Load Playback Range"], QtCore.SIGNAL("triggered(bool)"),
            self.on_set_range_from_playback
        )
        self.connect(
            self.range_tools._actions["Load Montage Range"], QtCore.SIGNAL("triggered(bool)"),
            self.on_set_range_from_montage_range
        )
        self.connect(
            self.size_tools._actions["Load Render Settings"], QtCore.SIGNAL("triggered(bool)"),
            self.on_set_range_from_render_setting
        )
        
        self.scale_combo.addItems([ n for n, v in self.scale_options ])
        self.bg_color.setEnabled(False)
        for n, v in self.bg_color_options:
            self.connect(
                self.bg_color_tools._actions[n], QtCore.SIGNAL("triggered(bool)"),
                lambda b, col=v: self.on_set_bg_color(col)
            )

        if not self.playblast_panel.manager.sequencer_is_available():
            self.use_sequencer.setEnabled(True)

        self.camera.addItems(self.playblast_panel.manager.get_available_cameras())
        self.sound.addItems(["*", ""] + self.playblast_panel.manager.get_available_audios())

        self.display_combo.addItems([ n for n, v in self.display_configs ])

        self.hud_options._setup_and_connect()

    def set_defaults(self):
        self.set_default_range()
        self.set_default_size()
        self.scale_combo.setCurrentIndex(self.default_scale_config_index)
        self.set_default_bg_color()
        self.display_combo.setCurrentIndex(self.default_display_config_index)
        self.use_sequencer.setChecked(self.playblast_panel.manager.sequencer_is_available())
        default_camera = self.playblast_panel.manager.get_default_camera()
        for i in range(self.camera.count()):
            print(self.camera.itemText(i), default_camera)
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
        if not self.on_set_range_from_montage_range():
            self.set_range(1, 100)
        
    def set_default_size(self):
        if not self.on_set_range_from_render_setting():
            self.set_size(320, 240)
    
    def set_default_bg_color(self):
        self.on_set_bg_color(self.bg_color_options[self.default_bg_color_index][1])
        
    def on_set_range_from_selection(self):
        """
        Tries to set the start and end params to the range selected
        in Maya ui.
        If it fails (nothing is selected, ui is not present...),
        uses the playback range.
        
        Returns False if both failed.
        """
        try:
            s, e = self.playblast_panel.manager.get_selected_frame_range()
        except playblast_manager.PlayblastError:
            return self.on_set_range_from_playback()
        self.set_range(s, e)
        return True
    
    def on_set_range_from_anim(self):
        """
        Tries to set the start and end params to maya's animation
        range.
        
        Returns False on fail.
        """
        try:
            s, e = self.playblast_panel.manager.get_animation_range()
        except playblast_manager.PlayblastError:
            traceback.print_exc()
            return False
        self.set_range(s, e)
        return True
    
    def on_set_range_from_playback(self):
        """
        Tries to set the start and end params to maya's playback
        range.
        
        Returns False on fail.
        """
        try:
            s, e = self.playblast_panel.manager.get_playback_range()
        except playblast_manager.PlayblastError:
            return False
        self.set_range(s, e)
        return True
    
    def on_set_range_from_montage_range(self):
        try:
            first, last = self.playblast_panel.manager.get_montage_range()
        except Exception as err:
            logging.getLogger("kabaret.organ.playblast").error("Error getting range from Montage:\n"+str(err))
            return False
        self.set_range(first, last)
        return True
    
    def on_set_range_from_render_setting(self):
        try:
            w, h = self.playblast_panel.manager.get_render_size()
        except Exception as err:
            logging.getLogger("kabaret.organ.playblast").error("Error getting size from Render:\n"+str(err))
            return False
        self.set_size(w, h)
        return True
    
    def on_set_bg_color(self, v):
        self.bg_color.setStyleSheet(
            "color: %(col)s; background-color: %(col)s; "%{
                "col": QtGui.QColor(*[i*255 for i in v]).name()
            }
        )
        self.bg_color.setText(",".join([str(i) for i in v]))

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
            ret["supa_distord_compatible"] = self.supa_distord_compatible.isChecked()
        except:
            raise self.ParamError("supa distord compatible")

        try:
            ret["start"] = int(self.start.text())
        except:
            raise self.ParamError("Start Frame")
        
        try:
            ret["end"] = int(self.end.text())
        except:
            raise self.ParamError("End Frame")

        ret["use_sequencer"] = self.use_sequencer.isChecked()

        try:
            ret["camera"] = self.camera.currentText()
        except Exception as e:
            raise self.ParamError("Camera")

        sound = self.sound.currentText()
        if not sound:
            ret["sounds"] = []
        elif sound == "*":
            ret["sounds"] = self.playblast_panel.manager.get_available_audios()
        else:
            ret["sounds"] = [sound]

        if ret["start"] >= ret["end"]:
            raise self.ParamError("Start Frame or End Frame")
        
        try:
            ret["width"] = int(self.width.text())
        except:
            raise self.ParamError("Width")
        
        try:
            ret["height"] = int(self.height.text())
        except:
            raise self.ParamError("Height")
        
        try:
            ret["scale"] = self.scale_options[self.scale_combo.currentIndex()][1]
        except:
            raise self.ParamError("Scale")
        
        try:
            ret["bg_color"] = [float(i) for i in self.bg_color.text().split(",")]
        except:
            raise self.ParamError("BG Color")
        
        try:
            ret["display_types"] = self.display_configs[self.display_combo.currentIndex()][1]
        except:
            raise self.ParamError("Display Config")
        
        try:
            ret["display_options"] = [
                (display_option.__class__.__name__, display_option.active) for display_option in self.display_options
            ]
        except:
            raise self.ParamError("Display Options")

        try:
            ret["display_grid"] = self.display_grid.isChecked()
        except:
            raise self.ParamError("Display Options")

        try:
            ret["hud_options"] = self.hud_options.get_params()
        except:
            raise self.ParamError("Display Options")

        return ret


class HistoryPanel(QtWidgets.QWidget):

    """
    Panel containing the PlayBlastHistory and the Blast button
    """
    def __init__(self, session, oid, playblast_panel):
        super(HistoryPanel, self).__init__(playblast_panel)
        self.playblast_history = PlayblastHistory(session, oid, playblast_panel)
        layout = QtWidgets.QVBoxLayout()

        blast_button = QtWidgets.QPushButton("Blast")
        blast_button.setStyleSheet("background-color: {}".format(HIGHLIGHT_COLOR))
        blast_button.clicked.connect(playblast_panel.on_blast_seq)

        layout.addWidget(self.playblast_history)
        layout.addWidget(blast_button)

        self.setLayout(layout)

    def on_refresh(self):
        self.playblast_history.on_refresh()

    def on_view_sequence(self, blast):
        self.playblast_history.on_view_sequence(blast)

    def select_row(self, row_index):
        self.playblast_history.selectRow(row_index)

    def on_delete_selected(self):
        self.playblast_history.on_delete_selected()


class PlayblastHistory(QtWidgets.QTableWidget):
    """
    Contains the history of all the local playblasts
    """
    class Error(Exception):
        pass
    
    def __init__(self, session, oid, playblast_panel):
        super(PlayblastHistory, self).__init__(playblast_panel)
        self.session = session
        self.oid = oid
        self.playblast_panel = playblast_panel
        self.rows_data = dict()
        self.setAlternatingRowColors(True)
        self.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.setSelectionBehavior(QtWidgets.QTableWidget.SelectRows)
        self.setEditTriggers(QtWidgets.QTableWidget.NoEditTriggers)
        self.setFont(QtGui.QFont("Verdana", 9))
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)

        self.setColumnCount(5)

        self.header = self.horizontalHeader()
        self.header.setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.setHorizontalHeaderLabels(["User", "Range", "Date", "Time", "Published"])
        self.resize(600, 600)

        self.itemSelectionChanged.connect(self.selection_changed)
        self.connect(
            self, QtCore.SIGNAL("customContextMenuRequested(QPoint)"),
            self.on_popup
        )

    def selection_changed(self):
        """
        Called when selection changed in PlayblastHistory
        Will open the blast in the PlayerPanel
        """
        item = self.selectedItems()[0]
        blast = self.get_blast_from_item(item)
        self.playblast_panel.open_sequence(blast)

    def mouseDoubleClickEvent(self, event):
        """
        Open a blast in Pd Player when double clicking on it
        :param QEvent event: event
        """
        super(PlayblastHistory, self).mouseDoubleClickEvent(event)
        if event.button() == QtCore.Qt.LeftButton:
            item = self.itemAt(event.pos())
            blast = self.get_blast_from_item(item)
            self.on_view_sequence(blast)

    def on_popup(self, pos):
        """
        Called when right clicking a blast line in the PlayblastHistory
        Will show a menu depending of the blast infos of this line
        :param QPoint pos: position of click
        """
        item = self.itemAt(pos)
        menu = QtWidgets.QMenu(self)

        if item is not None:
            blast = self.get_blast_from_item(item)

            if blast.can_publish:
                menu.addAction(
                    "Publish (Publishes the scene and sends to prod tracker too)",
                    lambda _blast=blast: self.on_publish(_blast)
                )
            elif blast.published_version:
                action = menu.addAction(
                    "Cannot Publish (Already published in {})".format(blast.published_version),
                )
                action.setEnabled(False)
            else:
                action = menu.addAction("Cannot Publish (Not the latest blast)")
                action.setEnabled(False)

            menu.addSeparator()

            if blast.has_seq:
                menu.addAction(
                    "Open in Pd Player",
                    lambda _blast=blast: self.on_view_sequence(_blast)
                )

            menu.addAction(
                "Explore",
                lambda _blast=blast: self.on_explore(_blast)
            )
            menu.addSeparator()

            menu.addAction("Delete", self.on_delete_selected)
            menu.addSeparator()

        menu.addAction("Refresh", self.on_refresh)

        global_pos = self.mapToGlobal(pos)
        menu.exec_(global_pos)

    def on_load_selected_range(self):
        self._infos_from_item(self.currentItem())
    
    def on_delete_selected(self):
        """
        Deletes the selected blast
        """
        if not self.selectedItems():
            return

        self.setStyleSheet("selection-background-color: {};".format(color.ERROR_COLOR))
        message_box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Critical,
                                            "Delete Blast",
                                            "Are you sure you want to delete this blast?",
                                            parent=self
                                            )

        delete_button = QtWidgets.QPushButton("Delete")
        delete_button.setStyleSheet("background-color: {};".format(color.ERROR_COLOR))

        cancel_button = QtWidgets.QPushButton("Cancel")
        message_box.addButton(cancel_button, QtWidgets.QMessageBox.RejectRole)
        message_box.addButton(delete_button, QtWidgets.QMessageBox.ApplyRole)
        message_box.setDefaultButton(cancel_button)
        result = message_box.exec_()

        self.setStyleSheet("selection-background-color: {};".format(color.INFO_COLOR))
        if result:
            item = self.selectedItems()[0]
            blast = self.get_blast_from_item(item)
            blast.delete()
            self.on_refresh()

    def get_blast_from_item(self, item):
        """
        Gets the blast from the given item
        :param QTableWidgetItem item: item to take the blast from
        :return: blast
        :rtype: BlastInfos
        """

        try:
            blast = self.rows_data.get(item.row())
        except AttributeError:
            if not hasattr(item, "_blast"):
                raise self.Error("No blast infos on item.")
            else:
                blast = item._blast
        return blast
    
    def add_entry(self, blast):
        """
        Adds a line to the PlayblastHistory with the given blast
        :param BlastInfos blast: blast to add to history panel
        """
        blast_type = "["
        blast_type += blast.has_mov and playblast_manager.MOV or "   "
        blast_type += "|"
        blast_type += blast.has_seq and playblast_manager.SEQ or "   "
        blast_type += "]:"
        warning = ""
        if blast.has_seq and (blast.seq_disk_range[0] != blast.start or blast.seq_disk_range[1] != blast.end):
            warning = "(/!\\ Incomplete Frames)"
        display = "%s by %s %4s->%-4s %s (%sx%s)*%.2f on %s" % (
            blast_type, blast.user,
            blast.start, blast.end, warning,
            blast.width, blast.height, blast.scale,
            time.ctime(blast.timestamp).rsplit(" ", 1)[0],
        )
        if blast.published_version:
            display += " (=> %s)" % blast.published_version

        user_item = QtWidgets.QTableWidgetItem(blast.user)
        range_item = QtWidgets.QTableWidgetItem("{} -> {}".format(blast.start, blast.end))
        published_info = "No"
        published_color = color.SECONDARY_COLOR
        if blast.published_version:
            published_info = blast.published_version
            published_color = HIGHLIGHT_COLOR
        published_item = QtWidgets.QTableWidgetItem(published_info)
        published_item.setTextColor(published_color)
        date_item = QtWidgets.QTableWidgetItem(datetime.fromtimestamp(blast.timestamp).strftime("%d/%m/%Y"))
        time_item = QtWidgets.QTableWidgetItem(datetime.fromtimestamp(blast.timestamp).strftime("%H:%M:%S"))

        for item in [user_item, range_item, published_item, date_item, time_item]:
            item.setTextAlignment(QtCore.Qt.AlignCenter)

        row_count = self.rowCount()
        self.setRowCount(row_count + 1)
        vertical_header_labels = [str(index+1) for index in range(row_count + 1)]
        vertical_header_labels.reverse()
        self.setVerticalHeaderLabels(vertical_header_labels)
        row_index = self.rowCount() - 1
        self.setItem(row_index, 0, user_item)
        self.setItem(row_index, 1, range_item)
        self.setItem(row_index, 2, date_item)
        self.setItem(row_index, 3, time_item)
        self.setItem(row_index, 4, published_item)

        self.rows_data[row_index] = blast

    def on_refresh(self):
        """
        Refreshes the PlayblastHistory view
        """
        try:
            history = self.playblast_panel.manager.get_history()
        except playblast_manager.PlayblastError as err:
            QtWidgets.QMessageBox.critical(
                self, "SupaBlast Manager Error", str(err)
            )
            return
        
        self.setRowCount(0)

        # Sort by date
        history.sort(key=lambda x: x.timestamp)
        history.reverse()
        for blast in history:
            self.add_entry(blast)

    def on_view_sequence(self, blast):
        """
        Triggered when double clicking a blast
        or when clicking the "Open in Pd Player" in the right click menu

        :param BlastInfos blast: blast to open in Viewer
        """
        self.playblast_panel.manager.view_blast_seq(blast)

    def on_explore(self, blast):
        """
        Opens the related folder in Windows
        :param BlastInfos blast: blast
        """
        self.playblast_panel.manager.explore_blast(blast)

    def on_publish(self, blast):
        """
        Triggered when clicking Publish in the right click menu of a blast
        Opens the PublishWindow
        :param BlastInfos blast: blast to publish
        :return:
        """
        PublishWindow(self.session, self.oid, self.playblast_panel, blast)


class StatusComboBox(QtWidgets.QComboBox):

    def __init__(self, statuses, statuses_colors, parent=None):
        from smks_kabaret.app.ui.gui.widgets.editors.smks_choice_editor import ComboBoxItemDelegate
        super(StatusComboBox, self).__init__(parent)

        self.addItems(statuses)
        for i, status in enumerate(statuses):
            status_color = statuses_colors.get(status)
            self.setItemData(i, status_color, QtCore.Qt.BackgroundRole)

        self.setItemDelegate(ComboBoxItemDelegate())

    def paintEvent(self, event):
        from smks_kabaret.app.ui.gui.widgets.editors.smks_choice_editor import draw_text
        # Initialize options with app settings
        painter = QtWidgets.QStylePainter(self)
        option = QtWidgets.QStyleOptionComboBox()
        option.initFrom(self)

        self.initStyleOption(option)

        # Text Margin
        text_margin = 12

        # Draw combo box
        painter.drawComplexControl(QtWidgets.QStyle.CC_ComboBox, option)

        # Get background color
        text_background_color = self.currentData(QtCore.Qt.BackgroundRole)

        draw_text(painter, option, self.currentText(), text_background_color, text_margin)


    def sizeHint(self):
        return QtCore.QSize(100, 35)


class SelectShotsWindow(QtWidgets.QDialog):

    """
    Window where you can select shots from
    """
    def __init__(self, publish_window, line_edit):
        super(SelectShotsWindow, self).__init__(publish_window)
        self.publish_window = publish_window
        self.setModal(True)
        self.line_edit = line_edit
        all_shots = sorted(publish_window.get_all_shots_names())

        include_shots = self.line_edit.text().split(", ")
        self.available_shots = publish_window.get_available_shots(include_shots=include_shots)

        layout = QtWidgets.QVBoxLayout()
        self.setWindowTitle("Select Shots")
        self.setLayout(layout)

        self.shot_list = QtWidgets.QListWidget()
        self.shot_list.setEditTriggers(QtWidgets.QTableWidget.NoEditTriggers)
        self.shot_list.setAlternatingRowColors(True)
        self.shot_list.setFocusPolicy(QtCore.Qt.NoFocus)
        self.shot_list.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        for i, shot in enumerate(all_shots):
            self.shot_list.addItem(shot)
            if shot not in self.available_shots:
                item = self.shot_list.item(i)
                item.setForeground(QtGui.QBrush(QtGui.QColor("{}".format(color.WARNING_COLOR))))
                item.setToolTip("<font color={}>Already in another status<font/>".format(color.WARNING_COLOR))

        button_layout = QtWidgets.QHBoxLayout()
        cancel_button = QtWidgets.QPushButton("Cancel")
        cancel_button.clicked.connect(self.on_cancel)

        ok_button = QtWidgets.QPushButton("OK")
        ok_button.setStyleSheet("background-color: {};".format(color.VALID_COLOR))
        ok_button.clicked.connect(self.on_ok)

        layout.addWidget(self.shot_list)
        layout.addLayout(button_layout)
        button_layout.addWidget(cancel_button)
        button_layout.addWidget(ok_button)
        self.show()

    def on_ok(self):
        """
        Triggered when pressing the ok button
        This will replace the text of the line edit of the related ShotStatusLine
        """

        # Check if shots are already in another status
        shot_list = [item.text() for item in self.shot_list.selectedItems()]
        clashing_shot_list = [shot for shot in shot_list if shot not in self.available_shots]
        clashing_shots_str = ", ".join(clashing_shot_list)

        if clashing_shot_list:
            message_box = QtWidgets.QMessageBox(self)
            message_box.setIcon(QtWidgets.QMessageBox.Warning)
            message_box.setWindowTitle("Select shots")
            auxiliary = "These shots are"
            pronoun = "them"
            if len(clashing_shot_list) <= 1:
                auxiliary = "This shot is"
                pronoun = "it"

            text = "{} already selected in other statuses:" \
                   "<p align='center'> <font color={}> {}</font><br><br>"\
                   "Do you still want to add {}?<br>"\
                   "<b> <font color={}>This will remove them from the other statuses<b/></font></p>".format(
                        auxiliary,
                        color.WARNING_COLOR,
                        clashing_shots_str,
                        pronoun,
                        color.WARNING_COLOR)

            message_box.setText(text)
            yes_button = QtWidgets.QPushButton("Yes")
            cancel_button = QtWidgets.QPushButton("Cancel")
            message_box.addButton(cancel_button, QtWidgets.QMessageBox.RejectRole)
            message_box.addButton(yes_button, QtWidgets.QMessageBox.ApplyRole)
            message_box.setDefaultButton(yes_button)
            result = message_box.exec_()

            if result:
                self.publish_window.remove_shots_from_statuses(clashing_shot_list)

            else:
                return

        shot_list_str = ", ".join(shot_list)
        self.line_edit.setText(shot_list_str)
        self.close()

    def on_cancel(self):
        """
        Triggered when Cancel button is pressed
        Closes this window
        :return:
        """
        self.close()


class ClickableLineEdit(QtWidgets.QLineEdit):
    """
    Provides a clicked signal when the line edit is clicked
    """
    clicked = QtCore.Signal()
    
    def __init__(self, parent=None):
        super(ClickableLineEdit, self).__init__(parent)
        self.textChanged.connect(self.text_changed)
        self.setStyleSheet("")
        
    def mousePressEvent(self, event):
        super(ClickableLineEdit, self).mousePressEvent(event)
        self.clicked.emit()

    def text_changed(self):
        self.setToolTip(self.text())


class ShotStatusLine(QtWidgets.QHBoxLayout):

    """
    Used in the PublishWindow of a layout
    The status line is composed of:
    - A ComboBox where you can choose a status from
    - A LineEdit where you can choose shots from the current sequence
    - 3 Buttons to fill the line edit with remaining shots, clear it, or delete this ShotsStatusLine
    All shots selected in the line edit will be split when publishing the layout,
    and sent to prod tracker with the given status
    """
    def __init__(self, statuses, colors, publish_window, default_index=None, parent=None):
        super(ShotStatusLine, self).__init__(parent)

        self.publish_window = publish_window

        self.combo_box = StatusComboBox(statuses, colors)
        self.combo_box.setMinimumWidth(80)
        self.combo_box.setToolTip("Shot status")
        self.combo_box.setSizePolicy(QtWidgets.QSizePolicy.Maximum, QtWidgets.QSizePolicy.Maximum)
        if default_index:
            self.combo_box.setCurrentIndex(default_index)
        self.status = self.combo_box.currentText()
        self.combo_box.currentTextChanged.connect(self.status_changed)


        self.line_edit = ClickableLineEdit()
        self.line_edit.setReadOnly(True)
        self.line_edit.setPlaceholderText("Click here to choose shots")
        self.line_edit.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Minimum)
        self.line_edit.clicked.connect(self.open_select_shots)

        self.add_remaining_button = QtWidgets.QPushButton()
        self.add_remaining_button.setIcon(resources.get_icon(("icons.flow", "bucket")))
        self.add_remaining_button.clicked.connect(self.add_remaining_shots)
        self.add_remaining_button.setToolTip("Fill with remaining shots")

        self.clear_button = QtWidgets.QPushButton()
        self.clear_button.setIcon(resources.get_icon(("icons.flow", "eraser")))
        self.clear_button.clicked.connect(self.clear_shots)
        self.clear_button.setToolTip("Clear shots")

        self.delete_button = QtWidgets.QPushButton()
        self.delete_button.setIcon(resources.get_icon(("icons.flow", "cancel")))
        self.delete_button.setToolTip("Remove this line")
        self.delete_button.clicked.connect(self.delete_shot_line)

        for button in (self.add_remaining_button, self.clear_button, self.delete_button):
            button.setSizePolicy(QtWidgets.QSizePolicy.Maximum, QtWidgets.QSizePolicy.Maximum)

        self.addWidget(self.combo_box)
        self.addWidget(self.line_edit)
        self.addWidget(self.add_remaining_button)
        self.addWidget(self.clear_button)
        self.addWidget(self.delete_button)

    def status_changed(self):
        """
        Triggered when the value of self.combo_box is changed
        If the status set already exists in a different ShotLineStatus, switch both statuses
        """
        current_status = self.get_combo_box().currentText()
        is_status_available = self.publish_window.is_status_available(self.get_combo_box().currentText(), [self])
        if not is_status_available:
            shot_line = self.publish_window.get_shot_line_with_status(current_status)
            shot_line.change_status(self.status)
        self.status = current_status

    def delete_shot_line(self):
        """
        Triggered when the delete button is pressed
        Deletes this ShotLineStatus
        """
        shot_lines_count = self.publish_window.get_shot_lines_count()
        if shot_lines_count <= 1:
            QtWidgets.QMessageBox.critical(self.publish_window,
                                           "Delete status",
                                           "You need at least one status for shots",
                                           QtWidgets.QMessageBox.Ok)

            return
        self.publish_window.delete_shot_line(self)

    def open_select_shots(self):
        """
        Opens the list of shots to select (SelectShotsWindow)
        """
        SelectShotsWindow(self.publish_window, self.line_edit)

    def clear_shots(self):
        """
        Triggered when pressing the clear button
        Clears the text from self.line_edit
        """
        self.line_edit.clear()

    def add_remaining_shots(self):
        """
        Sets the text of the shot status line edit with the remaining shots
        (Shots that are already in other shots line edits are ignored)
        """
        include_shots = self.line_edit.text().split(", ")
        remaining_shots = self.publish_window.get_available_shots(include_shots=include_shots)
        self.line_edit.setText(", ".join(remaining_shots))

    def change_status(self, status):
        """
        Changes the status of self.combo_box by the given one
        :param str status: new status
        :return:
        """
        self.combo_box.setCurrentText(status)

    def get_available_status_index(self):
        """
        Gets the next available status index
        Used to avoid having multiple ShotLineStatus with the same statuses
        """
        return self.publish_window.get_available_status_index()

    def get_combo_box(self):
        return self.combo_box

    def get_line_edit(self):
        return self.line_edit

    def get_add_remaining_button(self):
        return self.add_remaining_button

    def get_clear_button(self):
        return self.clear_button

    def get_delete_button(self):
        return self.delete_button


class PublishWindow(QtWidgets.QDialog):
    """
    Window that show when clicking on publish in a right click menu of a blast
    """
    def __init__(self, session, oid, playblast_panel, blast):
        from smks_studio.utils import color
        super(PublishWindow, self).__init__(playblast_panel)
        self.playblast_panel = playblast_panel
        self.blast = blast
        self.work = session.get_actor("Flow").get_object(oid)
        self.task = self.work.get_task()
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose, True)
        self.setWindowTitle("Supa Publish")

        self.shot_lines = []
        self.kabaret_task = session.get_actor("Flow").get_object(oid).get_task()
        self.resize(200, 200)

        can_publish, check_message = self.playblast_panel.manager.check_blast(blast)

        if check_message:
            if can_publish:
                self.playblast_panel.history_panel.setStyleSheet(
                    "selection-background-color: {};".format(color.WARNING_COLOR))

                no_button = QtWidgets.QPushButton("No")
                yes_button = QtWidgets.QPushButton("Yes")

                message_box = QtWidgets.QMessageBox(self)
                message_box.setIcon(QtWidgets.QMessageBox.Warning)
                message_box.setWindowTitle("SupaBlast Manager - Publish")
                message_box.setText("<p align='center'>{} \nDo you still want to publish ?</p>".format(check_message))
                message_box.addButton(no_button, QtWidgets.QMessageBox.RejectRole)
                message_box.addButton(yes_button, QtWidgets.QMessageBox.ApplyRole)
                message_box.setDefaultButton(yes_button)
                result = message_box.exec_()

                self.playblast_panel.history_panel.setStyleSheet(
                    "selection-background-color: {};".format(HIGHLIGHT_COLOR))

                if not result:
                    return

            else:
                QtWidgets.QMessageBox.critical(
                    self, "SupaBlast Manager - Publish", "<h3>" + check_message +
                                                  "</h3><h4>Blast Publishing cancelled",
                    QtWidgets.QMessageBox.Ok
                )
                return

        info_label = QtWidgets.QLabel("This will publish the current "
                                      "scene and the blast,\n "
                                      "then send the blast to production tracker")
        info_label.setAlignment(QtCore.Qt.AlignCenter)
        info_label.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Maximum)
        info_label.setStyleSheet("background-color: {};"
                                 "color: {};"
                                 "padding: 3px;".format(TERTIARY_COLOR,
                                                    HIGHLIGHT_COLOR))

        comment_label = QtWidgets.QLabel("Comment")
        comment_label.setToolTip("Comment of the publish")

        self.comment_text_edit = QtWidgets.QTextEdit()
        self.comment_text_edit.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Maximum)
        self.comment_text_edit.setPlaceholderText("Add a comment here")
        self.comment_text_edit.setToolTip("Comment of the publish")

        validate_label = QtWidgets.QLabel("Validate")
        validate_label.setToolTip("Validate scene and send to next department")
        self.validate_bool = QtWidgets.QCheckBox()
        self.validate_bool.setToolTip("Validate scene and send to next department")

        status_label = QtWidgets.QLabel("Status")

        for label in [info_label, comment_label, validate_label, status_label]:
            label.setAlignment(QtCore.Qt.AlignCenter)
        self.status_choices = self.work.publish.status.choices()
        self.color_choices = self.work.publish.status.colors()
        self.status_combo_box = StatusComboBox(self.status_choices, self.color_choices)

        button_layout = QtWidgets.QHBoxLayout()
        self.cancel_button = QtWidgets.QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.cancel)
        self.publish_button = QtWidgets.QPushButton("Publish")
        self.publish_button.setStyleSheet("background-color: {};".format(color.VALID_COLOR))
        self.publish_button.clicked.connect(self.publish)
        self.main_layout = QtWidgets.QVBoxLayout()

        self.grid_layout = QtWidgets.QGridLayout()

        self.grid_layout.addWidget(info_label, 0, 0, 1, 2)

        self.grid_layout.addWidget(comment_label, 1, 0)
        self.grid_layout.addWidget(self.comment_text_edit, 1, 1)

        self.grid_layout.addWidget(validate_label, 2, 0)
        self.grid_layout.addWidget(self.validate_bool, 2, 1)

        self.grid_layout.addWidget(status_label, 3, 0)
        self.grid_layout.addWidget(self.status_combo_box, 3, 1)

        self.main_layout.addLayout(self.grid_layout)

        if isinstance(self.task, AnimTask):
            task_type_label = QtWidgets.QLabel("Task")
            task_type_label.setAlignment(QtCore.Qt.AlignCenter)
            self.task_type_combo_box = QtWidgets.QComboBox()
            self.task_type_combo_box.addItems(self.work.publish.task.choices())
            self.grid_layout.addWidget(task_type_label, 4, 0)
            self.grid_layout.addWidget(self.task_type_combo_box, 4, 1)

        elif isinstance(self.task, LayoutTask):
            self.all_shots_names = [shot.name() for shot in self.task.get_sequence_shots()]
            status_label.setText("Layout status")

            self.shots_status_layout = QtWidgets.QVBoxLayout()

            shots_status_group = QtWidgets.QGroupBox()
            shots_status_group.setTitle("Shot statuses")
            shots_status_group.setLayout(self.shots_status_layout)

            add_status_layout = QtWidgets.QHBoxLayout()
            add_status_layout.addStretch(20)

            add_status_button = QtWidgets.QPushButton()
            add_status_button.setIcon(resources.get_icon(("icons.flow", "plus")))
            add_status_button.setToolTip("Add status")
            add_status_button.clicked.connect(self.add_status_line)
            add_status_layout.addWidget(add_status_button)

            self.shots_status_layout.addLayout(add_status_layout)
            self.add_status_line()
            self.main_layout.addWidget(shots_status_group)

            self.resize(420, 200)

        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.publish_button)

        self.main_layout.addLayout(button_layout, QtCore.Qt.AlignRight)
        self.setLayout(self.main_layout)
        self.show()

    def get_shot_lines_count(self):
        """
        Gets the current count of ShotStatusLine
        :return: number of shot status lines
        :rtype: int
        """
        return len(self.shot_lines)

    def remove_shots_from_statuses(self, shot_list):
        """
        Removes given shot lists from line edits of all ShotStatusLine objects
        :param list(str) shot_list: list of shot names to remove from statuses
        """
        for shot_line in self.shot_lines:
            shot_set = set(shot_list)
            line_edit = shot_line.get_line_edit()
            line_edit_set = set(line_edit.text().split(", "))
            if shot_set.intersection(line_edit_set):
                new_shots = line_edit_set.difference(shot_set)
                new_shots_str = ", ".join(new_shots)
                line_edit.setText(new_shots_str)

    def get_shot_line_with_status(self, status):
        """
        Gets the shot line with the given status
        :param str status: Name of the status
        :return: Shot line or None if no shot line has this status
        :rtype: StatusShotLine or NoneType
        """

        for shot_line in self.shot_lines:
            if status == shot_line.status:
                return shot_line

    def is_status_available(self, status, exclude_shot_lines=None):
        """
        Determines if status is not already used by any of the status combo boxes from ShotStatusLine
        :param str status: name of the status to check
        :param list(ShotStatusLine) or None exclude_shot_lines: Shot line to exclude from status available check
        :return: True or False
        :rtype: bool
        """
        shot_lines = self.shot_lines
        if exclude_shot_lines:
            shot_lines = [shot for shot in shot_lines if shot not in exclude_shot_lines]

        unavailable_statuses = []
        for shot_line in shot_lines:
            combo_box = shot_line.get_combo_box()
            unavailable_statuses.append(combo_box.currentText())

        return status not in unavailable_statuses

    def delete_shot_line(self, shot_line):
        """
        Deletes given shot line from gui and self.shot_lines list
        :param ShotStatusLine shot_line: shot line to delete
        """
        item_count = shot_line.count()
        for i in reversed(range(item_count)):
            shot_line.itemAt(i).widget().setParent(None)
        self.shot_lines.remove(shot_line)

    def get_available_status_index(self):
        """
        Finds the next available status index
        Used when adding a shot status line to change the combo box value to be different from other lines
        :return: index of the next available index, or -1 if nothing is available
        :rtype: int
        """
        all_status_indexes = range(len(self.status_choices))
        unavailable_status_indexes = []
        for shot_line in self.shot_lines:
            combo_box = shot_line.get_combo_box()
            unavailable_status_indexes.append(combo_box.currentIndex())

        available_status_indexes = [i for i in all_status_indexes if i not in unavailable_status_indexes]
        if available_status_indexes:
            return available_status_indexes[0]

        else:
            return -1

    def get_all_shots_names(self):
        """
        Gets the names of sequence"s shots
        :return: list of shot names
        :rtype: list
        """
        return self.all_shots_names

    def get_available_shots(self, include_shots=None):
        """
        Gets all shots that are not already in a line edit from a ShotStatusLine
        :param list include_shots: list of shot to not exclude from available shots
        :return: list of available shots
        :rtype: list(str)
        """

        all_shots = self.get_all_shots_names()
        unavailable_shots = []

        for shot_line in self.shot_lines:
            line_edit = shot_line.line_edit
            unavailable_shots.extend(line_edit.text().split(", "))

        if include_shots:
            unavailable_shots = [shot for shot in unavailable_shots if shot not in include_shots]

        available_shots = [shot for shot in all_shots if shot not in unavailable_shots]
        return available_shots

    def add_status_line(self):
        """
        Adds a gui status line to define status for selected shots
        """
        available_index = self.get_available_status_index()
        if available_index != -1:
            layout = ShotStatusLine(self.status_choices, self.color_choices, self, available_index)
            self.shots_status_layout.addLayout(layout)
            self.shot_lines.append(layout)
        else:
            QtWidgets.QMessageBox.critical(self,
                                           "Add status",
                                           "No more status available",
                                           QtWidgets.QMessageBox.Ok)

    def cancel(self):
        """
        Called when pressing the cancel button
        Closes the PublishWindow
        """
        self.close()

    def publish(self):
        """
        Triggered when pressing the publish button
        Publishes the blast and the scene, then send infos to production tracker if possible
        """
        message = self.comment_text_edit.toPlainText()
        if not message:
            QtWidgets.QMessageBox.critical(
                self,
                "SupaBlast Manager - Publish",
                "You must give a publish message"
            )
            return

        if isinstance(self.kabaret_task, AnimTask):
            try:
                self.playblast_panel.manager.publish_anim_blast(self.blast, message,
                                                                self.status_combo_box.currentText(),
                                                                self.task_type_combo_box.currentText(),
                                                                self.validate_bool.isChecked())
            except playblast_manager.PlayblastError as err:
                traceback.print_exc()
                QtWidgets.QMessageBox.information(
                    self, "SupaBlast Manager - Publish",
                    str(err)
                )
        else:
            shots_by_status = dict()
            all_shots = []
            for shot_line in self.shot_lines:
                shots = shot_line.get_line_edit().text().split(", ")
                shots_by_status[shot_line.get_combo_box().currentText().lower()] = shots
                all_shots.extend([shot for shot in shots if shot != ""])

            if not all_shots:
                QtWidgets.QMessageBox.critical(
                    self,
                    "SupaBlast Manager - Publish",
                    "You must give at least one shot in the <font color={}> "
                    "Shot statuses </font> section".format(HIGHLIGHT_COLOR)
                )
                return
            try:
                self.playblast_panel.manager.publish_layout_blast(self.blast, message, shots_by_status,
                                                                  self.status_combo_box.currentText(),
                                                                  self.validate_bool.isChecked())
            except playblast_manager.PlayblastError as err:
                traceback.print_exc()
                QtWidgets.QMessageBox.information(
                    self, "SupaBlast Manager - Publish",
                    str(err)
                )

        self.playblast_panel.history_panel.on_refresh()
        self.close()


class TimeSlider(QtWidgets.QSlider):
    """
    Time slider of the PlayerPanel
    """
    def __init__(self, player_panel, parent=None):
        super(TimeSlider, self).__init__(parent)
        self.player_panel = player_panel
        self.setOrientation(QtCore.Qt.Horizontal)
        self.setRange(0, 0)
        self.sliderMoved.connect(self.player_panel.time_slider_moved)

    def mousePressEvent(self, event):
        super(TimeSlider, self).mousePressEvent(event)
        self.player_panel.time_slider_moved()


class PlayerPanel(QtWidgets.QWidget):

    """
    Player to preview playblast directly in the playblast manager
    """

    def __init__(self, parent=None):
        super(PlayerPanel, self).__init__(parent)

        self.playing = False
        self.blast = None
        self.image_files = []
        self.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        self.player = QtWidgets.QLabel()
        self.player.setStyleSheet("background-color: black;")
        self.player.setAlignment(QtCore.Qt.AlignCenter)
        self.player.setSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.MinimumExpanding)
        self.player.setMinimumSize(100, 100)

        icon = resources.get_icon(("icons.flow", "supa_prod"))
        pixmap = icon.pixmap(QtCore.QSize(int(self.player.width() / 2), int(self.player.height())))
        image = pixmap.toImage()
        x = - self.player.width() / 2 + pixmap.width() / 2
        y = - self.player.height() / 2 + pixmap.height() / 2
        resized_image = image.copy(x, y, self.player.width(), self.player.height())
        pixmap = pixmap.fromImage(resized_image)
        self.pixmap = pixmap

        self.player.setPixmap(self.pixmap)

        self.sequence_dir = QtCore.QDir()

        self.player_frame_rate = 25

        self.time_line = QtCore.QTimeLine()
        self.time_line.setEasingCurve(QtCore.QEasingCurve.Linear)
        self.time_line.frameChanged.connect(self.frame_changed)
        self.time_line.finished.connect(self.finished)
        self.time_line.setUpdateInterval(int(1000/self.player_frame_rate))

        self.frame_count = QtWidgets.QPushButton()
        self.frame_count.setSizePolicy(QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Minimum)
        self.frame_count.setText("1")
        self.frame_count.setEnabled(False)
        self.frame_count.setCheckable(True)
        self.frame_count.clicked.connect(self.set_frame_count)

        self.play_button = QtWidgets.QPushButton()
        self.play_button.setIcon(resources.get_icon(("icons.flow", "play_midnight")))
        self.play_button.clicked.connect(self.play)

        self.next_frame_button = QtWidgets.QPushButton()
        self.next_frame_button.setIcon(resources.get_icon(("icons.flow", "next_frame_midnight")))
        self.next_frame_button.setCheckable(False)
        self.next_frame_button.pressed.connect(self.move_next_frame)

        self.previous_frame_button = QtWidgets.QPushButton()
        self.previous_frame_button.setIcon(resources.get_icon(("icons.flow", "previous_frame_midnight")))

        self.previous_frame_button.setCheckable(False)
        self.previous_frame_button.pressed.connect(self.move_previous_frame)

        self.disable_control_buttons()

        self.time_slider = TimeSlider(self)

        self.error_label = QtWidgets.QLabel()
        self.error_label.setSizePolicy(QtWidgets.QSizePolicy.Preferred,
                                       QtWidgets.QSizePolicy.Maximum)
        self.error_label.setAlignment(QtCore.Qt.AlignCenter)

        # Create layouts to place inside widget
        control_layout = QtWidgets.QGridLayout()
        control_layout.setContentsMargins(0, 0, 0, 0)
        control_layout.addWidget(self.frame_count, 0, 0)
        control_layout.addWidget(self.play_button, 1, 0)
        control_layout.addWidget(self.previous_frame_button, 1, 1)
        control_layout.addWidget(self.next_frame_button, 1, 2)
        control_layout.addWidget(self.time_slider, 1, 3)

        self.player_layout = QtWidgets.QVBoxLayout()
        self.player_layout.addWidget(self.player)
        self.player_layout.addWidget(self.error_label)

        self.player_layout.addLayout(control_layout)

        # Set widget to contain window contents
        self.setLayout(self.player_layout)
        self.resize(600, 600)

    def load_frame(self, file_path):
        """
        Loads the frame from the given path in the player while keeping scale correctly
        :param str file_path: file path of the frame
        """
        self.pixmap.load(file_path)
        pixmap = self.pixmap.scaled(self.player.width(), self.player.height(), QtCore.Qt.KeepAspectRatio)
        self.player.setPixmap(pixmap)

    def resizeEvent(self, event):
        """
        Resize the pixmap so it fits the player (QLabel)
        :param QEvent event: event
        """
        pixmap = self.pixmap.scaled(self.player.width(), self.player.height(), QtCore.Qt.KeepAspectRatio)
        self.player.setPixmap(pixmap)

    def finished(self):
        """
        Triggered when the playblast ended in the player
        Pauses the player
        """
        self.time_line.setPaused(True)
        self.time_line.setStartFrame(1)
        self.play_button.setIcon(resources.get_icon(("icons.flow", "play_midnight")))

        self.playing = False

    def frame_changed(self):
        """
        Triggered when frame changed in the player
        Changes the image to match the frame and set the frame count accordingly
        """
        self.set_slider_position(self.time_line.currentFrame())
        current_image = self.image_files[self.time_line.currentFrame()-1]
        self.load_frame(current_image.filePath())
        self.set_frame_count()

    def set_frame_count(self):
        """
        Sets the frame count from the current frame of self.time_line
        """
        if self.frame_count.isChecked():
            current_frame = str(self.time_line.currentFrame())
            tooltip = "Shot frame\n" \
                      "Click to switch to Sequence frame"
        else:
            current_frame = str(self.time_line.currentFrame() + self.blast.start - 1)
            tooltip = "Sequence frame\n" \
                      "Click to switch to Shot frame"
        self.frame_count.setText(current_frame)
        self.frame_count.setToolTip(tooltip)

    def open_sequence(self, blast):
        """
        Opens the given blast in the player
        :param BlastInfos blast: blast to open
        """
        self.blast = blast
        self.sequence_dir.setPath(blast.seq_path())
        self.player_frame_rate = blast.frame_rate
        self.time_line.setUpdateInterval(int(1000/self.player_frame_rate))
        self.image_files = [image for image in self.sequence_dir.entryInfoList() if image.isFile()
                            and image.suffix() in ["png", "jpg", "jpeg"]]
        if not self.image_files:
            self.handle_error("No image found for this playblast")
        else:
            self.load_frame(self.image_files[0].filePath())
            self.time_line.setCurrentTime(1)
            self.enable_control_buttons()
            self.duration_changed(len(self.image_files))
            self.error_label.clear()
            self.set_frame_count()

    def play(self):
        """
        Triggered when the play button is clicked in the PlayerPanel
        Starts the time line and plays the blast if blast is paused,
        or pause it if its already playing
        Also sets the icon of the play button to match the current state
        """
        if not self.playing:

            self.play_button.setIcon(resources.get_icon(("icons.flow", "pause_midnight")))
            if self.time_line.currentFrame() == self.time_line.endFrame():
                self.time_line.setCurrentTime(0)
            self.time_line.resume()
            self.playing = True
        else:
            self.time_line.setPaused(True)
            self.play_button.setIcon(resources.get_icon(("icons.flow", "play_midnight")))
            self.playing = False

    def time_slider_moved(self):
        """
        Triggered when the time slider cursor is moved
        Change the frame according to the new position of the slider
        """
        current_frame = self.time_slider.sliderPosition()
        self.move_to_frame(current_frame)

    def move_to_frame(self, frame):
        """
        Moves the player to the given frame
        :param int frame: frame to move to
        """
        target_time = math.floor(float(frame) / self.player_frame_rate * 1000)
        self.time_line.setCurrentTime(target_time)

    def move_next_frame(self):
        """
        Triggered when next frame button is clicked
        Moves the player to the next frame
        """
        current_frame = self.time_slider.sliderPosition()
        target_frame = current_frame + 1
        self.move_to_frame(target_frame)

    def move_previous_frame(self):
        """
        Triggered when previous frame button is clicked
        Moves the player to the previous frame
        """
        current_frame = self.time_slider.sliderPosition()
        target_frame = current_frame - 1
        self.move_to_frame(target_frame)

    def disable_control_buttons(self):
        """
        Disables the control buttons (play, previous frame, next frame)
        Used when first opening the playblast manager, when no blast is selected
        """
        for button in [self.play_button, self.previous_frame_button, self.next_frame_button, self.frame_count]:
            button.setEnabled(False)

    def enable_control_buttons(self):
        """
        Enables the control buttons (play, previous frame, next frame)
        Used when opening a blast in the player
        """
        for button in [self.play_button, self.previous_frame_button, self.next_frame_button, self.frame_count]:
            button.setEnabled(True)

    def duration_changed(self, duration):
        """
        Triggered when a blast is selected in the PlayblastHistory
        Changes the duration of the time line with the duration of the new playblast
        :param int duration: duration of the blast (in frames)
        """
        self.time_slider.setRange(1, duration)
        self.time_line.setFrameRange(1, len(self.image_files))
        self.time_line.setDuration(int(float(duration) / self.player_frame_rate * 1000))

    def set_slider_position(self, position):
        """
        Sets the slider position with th given one
        :param int position: new slider position
        """
        if self.playing:
            self.time_line.setPaused(True)
            self.time_slider.setSliderPosition(position)
            self.time_line.resume()
        else:
            self.time_slider.setSliderPosition(position)

    def handle_error(self, error_message):
        """
        Called when encountering an error trying to open a blast in the player
        Will display the error below the player and set and error icon of the player
        :param str error_message: message of the error
        """
        self.disable_control_buttons()
        self.error_label.setText(error_message)

        icon = self.player.style().standardIcon(QtWidgets.QStyle.SP_DialogCancelButton)
        pixmap = icon.pixmap(QtCore.QSize(int(self.player.width()/2), int(self.player.height())))
        image = pixmap.toImage()
        x = - self.player.width() / 2 + pixmap.width() / 2
        y = - self.player.height() / 2 + pixmap.height() / 2
        resized_image = image.copy(x, y, self.player.width(), self.player.height())
        pixmap = pixmap.fromImage(resized_image)
        self.pixmap = pixmap
        self.player.setPixmap(self.pixmap)


class PlayBlastPanel(QtWidgets.QWidget):

    """
    Main window of the play blast manager
    """
    def __init__(self, parent, session, oid, montage_range_value, play_sequence_action, play_movie_action,
                 publish_blast_action, default_camera, local_path, scene_path):
        super(PlayBlastPanel, self).__init__(parent, QtCore.Qt.Window)

        self.manager = playblast_manager.PlayBlastManager(
            montage_range_value, play_sequence_action, play_movie_action,
            publish_blast_action, default_camera, local_path, scene_path
        )
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose, True)
        self.setWindowIcon(resources.get_icon(("icons.flow", "supa_prod")))
        self.setStyleSheet("QWidget{{"
                           "background-color: {primary};"
                           "selection-background-color: {highlight};"
                           "}}"
                           
                           "QComboBox{{"
                           "background-color: {lighter};"
                           "border: solid 0px transparent;"
                           "border-radius: 3px;"
                           "}}"
                           
                           "QComboBox::drop-down{{"
                           "subcontrol-origin: padding;"
                           "subcontrol-position: top right;"
                           "width: 15px;"
                           "border-left-width: 1px;"
                           "border-left-color: {primary};"
                           "border-left-style: solid;"
                           "border-top-right-radius: 3px;"
                           "border-bottom-right-radius: 3px;"
                           "}}"
                 
                           "QComboBox::down-arrow{{"
                           "width: 10px;"
                           "height: 10px;"
                           "image: url({arrow});"
                           "}}"
                           
                           "QToolTip{{"
                           "background-color: {primary};"
                           "color: {text};"
                           "}}"
                           
                           "QListWidget{{"
                           "background-color: {primary};"
                           "alternate-background-color: {secondary};"
                           "}}"
                           
                           "QPushButton{{"
                           "color: {text};"
                           "background-color: {lighter};"
                           "}}"
                           
                           "QPushButton:disabled{{"
                           "background-color: {tertiary};"
                           "}}"
                           
                           "QPushButton:pressed{{"
                           "background-color: {secondary};"
                           "}}"
                           
                           "QTableView{{"
                           "color: {text};"
                           "alternate-background-color: {secondary};"
                           "selection-background-color: {highlight}"
                           "}}"
                           
                           "QSlider::groove:horizontal{{"
                           "height: 6px;"
                           "border-radius:4px;"
                           "}}"
                           
                           "QSlider::handle:horizontal{{"
                           "background-color: {text};"
                           "margin: -10px 0px;"
                           "width: 8px;"
                           "height: 10px;"
                           "border-radius: 4px;"
                           "}}"
                           
                           "QSlider::add-page:horizontal{{"
                           "border-radius: 4px;"
                           "background: {secondary};"
                           "margin: 0.5px;"
                           "}}"
                           
                           "QSlider::sub-page:horizontal{{"
                           "border-radius: 4px;"
                           "background: {text};"
                           "margin: 0.5px;"
                           
                           "}}"
                           "QTextEdit{{"
                           "background-color: {lighter};"
                           "}}"
                           
                           "QLineEdit{{"
                           "background-color: {lighter};"
                           "}}"
                           
                           "QGroupBox QLabel{{"
                           "background-color: transparent;"
                           "}}"
                           
                           "QGroupBox QCheckBox{{"
                           "background-color: transparent;"
                           "}}"
                           
                           "QCheckBox::indicator{{"
                           "width: 13px;"
                           "height: 13px;"
                           "}}"
                           
                           "QCheckBox::indicator::checked{{"
                           "background-color: {lighter};"
                           "image: url({check});"
                           "}}"
                           
                           "QCheckBox::indicator::unchecked{{"
                           "background-color: {lighter};"
                           "}}"
                           
                           "QCheckBox::indicator::checked:hover{{"
                           "background-color: {lighter};"
                           "border: 1px solid {highlight};"
                           "padding: -1px"
                           "}}"
                           
                           "QCheckBox::indicator::unchecked:hover{{"
                           "background-color: {lighter};"
                           "border: 1px solid {highlight};"
                           "padding: -1px"
                           "}}"
                           
                           "QGroupBox{{"
                           "background-color: {tertiary};"
                           "border: 0px solid transparent;"
                           "}}"
                           
                           "QGroupBox::title{{"
                           "font-weight: bold;"
                           "padding-top: -3px;"
                           "padding-left: 3px;"
                           "color: {highlight}"
                           "}}"
                           
                           
                           "QTabWidget{{"
                           "background-color: {secondary};"
                           "}}"
                           
                           "QTabWidget::pane{{"
                           "background: {primary};"
                           "}}"
                           
                           "QTabBar::tab{{"
                           "background-color: {secondary};"
                           "}}"
                           
                           "QTabBar::tab:selected{{"
                           "background-color: {primary};"
                           "}}"
                           
                           "QScrollBar::sub-page:vertical, QScrollBar::add-page:vertical{{"
                           "background-color: {secondary}"
                           "}}"
                           
                           "QScrollBar{{"
                           "background-color: {text}"
                           "}}".format(
                                       primary=PRIMARY_COLOR,
                                       secondary=SECONDARY_COLOR,
                                       tertiary=TERTIARY_COLOR,
                                       text=TEXT_COLOR,
                                       highlight=HIGHLIGHT_COLOR,
                                       lighter=LIGHTER_COLOR,
                                       check=resources.get("icons.flow", "check").replace("\\", "/"),
                                       arrow=resources.get("icons.flow", "down_triangular_arrow_midnight").replace(
                                           "\\", "/")
                                       )
                           )

        self.session = session
        self.oid = oid
        self.setWindowTitle("SupaBlast Manager")
        self.setLayout(QtWidgets.QVBoxLayout())
        splitter = QtWidgets.QSplitter(self)
        self.layout().addWidget(splitter)

        self.param_panel = PlayBlastParams(self)
        self.scroll_param_panel = QtWidgets.QScrollArea()
        self.scroll_param_panel.setFocusPolicy(QtCore.Qt.NoFocus)
        self.scroll_param_panel.setWidgetResizable(True)
        self.scroll_param_panel.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOn)
        self.scroll_param_panel.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.scroll_param_panel.setWidget(self.param_panel)

        self.player_panel = PlayerPanel()
        self.tab_widget = QtWidgets.QTabWidget()

        self.tab_widget.addTab(self.player_panel, "Player")
        self.tab_widget.addTab(self.scroll_param_panel, "Settings")

        self.history_panel = HistoryPanel(self.session, self.oid, self)

        splitter.addWidget(self.tab_widget)
        splitter.addWidget(self.history_panel)

        self.history_panel.on_refresh()

        self.resize(self.player_panel.width() + self.history_panel.width(), self.player_panel.height())
        splitter.setSizes([600, 600])

        previous_frame_shortcut = QtWidgets.QShortcut(QtGui.QKeySequence.MoveToPreviousChar, self)
        previous_frame_shortcut.activated.connect(self.player_panel.move_previous_frame)

        next_frame_shortcut = QtWidgets.QShortcut(QtGui.QKeySequence.MoveToNextChar, self)
        next_frame_shortcut.activated.connect(self.player_panel.move_next_frame)

        play_shortcut = QtWidgets.QShortcut(QtGui.QKeySequence(QtCore.Qt.Key_Space), self)
        play_shortcut.activated.connect(self.player_panel.play)

        delete_shortcut = QtWidgets.QShortcut(QtGui.QKeySequence(QtCore.Qt.Key_Delete), self)
        delete_shortcut.activated.connect(self.history_panel.on_delete_selected)

        self.resize(1280, 720)
            
    def refresh(self):
        self.history_panel.on_refresh()

    def get_blast_options(self):
        try:
            return self.param_panel.get_blast_options()
        except self.param_panel.ParamError as err:
            QtWidgets.QMessageBox.critical(
                self, "SupaBlast Manager Error", str(err)
            )
            raise
        except Exception as err:
            QtWidgets.QMessageBox.critical(
                self, "Error: ", str(err)
            )
            raise

    def on_blast_ended(self, blast):
        """
        Triggered when maya is done making a blast
        :param BlastInfos blast: Created blast
        """
        import tempfile

        blast.check_results()

        if tempfile.gettempdir() in os.path.abspath(blast.scene_path):
            os.remove(blast.scene_path)
        self.history_panel.on_refresh()

        self.history_panel.select_row(0)

    def blast(self, params):
        """
        Make a new blast with the given params
        :param PlayBlastHUDParams params: params of the blast to create
        """
        ok, message = self.manager.check_context(**params)
        if not ok:
            QtWidgets.QMessageBox.warning(
                self, "WARNING", message
            )
        try:
            blast = self.manager.blast(**params)
        except playblast_manager.PlayblastError as err:
            QtWidgets.QMessageBox.critical(
                self, "ERROR", str(err)
            )
            raise
        else:
            self.on_blast_ended(blast)

    def on_blast_seq(self):
        """
        Called when creating a new blast by clicking the blast button in the HistoryPanel
        Creates a blast with the params chosen in the PlayBlastHUDParams
        """
        params = self.param_panel.get_blast_options()
        params["type"] = playblast_manager.SEQ
        self.blast(params)

    def open_sequence(self, blast):
        """
        Opens the blast in the PlayerPanel
        :param BlastInfos blast: blast to open
        """
        self.player_panel.open_sequence(blast)


def show_panel(session, oid, montage_range_value, play_sequence_action, play_movie_action,
               publish_blast_action, default_camera,
               local_path, scene_path):
    from .. import utils
    try:
        mw = utils.get_main_window("PlayBlast Panel creation aborted.")

        panel = PlayBlastPanel(
            mw, session, oid, montage_range_value, play_sequence_action, play_movie_action,
            publish_blast_action, default_camera, local_path, scene_path
        )
        panel.show()

    except RuntimeError as e:
        raise e
