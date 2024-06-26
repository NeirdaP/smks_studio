'''

import smks_studio.flow.common.dcc_scripts.maya.layout_gui
reload(smks_studio.flow.common.dcc_scripts.maya.layout_gui)

'''

import os
import math
from functools import partial
from kabaret.app import resources

try:
    from qtpy import QtGui, QtWidgets
    from qtpy import QtCore
except ImportError:
    from PySide import QtGui, QtWidgets
    from PySide import QtCore

_THE_PANEL = None
ADD_ICON = resources.get_icon(("icons.flow", "plus"))
MULTI_ADD_ICON = resources.get_icon(("icons.flow", "multiple_plus"))
MAGNET_ICON = resources.get_icon(("icons.flow", "magnet"))
LOCK_ICON = resources.get_icon(("icons.flow", "lock"))
UNLOCK_ICON = resources.get_icon(("icons.flow", "unlock"))
SINGLE_ICON = resources.get_icon(("icons.flow", "arrow_bracket"))
BOTH_ICON = resources.get_icon(("icons.flow", "arrow_brackets_bar"))
ALL_ICON = resources.get_icon(("icons.flow", "double_arrow_brackets_bar"))
MOVE_ICON = resources.get_icon(("icons.flow", "move"))
SELECT_ICON = resources.get_icon(("icons.flow", "cursor"))
UPDATE_ICON = resources.get_icon(("icons.flow", "update"))
COGWHEEL_ICON = resources.get_icon(("icons.flow", "cogwheel"))
CANCEL_ICON = resources.get_icon(("icons.flow", "cancel"))
OK_ICON = resources.get_icon(("icons.flow", "ok"))
HELP_ICON = resources.get_icon(("icons.flow", "question_mark"))
ARROW_ICON = resources.get_icon(("icons.flow", "arrow"))
MONTAGE_ICON = resources.get_icon(("icons.flow", "clapperboard"))

LOCK_PIXMAP = resources.get_pixmap("icons.flow", "lock")
UNLOCK_PIXMAP = resources.get_pixmap("icons.flow", "unlock")
SINGLE_PIXMAP = resources.get_pixmap("icons.flow", "arrow_bracket")
BOTH_PIXMAP = resources.get_pixmap("icons.flow", "arrow_brackets_bar")
ALL_PIXMAP = resources.get_pixmap("icons.flow", "double_arrow_brackets_bar")
MOVE_PIXMAP = resources.get_pixmap("icons.flow", "move")
SELECT_PIXMAP = resources.get_pixmap("icons.flow", "cursor")
UPDATE_PIXMAP = resources.get_pixmap("icons.flow", "update")
COGWHEEL_PIXMAP = resources.get_pixmap("icons.flow", "cogwheel")
CANCEL_PIXMAP = resources.get_pixmap("icons.flow", "cancel")
OK_PIXMAP = resources.get_pixmap("icons.flow", "ok")
HELP_PIXMAP = resources.get_pixmap("icons.flow", "question_mark")
ARROW_PIXMAP = resources.get_pixmap("icons.flow", "arrow")


def visible_assets_in_cameras(maya, camera):
    cmds = maya.cmds
    import smks_studio.flow.common.dcc_scripts.maya.utils as maya_utils

    if cmds.window("Kabaret_Casting_Finder", exists=True):
        cmds.deleteUI("Kabaret_Casting_Finder", window=True)
    window = cmds.window("Kabaret_Casting_Finder", widthHeight=(500, 500))
    cmds.paneLayout()
    pan = cmds.modelPanel()
    cmds.showWindow(window)

    cmds.modelPanel(pan, e=True, camera=camera)
    cmds.modelEditor(pan, e=True, activeView=True)
    # activeView = mui.M3dView.active3dView()

    items = set()
    ## playbackOptions from shot first & last

    min_time = cmds.playbackOptions(query=True, minTime=True)
    max_time = cmds.playbackOptions(query=True, maxTime=True)

    # pas = fraction du range + min & max
    for frame in list(range(int(min_time), int(max_time), 10)) + [max_time]:
        cmds.currentTime(frame)
        frustum_objects = maya_utils.list_objects_in_camera_frustum(camera)
        items.update(frustum_objects)

    return list(items)


def select_visible_assets(maya, shot):
    if shot.camera:
        camera = shot.camera
    else:
        model_panel = maya.cmds.getPanel(wf=True)
        if maya.cmds.getPanel(wf=True) not in maya.cmds.getPanel(type='modelPanel'):
            raise RuntimeError("Please select a viewer !")
        camera = maya.cmds.modelPanel(model_panel, q=True, camera=True)

    objects = visible_assets_in_cameras(maya, camera)
    objects = maya.cmds.listRelatives(objects, c=True, type="mesh", fullPath=True) or []
    objects.append(camera)
    maya.cmds.select(objects, replace=True)


def add_assets_to_shot(layout, shot, objects):
    shot_infos = shot.shot_infos
    casting = shot_infos['casting']
    for object in objects:
        asset_namespace = object.split(':')[0]
        if asset_namespace in casting:
            continue
        try:
            casted_item = layout.get_casting().get_mapped(asset_namespace)
            info = casted_item.get_casting_info()
        except Exception as e:
            print(e)
            continue
        casting[asset_namespace] = info
    shot_infos['casting'] = casting
    shot.set_infos(shot_infos)
    shot.apply_edits()
    return casting


def set_assets_to_shot(layout, shot, objects):
    shot_infos = shot.shot_infos
    casting = dict()

    cam = layout.root().project().assets.get_default_cam()
    cam_namespace = cam.name()
    cam_oid = cam.oid()

    for obj in objects:
        asset_namespace = obj.split(':')[0]
        if asset_namespace in casting:
            continue
        try:
            if asset_namespace == cam_namespace:
                info = {'asset_oid': cam_oid, 'ref_id': 1, 'namespace': asset_namespace}

            else:
                casted_item = layout.get_casting().get_mapped(asset_namespace)
                info = casted_item.get_casting_info()

        except Exception as e:
            print(e)
            continue
        casting[asset_namespace] = info
    shot_infos['casting'] = casting
    shot.set_infos(shot_infos)
    shot.apply_edits()
    return casting


class ShotHandle(object):
    
    def __init__(self):
        super(ShotHandle, self).__init__()
        self.highlight_color = QtGui.QColor('#FF8888')
        self.color = QtGui.QColor('#444488')
        
        self.pen = QtCore.Qt.NoPen
        
        self.highlight_brush = QtGui.QBrush(self.highlight_color)
        self.default_brush = QtGui.QBrush(self.color)
        self.brush = self.default_brush
        
        self.rect = QtCore.QRect(0, 0, 10, 10)
        
        self.width = 10
        self.height = 10

        self.flipper = 0
        
    def set_size(self, w, h):
        self.width = 16
        self.height = 16
        
    def set_left_pos(self, x, y):
        self.flipper = -1
        self.rect.setX(x-self.width/2)
        self.rect.setY(y+self.height/2)
        self.rect.setWidth(self.width)
        self.rect.setHeight(self.height)
    
    def set_right_pos(self, x, y):
        self.flipper = 1
        self.rect.setX(x-self.width/2)
        self.rect.setY(y+self.height/2)
        self.rect.setWidth(self.width)
        self.rect.setHeight(self.height)
    
    def set_highlight(self, b):
        if b:
            self.brush = self.highlight_brush
        else:
            self.brush = self.default_brush
            
    def paint(self, p):
        p.setPen(self.pen)
        p.setBrush(self.brush)
        p.drawChord(self.rect, 16*90, self.flipper*16*180)


class Shot(object):
    
    class STATUS:
        STEADY = 1
        EDITING = 2
        SAVING = 3
        
    def __init__(self, shot_line, shot_infos, save_callback):
        super(Shot, self).__init__()

        try:
            import maya
            import maya.cmds
        except ImportError:
            self._maya = None
        else:
            self._maya = maya
        self.shot_line = shot_line
        self._save_callback = save_callback
        self.shot_infos = None
        self._edited_infos = {}
        self.casting = None
        self.camera = None
        self.first = self.last = self.nb_frames = 0
        self.shot_name = self.label = ''

        self.set_infos(shot_infos)
        
        self.status = self.STATUS.STEADY
        
        self._selected = False
        self.highlight = False
        self.rect = None
        
        self._default_bg_color = QtGui.QColor(100, 100, 200)
        self._need_save_bg_color = QtGui.QColor(160, 80, 60)
        self._saving_bg_color = QtGui.QColor('#FFFF88')
        self.bg_color = self._default_bg_color
        
        self._default_bg_color_hi = QtGui.QColor(140, 150, 220)
        self._need_save_bg_color_hi = QtGui.QColor(220, 140, 120)
        self._saving_bg_color_hi = QtGui.QColor('#FFFFDD')
        self.bg_color_hi = self._default_bg_color_hi
        
        self.brush = QtGui.QBrush(self.bg_color)
        
        self._selected_pen = QtGui.QPen(QtGui.QColor('#44FFFF'), 2)
        self._highlight_pen = QtGui.QPen(QtGui.QColor('#DDDDFF'), 2)
        self._default_pen = QtCore.Qt.NoPen
        self.pen = self._default_pen
        
        self._default_label_pen = QtGui.QPen(QtGui.QColor('#000000'))
        self.label_pen = self._default_label_pen
        
        self.left_handle = ShotHandle()
        self.right_handle = ShotHandle()
        
        self.update_colors()

    def set_infos(self, shot_infos):
        self.shot_infos = shot_infos
        self._edited_infos.clear()
        
        self.casting = shot_infos.get('casting')
        
        self.shot_name = self.shot_infos.get('name')
        self.first = int(self.shot_infos.get('first'))
        self.last = int(self.shot_infos.get('last'))
        cameras = self.shot_infos.get('cameras')
        if cameras and self._maya:
            print(cameras, self._maya.cmds.ls(cameras, cameras=True))
            cameras = self._maya.cmds.ls(cameras, cameras=True)
            if cameras:
                self.camera = cameras[0]
        self.nb_frames = self.last-self.first+1

        self.update_label()
    
    def edited_first(self):
        return self.first+self._edited_infos.get('move_first', 0)
        
    def move_first(self, nb_frames):

        self._edited_infos["move_first"] = nb_frames
        self.status = self.STATUS.EDITING
        self.update_label()
        self.update_colors()

    def set_first(self, first):
        frame_number = first-self.first
        self.move_first(first-self.first)
        return frame_number
        
    def edited_last(self):
        return self.last+self._edited_infos.get('move_last', 0)
    
    def move_last(self, nb_frames):
        self._edited_infos['move_last'] = nb_frames
        self.status = self.STATUS.EDITING
        self.update_label()
        self.update_colors()
    
    def set_last(self, last):
        frame_number = last-self.last
        self.move_last(frame_number)
        return frame_number

    def apply_snap(self, nb_frames, snap_threshold, mode="center"):
        """
        :param int nb_frames: Number of frames that the shot is moved
        :param int snap_threshold: number of frame to check for near shots
        :param mode: movement mode, how the shot is being moved, available modes are:
                    "left": when the left handle is moved,
                    "right": when the right handle is moved,
                    "center": when the whole shot is moved
        :return: number of frames to move with snapping
        """
        shots_infos = [shot.shot_infos for shot in self.shot_line.shots() if shot is not self]
        if mode == "left":
            shots_last = [shot_info["last"] for shot_info in shots_infos]
            # Add frame 0 so it will snap on frame 1
            if 0 not in shots_last:
                shots_last.append(0)
            closest_shot = self._find_closest_shot_with_threshold(self.first + nb_frames, snap_threshold, "last")
            if closest_shot:
                self.shot_line._snapped_shot = closest_shot, "last"
                return closest_shot.shot_infos["last"] - self.first + 1
            else:
                self.shot_line._snapped_shot = False
                return nb_frames

        if mode == "right":
            closest_shot = self._find_closest_shot_with_threshold(self.last + nb_frames, snap_threshold, "first")
            if closest_shot:
                self.shot_line._snapped_shot = closest_shot, "first"
                return closest_shot.shot_infos["first"] - self.last - 1
            else:
                self.shot_line._snapped_shot = False
                return nb_frames

        if mode == "center":
            closest_first = self._find_closest_shot_with_threshold(self.last + nb_frames, snap_threshold, "first")
            shots_last = [shot_info["last"] for shot_info in shots_infos]
            # Add frame 0 so it will snap on frame 1
            if 0 not in shots_last:
                shots_last.append(0)
            closest_last = self._find_closest_shot_with_threshold(self.first + nb_frames, snap_threshold, "last")

            if closest_first is None and closest_last is None:
                self.shot_line._snapped_shot = None
                return nb_frames
            elif not closest_first and closest_last:
                self.shot_line._snapped_shot = closest_last, "last"
                return closest_last.shot_infos["last"] - self.first + 1
            elif not closest_last and closest_first:
                self.shot_line._snapped_shot = closest_first, "first"
                return closest_first.shot_infos["first"] - self.last - 1
            else:

                closest_value = min(abs(closest_last.shot_infos["last"]), abs(closest_first.shot_infos["first"]))
                if closest_value == abs(closest_first.shot_infos["first"]):
                    self.shot_line._snapped_shot = closest_first, "first"
                    return closest_first.shot_infos["first"] - self.last - 1
                else:
                    self.shot_line._snapped_shot = closest_last, "last"
                    return closest_last.shot_infos["last"] - self.first + 1

    def _find_closest_shot_with_threshold(self, number, threshold, key):
        def get_shot_attr(shot):
            return shot.shot_infos[key]

        closest_shot = min(self.shot_line.shots(), key=lambda x: abs(get_shot_attr(x) - number))
        if abs(get_shot_attr(closest_shot) - number) > threshold:
            return None
        return closest_shot

    def edited_nb_frames(self):
        return self.edited_last()-self.edited_first()+1
    
    def add_casting(self, asset_infos):
        self._edited_infos['added_casting'] = asset_infos
        self.status = self.STATUS.EDITING
        self.update_colors()
    
    def remove_casting(self, asset_infos):
        self._edited_infos['removed_casting'] = asset_infos
        self.status = self.STATUS.EDITING
        self.update_colors()
    
    def edited_casting(self):
        casting = self.casting or dict()
        casting.update(self._edited_infos.get('added_casting', dict()))
        for namespace, removed in self._edited_infos.get('removed_casting', dict()).items():
            if namespace in casting:
                del casting[namespace]
        return casting
     
    def has_edits(self):
        return self._edited_infos and True or False
    
    def apply_edits(self):
        self.shot_infos['first'] = self.edited_first()
        self.shot_infos['last'] = self.edited_last()
        self.shot_infos['casting'] = self.edited_casting()
        self.set_infos(self.shot_infos)
        self.status = self.STATUS.SAVING
        self.update_label()
        self.update_colors()
        self._save_callback(self)

    def on_saved(self):
        self.status = self.STATUS.STEADY
        self.update_label()
        self.update_colors()
        
    def cancel_edits(self):
        self._edited_infos.clear()
        self.status = self.STATUS.STEADY
        self.update_label()
        self.update_colors()
        
    def set_rect(self, rect):
        self.rect = rect
        self._update_handle_rects()
        self._update_brush()
    
    def set_selected(self, b):
        self._selected = b
        self.update_colors()
    
    def is_selected(self):
        return self._selected
    
    def set_highlight(self, b, left, centet, right):
        self.highlight = b
        self.left_handle.set_highlight(b and left)
        self.right_handle.set_highlight(b and right)
        self.update_colors()

    def update_label(self):
        self.label = '%s\n%d->%d\n%d' % (self.shot_name, self.first, self.last, self.nb_frames)
        if not self._edited_infos:
            return
        else:
            self.label += '\nEdit: [%s->%s]' % (
                self.first+self._edited_infos.get('move_first', 0),
                self.last+self._edited_infos.get('move_last', 0),
            )
            
    def update_colors(self):
        if self._selected:
            self.pen = self._selected_pen
        elif 0 and self.highlight:
            self.pen = self._highlight_pen
        else:
            self.pen = self._default_pen

        if self.highlight:
            self.label_pen = self._highlight_pen
        else:
            self.label_pen = self._default_label_pen
            
        if self.status == self.STATUS.STEADY:
            self.bg_color = self._default_bg_color
            self.bg_color_hi = self._default_bg_color_hi
        elif self.status == self.STATUS.EDITING:
            self.bg_color = self._need_save_bg_color
            self.bg_color = self._need_save_bg_color
            self.bg_color_hi = self._need_save_bg_color_hi
        elif self.status == self.STATUS.SAVING:
            self.bg_color = self._saving_bg_color
            self.bg_color_hi = self._saving_bg_color_hi
            
        self._update_brush()

    def _update_brush(self):
        if not self.rect:
            return
        lg = QtGui.QLinearGradient(
            QtCore.QPointF(self.rect.topLeft()),
            QtCore.QPointF(self.rect.bottomRight())
        )
        lg.setColorAt(0, self.bg_color)
        lg.setColorAt(1, self.bg_color_hi)
        self.brush = lg
    
    def _update_handle_rects(self):
        r = self.rect
        center_y = r.y()+r.height()/2
        
        h_w = max(r.width()/10, 4)
        h_h = max(r.height()/10, 4)
        
        self.left_handle.set_size(h_w, h_h)
        self.left_handle.set_left_pos(
            self.rect.x(), 
            center_y
        )

        self.right_handle.set_size(h_w, h_h)
        self.right_handle.set_right_pos(
            self.rect.x()+r.width(), 
            center_y
        )
        
    def paint(self, p, view_rect):
        p.setRenderHint(p.Antialiasing, False)
        
        p.setPen(self.pen)
        p.setBrush(self.brush)
        p.drawRect(self.rect)
        
        if self.rect.right() > 0:
            label_rect = self.rect.adjusted(5,5,-5,0)
            label_rect.setWidth(view_rect.width()-10)
            if label_rect.left() < 0:
                label_rect.moveLeft(5)
            p.setPen(self.label_pen)
            p.drawText(
                label_rect, 
                QtCore.Qt.AlignLeft|QtCore.Qt.AlignTop, 
                self.label, 
            )
                    
        p.setRenderHint(p.Antialiasing, True)

        self.left_handle.paint(p) 
        self.right_handle.paint(p)       


class Signal(object):

    def __init__(self):
        super(Signal, self).__init__()
        self._callbacks = set()

    def connect(self, callback):
        self._callbacks.add(callback)

    def emit(self, *args):
        for callback in self._callbacks:
            callback(*args)


class ShotLine(QtWidgets.QWidget):
    
    LOCKED = 90
    SINGLE = 100
    BOTH = 110
    ALL = 120
    SELECT = 130
    MOVE = 140

    def __init__(self, layout_panel):
        super(ShotLine, self).__init__(layout_panel)
        self.layout_panel = layout_panel
        self._shots = []
        self._edited = []
        self._selection_square = []
        self._current_action = []
        self.selection_timer = QtCore.QTimer(self)
        self.selection_timer.setInterval(30)

        self.undo_history = []
        self.redo_history = []
        self.frame_width = 1
        self.frame_center = 0
        self.zoom_factor = 3

        self._press_pos = None
        self._edit_pos = None
        self._panning = False
        self._shot_clipboard = None
        self._time_offset = 0

        self.dirty = True
        
        self._edit_mode = self.LOCKED
        self._mouse_mode = self.MOVE
        self._snap_mode = True
        self._snap_threshold = 10
        self._snapped_shot = None
        self.setMouseTracking(True)

        self.setSizePolicy(QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding))
        self.selection_changed = Signal()
        self.setFocusPolicy(QtCore.Qt.ClickFocus)
        
        try:
            import maya
            import maya.cmds
        except ImportError:
            self._maya = None
        else:
            self._maya = maya

        self._update_shot_actions()

    def _update_shot_actions(self):

        if self.edit_mode() != self.LOCKED:
            if self._maya is None:
                self._shot_actions = (
                    ('Shot settings', self._open_shot_settings),
                )
            else:
                self._shot_actions = (
                    ('Set playback range', self._set_playback_range),
                    ('Select visibles asset', self._select_visible_assets),
                    ('Copy casting', self._copy_shot_casting),
                    ('Paste casting', self._paste_shot_casting),
                    ('Select casting in maya', self._select_casting),
                    ('Add selected to casting', self._add_selected_as_shot_casting),
                    ('Define casting from selected', self._set_selected_as_shot_casting),
                )
        else:
            self._shot_actions = (
                ('Shots are locked, no action', lambda *args: None),
            )

    def set_edit_mode(self, mode):
        self._edit_mode = mode
        self._update_shot_actions()

    def set_mouse_mode(self, mode):
        self._mouse_mode = mode

    def set_snap_mode(self, bool_value):
        self._snap_mode = bool_value

    def edit_mode(self):
        return self._edit_mode

    def mouse_mode(self):
        return self._mouse_mode

    def snap_mode(self):
        return self._snap_mode

    def clear(self):
        self._shots = []
        self._edited = []
        self._time_offset = 0
        self.frame_width = 1
        self._press_pos = None
        self._edit_pos = None
        self._panning = False
        
        self.dirty = True

    def add_shot(self, shot_info):
        self._shots.append(Shot(self, shot_info, self._save_shot))
        self.dirty = True
    
    def shots(self):
        return self._shots
    
    def _save_shot(self, shot):
        shot_infos = shot.shot_infos
        self.layout_panel.save_shot(shot_infos)
        self._on_shot_saved(shot)
        self.dirty = True
        self.update()
        
    def _on_shot_saved(self, shot):
        shot.on_saved()
        self.dirty = True
        self.update()
        
    def update_layout(self):
        for shot in self._shots:
            self.update_shot_layout(shot)
        self.dirty = False
    
    def update_shot_layout(self, shot):
        point_of_interest = self.width()/2

        x_end_pos = int((self._time_offset + shot.edited_first() - 1) * self.zoom_factor + point_of_interest)
        rect = QtCore.QRect(
            x_end_pos,
            0,
            self.frame_width * shot.edited_nb_frames() * self.zoom_factor,
            self.height(),
        )
        rect.adjust(1, 1, -1, -1)
        shot.set_rect(rect)

    def zoom_layout(self):
        for shot in self._shots:
            self.zoom_shot_layout(shot)
        self.dirty = False

    def zoom_shot_layout(self, shot):

        aw = int(self.width() / 2)
        self.frame_center = int(self.frame_at(aw))
        rect = QtCore.QRect(
            (shot.edited_first() - 1) * self.zoom_factor,
            0,
            self.frame_width * shot.edited_nb_frames() * self.zoom_factor,
            self.height(),
        )
        rect.adjust(1, 1, -1, -1)
        shot.set_rect(rect)

    def _do_popup(self, shot, pos):
        menu = QtWidgets.QMenu(self)
        if shot:
            for label, callback in self._shot_actions:
                menu.addAction(label, lambda _shot=shot, _cb=callback: _cb(_shot))

        menu.popup(self.mapToGlobal(pos))
        
    def _do_select(self, shots):
        if not isinstance(shots, list):
            shots = [shots]
        else:
            shots = [shot for shot in shots]
        km = QtWidgets.QApplication.keyboardModifiers()
        if km & QtCore.Qt.ControlModifier:
            for shot in shots:
                shot.set_selected(False)

        elif km & QtCore.Qt.ShiftModifier:
            for shot in shots:
                shot.set_selected(True)

        else:
            for s in self._shots:
                s.set_selected(False)

            for shot in shots:
                shot.set_selected(True)

        self.update()
        self._on_selection_changed()

    def selected_shots(self):
        return [shot for shot in self._shots if shot.is_selected()]

    def _on_selection_changed(self):
        self.selection_changed.emit(self.selected_shots())
        
    def resizeEvent(self, event):
        self.dirty = True
        return super(ShotLine, self).resizeEvent(event)

    def hit(self, pos): 
        handle_fraction = 10 
        for shot in self._shots:
            if shot.rect.contains(pos):
                px = pos.x()
                left = px < shot.rect.x()+shot.rect.width()/handle_fraction
                right = px > shot.rect.x()+(shot.rect.width()/handle_fraction)*(handle_fraction-1)
                center = not left and not right

                return shot, left, center, right
        return None, False, False, False

    def _edit_hit(self, shot, left, center, right):
        if self._edit_mode == self.SINGLE:
            return [(shot, left, center, right)]
        
        if self._edit_mode == self.BOTH:
            ret = []
            if left:
                frames = [shot.first-1, shot.first, shot.first+1]
            elif right:
                frames = [shot.last-1, shot.last, shot.last+1]
            else:
                return [(shot, left, center, right)]
            for s in self._shots:
                s_left, s_right = False, False
                if s.first in frames:
                    s_left = True
                if s.last in frames:
                    s_right = True
                if s_left or s_right:
                    ret.append((s, s_left, False, s_right))
            return ret

        if self._edit_mode == self.ALL:
            ret = []
            if left:
                min = shot.first -1
            elif right:
                min = shot.last -1
            else:
                return [(shot, left, center, right)]
            for s in self._shots:
                s_left, s_right = False, False
                if s.first > min:
                    s_left = True
                if s.last > min:
                    s_right = True
                if s_left or s_right:
                    ret.append((s, s_left, False, s_right))
            return ret
        
        if self._edit_mode == self.LOCKED:
            return []
        
        raise ValueError('Unkown Edit Mode: %r' % (self._edit_mode,))
    
    def frame_at(self, x):
        return x-self._time_offset
    
    def mousePressEvent(self, event):
        self._press_pos = event.pos()
        shot, left, center, right = self.hit(self._press_pos)
        self._do_select(shot or [])
        if event.button() == QtCore.Qt.LeftButton:
            edit_frame_nb_instances = EditFrameNumber.instances
            if edit_frame_nb_instances:
                for i in edit_frame_nb_instances:
                    i.apply_edits()
                    i.close()

            if event.modifiers() & QtCore.Qt.AltModifier:
                self.unsetCursor()
                self._panning = [self._time_offset or 1, self.frame_width]

            else:
                hit, left, center, right = self.hit(self._press_pos)
                if hit is not None and (left or right or center):
                    self._edit_pos = event.pos()
                    for shot in self.selected_shots():
                        self._edited.append(self._edit_hit(shot, left, center, right))

                else:
                    # Set the _selection_square coordinates to current mouse position,
                    # to update it in the mouseMoveEvent,
                    # then draw it in the paintEvent
                    self._selection_square = [self._press_pos, self._press_pos]

        elif event.button() == QtCore.Qt.RightButton and not self._edited:
            self.unsetCursor()
            shot, left, center, right = self.hit(self._press_pos)
            if shot is not None:
                if not shot.is_selected():
                    self._do_select(shot or [])

    def mouseReleaseEvent(self, event):
        dist = event.pos().x() - self._press_pos.x()
        if self._edited:
            for shots_edit_info in self._edited:
                for shot, left, center, right in shots_edit_info:
                    if shot.has_edits():
                        if event.button() == QtCore.Qt.LeftButton:
                            shot.apply_edits()

                        else:
                            shot.cancel_edits()
                        self.dirty = True
                    else:
                        self._do_select(shot or [])
                self.update()
            
        elif not self._panning and dist < 3:
            shot, left, center, right = self.hit(event.pos())
            if event.button() == QtCore.Qt.RightButton:
                self._do_popup(shot, event.pos())
            else:
                self._do_select(shot or [])

        if self._selection_square:
            self._do_select(self.get_shots_in_selection())

        if self._current_action:
            self.undo_history.append(self._current_action)
        self._current_action = []
        self._edited = []
        self._edit_pos = None
        self._panning = 0
        self._selection_square = []
        self._snapped_shot = None
        self.selection_timer.stop()
        return super(ShotLine, self).mouseReleaseEvent(event)

    def time_offset_to_pixels(self, time_offset):
        x_pos = int(time_offset * self.zoom_factor)

        return x_pos

    def _on_drag_right(self, time_offset):
        self._time_offset -= time_offset
        self._selection_square[0] = QtCore.QPoint(self._selection_square[0].x() - time_offset * self.zoom_factor,
                                                  self._selection_square[0].y())

        self.update_layout()
        self.update()

    def _on_drag_left(self, time_offset):
        self._time_offset -= time_offset
        self._selection_square[0] = QtCore.QPoint(
            self._selection_square[0].x() - time_offset * self.zoom_factor,
            self._selection_square[0].y())

        self.update_layout()
        self.update()

    def mouseMoveEvent(self, event):
        self.frame_at(event.pos().x())
        if self._panning:
            self._time_offset = int((self._panning[0] + (event.pos().x() - self._press_pos.x()) / self.zoom_factor))

            self.dirty = True
            
        elif not self._edited:
            self.selection_timer.stop()
            # Highlight under mouse:
            if not self.dirty:
                for shot in self._shots:
                    shot.set_highlight(False, False, False, False)
                hit, left, center, right = self.hit(event.pos())
                if hit is not None:
                    for shot, left, center, right in self._edit_hit(hit, left, center, right):
                        shot.set_highlight(True, left, center, right)
                if self._selection_square:
                    self._selection_square[1] = event.pos()
                    for shot in self.get_shots_in_selection():
                        shot.set_highlight(True, False, True, False)
                    # Offset timeline if selection goes beyond widget
                    time_offset_left = event.pos().x()
                    time_offset_right = event.pos().x() - self.width()

                    try:
                        self.selection_timer.timeout.disconnect()
                    except RuntimeError:
                        pass

                    if event.pos().x() > self.width():
                        self._on_drag_right(time_offset_right)
                        self.selection_timer.timeout.connect(partial(self._on_drag_right, time_offset_right))
                        self.selection_timer.start()

                    elif event.pos().x() < 0:
                        self._on_drag_left(time_offset_left)
                        self.selection_timer.timeout.connect(partial(self._on_drag_left, time_offset_left))
                        self.selection_timer.start()

                if left or right:
                    if not self._edit_mode == self.LOCKED:
                        self.setCursor(QtCore.Qt.SizeHorCursor)
                    else:
                        self.unsetCursor()
                elif center:
                    if not self.edit_mode() == self.LOCKED:

                        if self.mouse_mode() == self.MOVE:
                            self.setCursor(QtCore.Qt.SizeAllCursor)
                        else:
                            self.unsetCursor()
                    else:
                        self.unsetCursor()
                else:
                    self.unsetCursor()
                
        else:
            # apply edit
            xo = int((int(event.pos().x()) - int(self._edit_pos.x()))/self.zoom_factor)
            nb_frames = int(xo/self.frame_width)
            for shots_edit_info in self._edited:
                for shot, left, center, right in shots_edit_info:
                    # TODO: make the snap work when multiple shots are selected
                    # For now it's disabled as it snaps each shots individually, and they can snap to each other
                    # Should be snapping only the start and the end of the whole group of shots
                    if left:
                        if self.snap_mode() and len(self._edited) == 1:
                            nb_frames = shot.apply_snap(nb_frames, self._snap_threshold, "left")
                        shot.move_first(nb_frames)
                        self._current_action.append(partial(shot.move_first, -nb_frames))
                        self.update_shot_layout(shot)

                    if right:
                        if self.snap_mode() and len(self._edited) == 1:
                            nb_frames = shot.apply_snap(nb_frames, self._snap_threshold, "right")
                        shot.move_last(nb_frames)
                        self._current_action.append(partial(shot.move_last, -nb_frames))

                        self.update_shot_layout(shot)

                    if center:
                        if self.mouse_mode() == self.MOVE:
                            if self.snap_mode() and len(self._edited) == 1:
                                nb_frames = shot.apply_snap(nb_frames, self._snap_threshold, "center")
                            shot.move_first(nb_frames)
                            shot.move_last(nb_frames)
                            self._current_action.append(partial(shot.move_first, -nb_frames))
                            self._current_action.append(partial(shot.move_last, -nb_frames))
                            self.update_shot_layout(shot)

        self.update()
        return super(ShotLine, self).mouseMoveEvent(event)

    def mouseDoubleClickEvent(self, event):
        press_pos = (event.x(), event.y())
        if event.button() == QtCore.Qt.LeftButton:
            shot, left, center, right = self.hit(self._press_pos)
            if shot is not None and (left or right or center):
                if self.edit_mode() is not self.LOCKED:
                    instances = EditFrameNumber.instances
                    if instances:
                        for i in instances:
                            i.apply_edits()
                            i.close()
                    EditFrameNumber(shot=shot, parent=self, pos=press_pos)

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key_Escape:
            instances = EditFrameNumber.instances
            if instances:
                for i in instances:
                    i.close()
        else:
            super(ShotLine, self).keyPressEvent(event)

    def undo(self):
        if not self.undo_history:
            return
        last_action = self.undo_history[-1]
        redo_action = []
        for undo_func in last_action:
            undo_func()
            redo_action.append(partial(undo_func.func, -undo_func.args[0]))
        for shot in self.shots():
            shot.apply_edits()
        self.redo_history.append(redo_action)
        del self.undo_history[-1]

    def redo(self):
        if not self.redo_history:
            return
        undo_action = []
        last_action = self.redo_history[-1]
        for redo_func in last_action:
            redo_func()
            undo_action.append(partial(redo_func.func, -redo_func.args[0]))
        for shot in self.shots():
            shot.apply_edits()
        self.undo_history.append(undo_action)
        del self.redo_history[-1]

    def wheelEvent(self, event):
        import ctypes
        zoom_threshold = 0.5
        user32 = ctypes.windll.user32
        screen_size_x = user32.GetSystemMetrics(0)
        if event.modifiers() == QtCore.Qt.AltModifier:
            self.zoom_factor += float(event.delta()) / screen_size_x
            if self.zoom_factor <= zoom_threshold:
                self.zoom_factor = zoom_threshold
        else:
            self.zoom_factor += float(event.delta()) / screen_size_x * 2
            if self.zoom_factor <= zoom_threshold:
                self.zoom_factor = zoom_threshold

        self.update_layout()
        self.update()

    def paintEvent(self, ev):
        if self.dirty:
            self.update_layout()
            
        p = QtGui.QPainter(self)

        # Shots
        p.setRenderHint(p.Antialiasing, False)
        view_rect = self.rect()
        for shot in self._shots:
            shot.paint(p, view_rect)

        # Frame 1:
        p.setRenderHint(p.Antialiasing, True)
        p.setPen(QtGui.QPen(QtGui.QColor("#b0b0b0")))
        p.setBrush(QtGui.QBrush(QtGui.QColor("#b0b0b0")))
        frame_1 = int(self.width()/2 + self.frame_width + self._time_offset * self.zoom_factor)
        frame_1_rect = QtCore.QRect(frame_1, 0, self.frame_width*2, self.height())
        p.fillRect(frame_1_rect, p.brush())
        p.drawText(frame_1, self.height()/10, " 1")

        # Frame center:
        p.setRenderHint(p.Antialiasing, True)
        aw = int(self.width()/2)
        self.frame_center = int(self.frame_at(aw))
        p.setPen(QtCore.Qt.NoPen)

        p.setBrush(QtCore.Qt.NoBrush)
        p.setPen(QtGui.QPen(QtGui.QColor("#ffd92e")))
        p.drawRect(aw, 0, self.frame_width, self.height())
        p.drawText(aw, int(self.height()/2), " {}".format(int(self.frame_center + 1 - self.width()/2)))

        # Selection square:
        if self._selection_square:
            p.setBrush(QtCore.Qt.NoBrush)
            pen = QtGui.QPen(QtGui.QColor("#ffd92e"))
            pen.setStyle(QtCore.Qt.DashLine)
            p.setPen(pen)
            p.drawRect(QtCore.QRect(self._selection_square[0], self._selection_square[1]))

        # Draw Snapping Effect
        if self._snapped_shot:
            shot = self._snapped_shot[0]
            snap_pos = shot.rect.x() - 1
            if self._snapped_shot[1] == "last":
                snap_pos += shot.rect.width() + 2

            p.setBrush(QtCore.Qt.NoBrush)
            pen = QtGui.QPen(QtGui.QColor('#444488'), 5)
            p.setPen(pen)
            p.drawLine(QtCore.QLine(snap_pos, 1, snap_pos, self.height() - 1))
            p.drawLine(QtCore.QLine(snap_pos - 10, 1, snap_pos + 10, 1))
            p.drawLine(QtCore.QLine(snap_pos - 10, self.height() - 1, snap_pos + 10, self.height() - 1))

    def _open_shot_settings(self, shot):
        if self.edit_mode() is not self.LOCKED:
            ShotSettings(shot=shot, parent=self)

    def _set_playback_range(self, shot):
        scene_first = self.layout_panel.layout_task.get_montage().get_scene_range()[0]
        self._maya.cmds.playbackOptions(min=scene_first+shot.first, max=scene_first+shot.last-1)
        self._maya.cmds.currentTime(scene_first+shot.first)

    def _select_visible_assets(self, shot):
        scene_first = self.layout_panel.layout_task.get_montage().get_scene_range()[0]
        self._set_playback_range(shot)
        select_visible_assets(self._maya, shot)

    def _select_casting(self, shot):
        from ..utils import list_objects_in_namespace

        shot_infos = shot.shot_infos
        casting = shot_infos['casting']
        objects = []
        for asset_namespace in casting:
            objects += list_objects_in_namespace(asset_namespace)
        self._maya.cmds.select(objects)

    def _copy_shot_casting(self, shot):
        self._shot_clipboard = shot.shot_infos['casting']

    def _paste_shot_casting(self, shot):
        shot_infos = shot.shot_infos
        shot_infos['casting'] = self._shot_clipboard
        shot.set_infos(shot_infos)
        shot.apply_edits()

    def _add_selected_as_shot_casting(self, shot):
        objects = self._maya.cmds.ls(["*", "*::*"], sl=True, objectsOnly=True)
        casting = add_assets_to_shot(self.layout_panel.layout_task, shot, objects)
        self.layout_panel._update_casting_display(casting.keys())

    def _set_selected_as_shot_casting(self, shot):
        objects = self._maya.cmds.ls(["*", "*::*"], sl=True, objectsOnly=True)
        casting = set_assets_to_shot(self.layout_panel.layout_task, shot, objects)
        self.layout_panel._update_casting_display(casting.keys())

    def get_shots_in_selection(self):
        shots_in_selection = []

        if not self._selection_square:
            return shots_in_selection

        selection_rect = QtCore.QRect(self._selection_square[0], self._selection_square[1])
        for shot in self.shots():
            if selection_rect.contains(shot.rect) or selection_rect.intersects(shot.rect):
                shots_in_selection.append(shot)

        return shots_in_selection


class ShotLineCtrls(QtWidgets.QToolBar):
    
    def __init__(self, parent, shot_line, layout_panel):
        super(ShotLineCtrls, self).__init__(parent)
        try:
            import maya
            import maya.cmds
        except ImportError:
            self._maya = None
        else:
            self._maya = maya

        self.setStyleSheet(
            "QWidget {"
            "   background: rgb(160, 80, 60);"
            "}"
            
            "QToolBar {"
            "   background: rgb(160, 80, 60);"
            "}"
            
            "QAbstractButton:checked {"
            "   border: 1px solid transparent;"  
            "   background: rgb(130, 50, 30);"
            "}"
            
            "QAbstractButton{"
            "   border: 1px solid transparent;"
            "}"
            
            "QAbstractButton:hover {"
            "   border: 1px solid rgb(130, 50, 30);"
            "}"
            
            "QToolTip {"
            "   background-color: rgb(180, 100, 60);"
            "   color: rgb(255, 255, 224);"
            "}"

            "QMessageBox{"
            "    background-color: rgb(50, 50, 70);"
            "    color: rgb(50, 50, 70)"  
            "}"
            "QMessageBox QLabel {"
            "    background-color: rgb(50, 50, 70);"
            "}"

        )

        self.shot_line = shot_line
        self.layout_panel = layout_panel

        current_mode = self.shot_line.edit_mode()
        lock_mode = QtWidgets.QActionGroup(self)
        handle_modes = QtWidgets.QActionGroup(self)
        mouse_modes = QtWidgets.QActionGroup(self)
        utils_modes = QtWidgets.QActionGroup(self)
        tools = QtWidgets.QActionGroup(self)
        # Lock
        self.lock_action = QtWidgets.QAction("lock", lock_mode)
        self.lock_action.setCheckable(True)
        self.lock_action.setChecked(current_mode == self.shot_line.LOCKED)
        self.lock_action.triggered.connect(self._on_lock_button_pressed)
        self.lock_action.setToolTip(
            "Lock/unlock shots\n"
            "(current : LOCKED)"
        )
        self.lock_action.setIcon(resources.get_icon(("icons.flow", "lock")))
        self.addAction(self.lock_action)
        self.lock_b = self.widgetForAction(self.lock_action)

        self.addSeparator()
        # Handles modes
        a = QtWidgets.QAction("<|", handle_modes)
        a.setCheckable(True)
        a.setChecked(current_mode == self.shot_line.SINGLE)
        a.triggered.connect(self._on_edit_mode_single)
        a.setToolTip("Single handles")
        a.setIcon(SINGLE_ICON)
        self.addAction(a)
        self.single_b = self.widgetForAction(a)
        
        a = QtWidgets.QAction("<|>", handle_modes)
        a.setCheckable(True)
        a.setChecked(current_mode == self.shot_line.BOTH)
        a.triggered.connect(self._on_edit_mode_both)
        a.setToolTip("Merged handles \n"
                     "(handles control both end and start of shots)")
        a.setIcon(BOTH_ICON)
        self.addAction(a)
        self.both_b = self.widgetForAction(a)
        
        a = QtWidgets.QAction('<|>+', handle_modes)
        a.setCheckable(True)
        a.setChecked(current_mode == self.shot_line.ALL)
        a.triggered.connect(self._on_edit_mode_all)
        a.setToolTip("Merged handles and beyond \n"
                     "(handles control both end and start of shots, and shots beyond will adjust accordingly)")
        a.setIcon(ALL_ICON)
        self.addAction(a)
        self.all_b = self.widgetForAction(a)

        # Mouse modes
        self.addSeparator()

        a = QtWidgets.QAction('<|>+', mouse_modes)
        a.setCheckable(True)
        a.setChecked(current_mode == self.shot_line.MOVE)
        a.triggered.connect(self._on_mouse_mode_move)
        a.setToolTip("Move mode")
        a.setIcon(MOVE_ICON)
        self.addAction(a)
        self.move_b = self.widgetForAction(a)

        a = QtWidgets.QAction('<|>+', mouse_modes)
        a.setCheckable(True)
        a.setChecked(current_mode == self.shot_line.SELECT)
        a.triggered.connect(self._on_mouse_mode_select)
        a.setToolTip("Select mode")
        a.setIcon(SELECT_ICON)
        self.addAction(a)
        self.select_b = self.widgetForAction(a)

        self.addSeparator()

        # Snap
        a = QtWidgets.QAction("Snap", utils_modes)
        a.setCheckable(True)
        a.setChecked(True)
        a.triggered.connect(self._on_snap_mode)
        a.setIcon(MAGNET_ICON)
        a.setToolTip("Snap")
        self.addAction(a)
        self.snap_b = self.widgetForAction(a)

        self.addSeparator()

        # Add Shot
        a = QtWidgets.QAction("Add Shot", tools)
        a.setIcon(ADD_ICON)
        a.triggered.connect(self._open_add_shot)
        self.addAction(a)

        # Add Multi Shots
        a = QtWidgets.QAction("Add Multiple Shots", tools)
        a.setIcon(MULTI_ADD_ICON)
        a.triggered.connect(self._open_add_multi_shots)
        self.addAction(a)

        # Add Space
        space = QtWidgets.QWidget()
        space.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
        self.addWidget(space)

        self._auto_casting_action = None
        if self._maya:
            self._auto_casting_action = self.addAction('Auto Casting', self._on_auto_casting)

        # Auto arrange shots
        self._auto_arrange_action = self.addAction('Auto Arrange Shots', self._on_auto_arrange_shots)
        self._auto_arrange_action.setEnabled(False)

        # Reload shot view
        a = QtWidgets.QAction('Reload All', handle_modes)
        a.setIcon(UPDATE_ICON)
        self.addAction(a)

    def _on_auto_casting(self):
        button = QtWidgets.QMessageBox.question(
            self, "Confirm",
            "This action is going to rebuild casting of selected shots\nContinue ?",
            QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.Yes
        )
        if button != QtWidgets.QMessageBox.Yes:
            return
        self.layout_panel.auto_casting()

    def _on_lock_button_pressed(self):
        if self.shot_line.edit_mode() is self.shot_line.LOCKED:
            self._on_edit_mode_unlocked()
            self.shot_line.set_edit_mode(self.shot_line.SINGLE)
            self.shot_line.set_mouse_mode(self.shot_line.mouse_mode())
            self._set_down_mouse(self.shot_line.mouse_mode())
            self._set_down_handle(self.shot_line.SINGLE)

        else:
            self._on_edit_mode_locked()
            self._set_up_all_mouses()
            self._set_up_all_handles()
            self.lock_b.setChecked(True)

    def _on_mouse_mode_move(self):
        self._on_edit_mode_unlocked()
        self.shot_line.set_mouse_mode(self.shot_line.MOVE)
        self._set_down_mouse(self.shot_line.MOVE)
        self._set_down_handle(self.shot_line.edit_mode())

    def _on_mouse_mode_select(self):
        self._on_edit_mode_unlocked()
        self.shot_line.set_mouse_mode(self.shot_line.SELECT)
        self._set_down_mouse(self.shot_line.SELECT)
        self._set_down_handle(self.shot_line.edit_mode())

    def _on_edit_mode_locked(self):

        self.shot_line.set_edit_mode(self.shot_line.LOCKED)
        self._auto_arrange_action.setEnabled(False)
        self.lock_action.setIcon(LOCK_ICON)
        self.lock_action.setToolTip("Lock/unlock shots\n"
                                    "(current : LOCKED)")

    def _on_edit_mode_unlocked(self):

        if self.shot_line.edit_mode() == self.shot_line.LOCKED:
            self.shot_line.set_edit_mode(self.shot_line.SINGLE)
            self._auto_arrange_action.setEnabled(True)
            self.lock_action.setIcon(UNLOCK_ICON)
            self.lock_action.setToolTip("Lock/unlock handles\n"
                                        "(current : UNLOCKED)")
            self.move_b.setChecked(True)
            self.single_b.setChecked(True)
            self.lock_b.setChecked(False)

    def _on_snap_mode(self):

        self.shot_line.set_snap_mode(not self.shot_line.snap_mode())
        self.snap_b.setChecked(self.shot_line.snap_mode())

    def _set_down_handle(self, mode):

        if mode == self.shot_line.SINGLE:
            self._set_up_all_handles()
            self.single_b.setChecked(True)
        elif mode == self.shot_line.BOTH:
            self._set_up_all_handles()
            self.both_b.setChecked(True)
        elif mode == self.shot_line.ALL:
            self._set_up_all_handles()
            self.all_b.setChecked(True)

    def _set_down_mouse(self, mode):

        if mode == self.shot_line.SELECT:

            self._set_up_all_mouses()
            self.select_b.setChecked(True)

        elif mode == self.shot_line.MOVE:

            self._set_up_all_mouses()
            self.move_b.setChecked(True)

    def _set_up_all_handles(self):
        for b in (self.single_b, self.both_b, self.all_b):
            b.setChecked(False)

    def _set_up_all_mouses(self):
        for b in (self.select_b, self.move_b):
            b.setChecked(False)

    def _on_edit_mode_single(self):
        self._on_edit_mode_unlocked()
        self.shot_line.set_edit_mode(self.shot_line.SINGLE)
        self._set_down_handle(self.shot_line.SINGLE)
        self._set_down_mouse(self.shot_line.mouse_mode())

    def _on_edit_mode_both(self):
        self._on_edit_mode_unlocked()
        self.shot_line.set_edit_mode(self.shot_line.BOTH)
        self._set_down_handle(self.shot_line.BOTH)
        self._set_down_mouse(self.shot_line.mouse_mode())

    def _on_edit_mode_all(self):
        self._on_edit_mode_unlocked()
        self.shot_line.set_edit_mode(self.shot_line.ALL)
        self._set_down_handle(self.shot_line.ALL)
        self._set_down_mouse(self.shot_line.mouse_mode())

    def _on_refresh(self):
        self.layout_panel.update_casting_tree()
        self.layout_panel.update_shots()
    
    def _on_auto_arrange_shots(self):
        button = QtWidgets.QMessageBox.question(
            self, 'Auto Arrange Shots',
            'This will move every shot so they exactly follow the previous one.\n'
            'THERE IS NO UNDO !!!\n'
            'Confirm ?',
            buttons=QtWidgets.QMessageBox.Ok|QtWidgets.QMessageBox.Cancel
        )
        if button != QtWidgets.QMessageBox.Ok:
            return

        self.layout_panel.auto_arrange_shots()

    def _open_add_shot(self):
        window = AddShot(shot_line=self.shot_line, parent=self.shot_line)
        window.show()

    def _open_add_multi_shots(self):
        window = AddMultiShots(parent=self.shot_line, shot_line=self.shot_line)
        window.show()


class EditShotDialog(QtWidgets.QDialog):

    def __init__(self, parent=None):
        super(EditShotDialog, self).__init__(parent=parent)

        self.main_layout = QtWidgets.QVBoxLayout()
        self.setLayout(self.main_layout)

        self.form_layout = QtWidgets.QFormLayout()
        self.main_layout.addLayout(self.form_layout)

        self.btn_layout = QtWidgets.QHBoxLayout()
        self.main_layout.addLayout(self.btn_layout)

        self.cancel_btn = QtWidgets.QPushButton()
        self.cancel_btn.setIcon(CANCEL_ICON)
        self.cancel_btn.setToolTip("Cancel")
        self.cancel_btn.clicked.connect(self.on_cancel_pressed)

        self.ok_btn = QtWidgets.QPushButton()
        self.ok_btn.setDefault(True)
        self.ok_btn.setIcon(OK_ICON)
        self.ok_btn.setToolTip("Apply")
        self.ok_btn.clicked.connect(self.on_ok_pressed)

        self.btn_layout.addWidget(self.cancel_btn)
        self.btn_layout.addWidget(self.ok_btn)

    def on_ok_pressed(self):
        raise NotImplementedError

    def on_cancel_pressed(self):
        self.close()

    def add_edit_line(self, label_name, default_value=""):
        """
        Adds a label and an edit line next to it
        :param str label_name: label to go with the edit line
        :param str default_value: Default value in the edit line
        :return: the create line edit
        :rtype: QLineEdit
        """
        label = QtWidgets.QLabel(label_name)
        edit_line = QtWidgets.QLineEdit(default_value)

        self.form_layout.addRow(label, edit_line)

        return edit_line

    def add_check_box(self, label, default_value=False):
        label = QtWidgets.QLabel(label)
        check_box = QtWidgets.QCheckBox()
        check_box.setChecked(default_value)

        self.form_layout.addRow(label, check_box)

        return check_box

    def add_label(self, label, default_value=""):
        label = QtWidgets.QLabel(label)
        label_result = QtWidgets.QLabel(default_value)
        self.form_layout.addRow(label, label_result)

        return label_result


class AddMultiShots(EditShotDialog):

    def __init__(self, parent, shot_line):
        from smks_studio.utils import color
        super(AddMultiShots, self).__init__(parent)

        self.setWindowTitle("Add Multiple Shots")
        self.setWindowIcon(MULTI_ADD_ICON)

        int_only_regex = QtCore.QRegExp("^\d*$")
        int_only_validator = QtGui.QRegExpValidator(int_only_regex)

        str_only_regex = QtCore.QRegExp("^\S*$")
        str_only_validator = QtGui.QRegExpValidator(str_only_regex)

        self.shot_line = shot_line
        self.shot_number = self.add_edit_line("Shot Number", "3")
        self.shot_number.setToolTip("Number of shots you want to add")
        self.first_shot = self.add_edit_line("First Shot", "10")
        self.first_shot.setToolTip("Name (number) of the first shot (without prefix or padding)")
        self.shot_length = self.add_edit_line("Shot Length", "100")
        self.shot_length.setToolTip("Number of frames given to shots")
        self.start_frame = self.add_edit_line("Start Frame", "1")
        self.start_frame.setToolTip("Start frame of the first shot")
        self.prefix = self.add_edit_line("Prefix", "SH")
        self.prefix.setToolTip("Prefix added before the shot number")
        self.padding = self.add_edit_line("Padding", "4")
        self.padding.setToolTip("Padding to add to the shot number")
        self.step = self.add_edit_line("Step", "10")
        self.step.setToolTip("Increment added to shot number for each shot")
        self.connect = self.add_check_box("Connect", True)
        self.connect.setToolTip("Connect shots to production tracker")
        self.preview = self.add_label("Preview", "")
        self.preview.setToolTip("Preview of created shots")
        self.preview.setStyleSheet(
            "color: {};".format(
                color.INFO_COLOR
            )
        )

        self.shot_number.setMaxLength(3)

        self.preview.setWordWrap(True)
        self.preview.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Expanding)
        self.compute_preview()

        for edit_line in (
                self.shot_number,
                self.first_shot,
                self.shot_length,
                self.start_frame,
                self.start_frame,
                self.prefix,
                self.padding,
                self.step,
        ):

            edit_line.setValidator(str_only_validator)

        for edit_line in (
            self.shot_number,
            self.first_shot,
            self.shot_length,
            self.start_frame,
            self.padding,
            self.step
        ):

            edit_line.setValidator(int_only_validator)

        for edit_line in (
                self.shot_number,
                self.first_shot,
                self.shot_length,
                self.start_frame,
                self.prefix,
                self.padding,
                self.step
        ):
            edit_line.textChanged.connect(self.compute_preview)

    def compute_preview(self):
        shot_names = self.get_shot_names()
        shot_names = str(shot_names).replace("[", "").replace("]", "").replace("'", "")
        self.preview.setText(shot_names)
        self.adjustSize()

    def get_shot_names(self):
        shot_names = list()
        if not self.shot_number.text():
            return shot_names
        for i in range(int(self.shot_number.text())):
            shot_name = "{}{}".format(
                self.prefix.text(),
                str(i * int(self.step.text()) + int(self.first_shot.text())).zfill(int(self.padding.text()))
            )
            shot_names.append(shot_name)
        return shot_names

    def on_ok_pressed(self):
        from qt_utils.message_box import show_message_box
        existing_shots = set()
        for i in range(int(self.shot_number.text())):
            shot_name = "{}{}".format(
                self.prefix.text(),
                str(i * int(self.step.text()) + int(self.first_shot.text())).zfill(int(self.padding.text()))
            )

            shots = self.shot_line.layout_panel.layout_task.get_shot().shots
            if shots.has_mapped_name(shot_name):
                existing_shots.update([shot_name])

                continue

            first_frame = int(self.start_frame.text()) + i * int(self.shot_length.text())
            last_frame = first_frame + int(self.shot_length.text()) - 1
            connected = self.connect.isChecked()

            add_task = shots.add_task
            add_task.task_name.set(shot_name)
            add_task.connect_to_prod_tracker_action.set(connected)

            try:
                add_task.run("OK")
                self.close()
            except Exception as e:
                raise RuntimeError(e)
            else:
                shot = shots.get_mapped(shot_name)
                shot.montage.first.set(first_frame)
                shot.montage.last.set(last_frame)
                self.shot_line.layout_panel.update_shots()

        if existing_shots:
            show_message_box(
                parent=self,
                text="Those shots already exist and were not created",
                informative_text=str(list(existing_shots)).replace("'", "").replace("[", "").replace("]", "")
            )


class AddShot(EditShotDialog):

    def __init__(self, shot_line, parent=None):
        super(AddShot, self).__init__(parent)

        self.shot_line = shot_line

        self.setWindowTitle("Add Shot")
        self.setWindowIcon(ADD_ICON)
        self.resize(150, 150)

        int_validator = QtGui.QIntValidator()

        self.shot_name_qle = self.add_edit_line("Name", "SH0010")
        self.shot_name_qle.setToolTip("Shot's name")

        self.first_frame_qle = self.add_edit_line("Start", "1")
        self.first_frame_qle.setMaxLength(4)
        self.first_frame_qle.setValidator(int_validator)
        self.first_frame_qle.setToolTip("First frame (included)")

        self.last_frame_qle = self.add_edit_line("End", "100")
        self.last_frame_qle.setMaxLength(4)
        self.last_frame_qle.setValidator(int_validator)
        self.last_frame_qle.setToolTip("Last frame (included)")

        self.connect_check_box = self.add_check_box("Connect", True)
        self.connect_check_box.setToolTip("Connect to prod tracker")

    def on_ok_pressed(self):
        from qt_utils.message_box import show_message_box
        shot_name = self.shot_name_qle.text()
        if not shot_name:
            return

        shots = self.shot_line.layout_panel.layout_task.get_shot().shots
        if shots.has_mapped_name(shot_name):
            show_message_box(
                parent=self,
                text="A shot already exists with the name {}".format(shot_name),
                informative_text="Please choose another name."
            )
            return

        first_frame = int(self.first_frame_qle.text())
        last_frame = int(self.last_frame_qle.text())
        connected = self.connect_check_box.isChecked()

        add_task = shots.add_task
        add_task.task_name.set(shot_name)
        add_task.connect_to_prod_tracker.set(connected)

        try:
            add_task.run("OK")
            self.close()
        except Exception as e:
            raise RuntimeError(e)
        else:
            shot = shots.get_mapped(shot_name)
            shot.montage.first.set(first_frame)
            shot.montage.last.set(last_frame)
            self.shot_line.layout_panel.update_shots()


class ShotSettings(QtWidgets.QDialog):

    def __init__(self, shot, parent=None):
        super(ShotSettings, self).__init__(parent)

        self.shot = shot

        self.setWindowTitle("Shot Settings")
        self.setWindowIcon(COGWHEEL_ICON)
        self.resize(150, 150)

        self.main_layout = QtWidgets.QVBoxLayout()

        self.setLayout(self.main_layout)

        self.shot_lbl_layout = QtWidgets.QHBoxLayout()
        self.main_layout.addLayout(self.shot_lbl_layout)

        self.grid_layout = QtWidgets.QGridLayout()
        self.main_layout.addLayout(self.grid_layout)

        self.btn_layout = QtWidgets.QHBoxLayout()
        self.main_layout.addLayout(self.btn_layout)

        int_validator = QtGui.QIntValidator()

        self.shot_lbl = QtWidgets.QLabel(shot.shot_name)

        self.first_frame_qle = QtWidgets.QLineEdit("{:03d}".format(int(shot.first)))
        self.first_frame_qle.setMaxLength(4)
        self.first_frame_qle.setValidator(int_validator)
        self.first_frame_qle.setToolTip("First frame (included)")

        self.last_frame_qle = QtWidgets.QLineEdit("{:03d}".format(int(shot.last)))
        self.last_frame_qle.setMaxLength(4)
        self.last_frame_qle.setValidator(int_validator)
        self.last_frame_qle.setToolTip("Last frame (included)")

        self.first_frame_lbl = QtWidgets.QLabel("Start")
        self.last_frame_lbl = QtWidgets.QLabel("End")

        self.shot_lbl_layout.addWidget(self.shot_lbl)
        self.grid_layout.addWidget(self.first_frame_lbl, 1, 0)
        self.grid_layout.addWidget(self.first_frame_qle, 1, 1)
        self.grid_layout.addWidget(self.last_frame_lbl, 2, 0)
        self.grid_layout.addWidget(self.last_frame_qle, 2, 1)

        self.cancel_btn = QtWidgets.QPushButton()
        self.cancel_btn.setIcon(CANCEL_ICON)
        self.cancel_btn.setToolTip("Cancel")
        self.cancel_btn.clicked.connect(self._on_cancel_pressed)

        self.ok_btn = QtWidgets.QPushButton()
        self.ok_btn.setIcon(OK_ICON)
        self.ok_btn.setToolTip("Apply")
        self.ok_btn.clicked.connect(self._on_ok_pressed)

        self.btn_layout.addWidget(self.cancel_btn)
        self.btn_layout.addWidget(self.ok_btn)

        self.show()

    def _on_ok_pressed(self):
        first_frame = int(self.first_frame_qle.text())
        last_frame = int(self.last_frame_qle.text())
        frame_number_first = self.shot.set_first(first_frame)
        frame_number_last = self.shot.set_last(last_frame)

        self.shot.apply_edits()

        undo_action = [partial(self.shot.move_first, -frame_number_first),
                       partial(self.shot.move_last, -frame_number_last)]
        self.shot.shot_line.undo_history.append(undo_action)

        self.close()

    def _on_cancel_pressed(self):
        self.close()

    def keyPressEvent(self, event):
        super(ShotSettings, self).keyPressEvent(event)

        if event.key() == QtCore.Qt.Key_Return:
            self._on_ok_pressed()
        elif event.key() == QtCore.Qt.Key_Escape:
            self._on_cancel_pressed()


class EditFrameNumber(QtWidgets.QLineEdit):

    instances = []

    def __init__(self, shot, pos, parent=None):
        super(EditFrameNumber, self).__init__(parent)
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        self.instances.append(self)
        self.shot = shot

        int_validator = QtGui.QIntValidator()

        self.setMaxLength(4)
        self.setValidator(int_validator)
        self.setText("{:03d}".format(int(shot.nb_frames)))
        self.setToolTip("Frame number")
        self.selectAll()
        self.setFocus()
        self.setGeometry(pos[0], pos[1], 30, 30)
        self.show()

    def closeEvent(self, event):
        super(EditFrameNumber, self).closeEvent(event)
        self.instances.remove(self)

    def keyPressEvent(self, event):
        super(EditFrameNumber, self).keyPressEvent(event)
        if event.key() == QtCore.Qt.Key_Return:
            self.apply_edits()
            self.close()

    def apply_edits(self):
        nb_frame = self.text()

        if nb_frame:
            nb_frame = int(nb_frame)

            frame_number = self.shot.set_last(self.shot.first + nb_frame - 1)
            self.shot.apply_edits()
            self.shot.shot_line.undo_history.append([partial(self.shot.move_last, -frame_number)])


class Help(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super(Help, self).__init__(parent)
        self.icon_size = 48
        self.window = QtWidgets.QDialog()
        self.setWindowTitle("Help")
        self.setWindowIcon(HELP_ICON)
        self.resize(150, 150)

        self.layout = QtWidgets.QGridLayout()
        self.setLayout(self.layout)

        lock_str = "Lock or unlock actions on shots, when locked, a shot cant be moved or resized" \
                   "but you can still change casting"
        single_str = "Shot handles are controlled separately"
        both_str = "Shot handles are controlled together when shots are next to each other"
        all_str = "Shot handles are controlled together and the following shots will move too"
        move_str = "You can left click and drag shots to move them"
        select_str = "You can only select shots, but not move them"
        update_str = "Refresh window"
        auto_arrange_str = "Align shots next to each others and remove blank spaces"

        wheel_str = "Zoom"
        alt_wheel_str = "Zoom slowly"
        alt_left_click_str = "Move in time line"
        right_click_str = "Shot options"
        double_click_str = "Edit frame number on shot"

        icon_dict = {
            lock_str: LOCK_PIXMAP,
            single_str: SINGLE_PIXMAP,
            both_str: BOTH_PIXMAP,
            all_str: ALL_PIXMAP,
            move_str: MOVE_PIXMAP,
            select_str: SELECT_PIXMAP,
            update_str: UPDATE_PIXMAP,
            auto_arrange_str: "Auto arrange shots"
        }

        shortcuts_dict = {
            wheel_str: "Mouse wheel",
            alt_wheel_str: "Alt + Mouse wheel",
            alt_left_click_str: "Alt + Left click + Drag",
            right_click_str: "Right click",
            double_click_str: "Double Left Click"

        }
        # Icons
        rows = 0
        for text in icon_dict.keys():
            pix = icon_dict[text]
            if type(pix) == str:
                self._add_label(text=pix, parent=self.layout, pos=(rows, 0))
                self._add_label(text=text, parent=self.layout, pos=(rows, 1))
            else:
                self._add_label(pix=pix, parent=self.layout, size=self.icon_size, pos=(rows, 0))
                self._add_label(text=text, parent=self.layout, pos=(rows, 1))
            rows += 1

        # Separator
        line = QtWidgets.QFrame()

        line.setGeometry(QtCore.QRect(320, 150, 118, 3))
        line.setFrameShape(QtWidgets.QFrame.HLine)
        line.setFrameShadow(QtWidgets.QFrame.Sunken)
        self.layout.addWidget(line, rows, 0, 1, 2)
        rows += 1

        # Shortcuts
        for text in shortcuts_dict.keys():

            self._add_label(parent=self.layout, text=shortcuts_dict[text], pos=(rows, 0))
            self._add_label(parent=self.layout, text=text, pos=(rows, 1))

            rows += 1

        self.show()

    def _add_label(self, parent=None, pix=None, size=20, text="", pos=None):

        lbl = QtWidgets.QLabel()
        if text:
            lbl.setText(text)
        if pix:
            lbl.setPixmap(pix.scaled(size, size, QtCore.Qt.KeepAspectRatio))
        if parent:
            if pos:
                parent.addWidget(lbl, pos[0], pos[1])
            else:
                parent.addWidget(lbl)

class CastingTree(QtWidgets.QTreeWidget):

    def selectionChanged(self, selected, deselected):
        super(CastingTree, self).selectionChanged(selected, deselected)

        try:
            import maya.cmds as cmds
        except ImportError:
            pass
        else:
            from ..utils import list_objects_in_namespace
            selected_contents = []
            for selected in self.selectedItems():
                meshes = []
                for mesh in cmds.ls(cmds.namespaceInfo(selected.text(), ls=True), visible=True):
                    shape = cmds.listRelatives(mesh, shapes=True, fullPath=True)
                    if shape:
                        shape = shape[-1]
                        shape_type = cmds.nodeType(shape) or ''
                        try:
                            if 'mesh' in shape_type:
                                meshes.append(mesh)
                            if 'gpu' in shape_type:
                                meshes.append(mesh)
                                meshes += cmds.listRelatives(mesh, p=True)
                        except RuntimeError:
                            pass
                        else:
                            if len(meshes) > 10:
                                break
                selected_contents += meshes
            cmds.select(list(selected_contents))


class CastingList(QtWidgets.QListWidget):

    def __init__(self, parent=None):
        super(CastingList, self).__init__(parent)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self._item_context_menu_callback = None

    def set_item_context_callback(self, callback):
        self._item_context_menu_callback = callback

    def contextMenuEvent(self, event):
        pos = event.pos()
        item_widget = self.itemAt(pos)
        if item_widget and self._item_context_menu_callback:
            self._item_context_menu_callback(item_widget)

    def selectionChanged(self, selected, deselected):
        super(CastingList, self).selectionChanged(selected, deselected)

        try:
            import maya.cmds as cmds
            len(cmds.fileInfo(query=True))  # handle completion kit
        except (ImportError, TypeError):
            pass
        else:
            from ..utils import list_objects_in_namespace
            selected_contents = []
            for selected in self.selectedItems():
                meshes = []
                for mesh in cmds.ls(cmds.namespaceInfo(selected.text(), ls=True), visible=True):
                    shape = cmds.listRelatives(mesh, shapes=True, fullPath=True)
                    if shape:
                        shape = shape[-1]
                        shape_type = cmds.nodeType(shape) or ''
                        try:
                            if 'mesh' in (cmds.nodeType(shape) or ''):
                                meshes.append(mesh)
                            if 'gpu' in shape_type:
                                meshes.append(mesh)
                                meshes += cmds.listRelatives(mesh, p=True)
                        except RuntimeError:
                            pass
                        else:
                            if len(meshes) > 10:
                                break
                selected_contents += meshes
            cmds.select(list(selected_contents))


class CastingLists(QtWidgets.QWidget):

    def __init__(self, layout_panel):
        super(CastingLists, self).__init__(layout_panel)
        self.setStyleSheet("QWidget {"
                           "    background: rgb(30, 30, 50);"
                           "    color: rgb(255, 255, 224);"
                           "}"
                           
                           "QToolTip {"
                           "   background-color: rgb(255, 255, 255"
                           "   color: rgb(255, 255, 224);"
                           "}"
                           )
        self._items = []
        self._layout_panel = layout_panel

        layout = QtWidgets.QHBoxLayout()
        self.setLayout(layout)
        self._uncasted_list = CastingList()
        self._casted_list = CastingList()
        self._add_button = QtWidgets.QPushButton()
        self._add_button.setToolTip("Add to casting")
        self._add_button.setIcon(ARROW_ICON)
        self._remove_button = QtWidgets.QPushButton()
        self._remove_button.setToolTip("Remove from casting")
        t = QtGui.QTransform()
        t.rotate(180)
        _image = QtGui.QPixmap(ARROW_PIXMAP)
        _transformed_image = _image.transformed(t)
        self._remove_button.setIcon(_transformed_image)

        buttons = QtWidgets.QWidget()
        buttons.setStyleSheet("QAbstractButton {"
                              "     background: rgb(50, 50, 80);"
                              "}"
                              "QAbstractButton::checked {"
                              "     background: rgb(20, 20, 50);"
                              )

        buttons_layout = QtWidgets.QVBoxLayout()
        buttons.setLayout(buttons_layout)

        casted_group = QtWidgets.QGroupBox("Casted")
        casted_group.setLayout(QtWidgets.QVBoxLayout())
        casted_group.layout().addWidget(self._casted_list)

        uncasted_group = QtWidgets.QGroupBox("Uncasted")
        uncasted_group.setLayout(QtWidgets.QVBoxLayout())
        uncasted_group.layout().addWidget(self._uncasted_list)

        buttons_layout.addStretch()
        buttons_layout.addWidget(self._add_button)
        buttons_layout.addWidget(self._remove_button)
        buttons_layout.addStretch()

        layout.addWidget(uncasted_group, 40)
        layout.addWidget(buttons, 10)
        layout.addWidget(casted_group, 40)

        self.configure_widgets()

    def configure_widgets(self):
        for list in (self._uncasted_list, self._casted_list):
            list.setSortingEnabled(True)
            list.setSelectionMode(list.ExtendedSelection)
        self._add_button.clicked.connect(self.cast_selected)
        self._remove_button.clicked.connect(self.uncast_selected)
        # self._uncasted_list.customContextMenuRequested.connect(self._on_casting_tree_context_menu)

    def cast_selected(self):
        casted = dict()
        for selected in self._uncasted_list.selectedItems():
            self._uncasted_list.takeItem(self._uncasted_list.row(selected))
            self._casted_list.addItem(selected)
            casted[selected._namespace] = selected._casting_info
        for shot in self._layout_panel.selected_shots:
            shot.add_casting(casted)
            shot.apply_edits()

    def uncast_selected(self):
        casted = dict()
        for selected in self._casted_list.selectedItems():
            self._casted_list.takeItem(self._casted_list.row(selected))
            self._uncasted_list.addItem(selected)
            casted[selected._namespace] = selected._casting_info
        for shot in self._layout_panel.selected_shots:
            shot.remove_casting(casted)
            shot.apply_edits()

    def apply_filter(self, filter):
        filter = filter.lower()
        if not filter:
            for item in self._items:
                item.setHidden(False)
        else:
            for item in self._items:
                if filter in item.text().lower():
                    item.setHidden(False)
                else:
                    item.setHidden(True)

    def clear(self):
        self._uncasted_list.clear()
        self._casted_list.clear()

    def set_casting(self, casting):
        self._items = []

        for namespace, info in casting.items():
            item = QtWidgets.QListWidgetItem()
            self._uncasted_list.addItem(item)
            item.setText(namespace)
            item._casting_info = info
            item._namespace = namespace
            self._items.append(item)

    def enable(self):
        self._add_button.setEnabled(True)
        self._remove_button.setEnabled(True)

    def disable(self):
        self._add_button.setEnabled(False)
        self._remove_button.setEnabled(False)

    def update_casted(self, casting):
        to_cast = []
        to_uncast = []

        count = self._casted_list.count()
        row = 0
        while row < count:
            item = self._casted_list.item(row)
            if item.text() not in casting:
                item = self._casted_list.takeItem(row)
                count -= 1
                to_uncast.append(item)
            else:
                row += 1

        count = self._uncasted_list.count()
        row = 0
        while row < count:
            item = self._uncasted_list.item(row)
            if item.text() in casting:
                item = self._uncasted_list.takeItem(row)
                count -= 1
                to_cast.append(item)
            else:
                row += 1

        for item in to_cast:
            self._casted_list.addItem(item)
        for item in to_uncast:
            self._uncasted_list.addItem(item)


class LayoutPanel(QtWidgets.QWidget):

    def __init__(self, parent, layout):
        super(LayoutPanel, self).__init__(parent, QtCore.Qt.Window)
        try:
            import maya
            import maya.cmds
        except ImportError:
            self._maya = None
        else:
            self._maya = maya

        self.setStyleSheet("QWidget{"
                           "   color: rgb(255, 255, 224);"
                           "   background: rgb(50, 50, 70);"
                           "}"
                           
                           "QLineEdit{"
                           "   background: rgb(30, 30, 50);"
                           "}"

                           "QAbstractButton {"
                           "   background: rgb(70, 70, 90);"
                           "   border-bottom: none;"
                           "}"
                           )
        self.setWindowIcon(MONTAGE_ICON)
        self.setWindowTitle("Edit Shot")


        self.layout_task = layout
        self._layout_scene = None
        self._casting_info = None
        self.selected_shots = []

        self.undo_shortcut = QtWidgets.QShortcut(QtGui.QKeySequence.Undo, self)
        self.redo_shortcut = QtWidgets.QShortcut(QtGui.QKeySequence.Redo, self)

        self.setLayout(QtWidgets.QVBoxLayout())

        self.title_lb = QtWidgets.QLabel(self)

        self.filter_field = QtWidgets.QLineEdit(self)
        self.filter_field.setPlaceholderText("Filter...")
        self.filter_field.editingFinished.connect(self._filter_casting)
        self.filter_field.setShortcutEnabled(QtGui.QKeySequence.Undo, False)
        self.help_btn = QtWidgets.QPushButton()
        self.help_btn.setIcon(HELP_ICON)
        self.help_btn.clicked.connect(self._open_help)
        self.casting_tree = CastingLists(self)
        self.casting_tree.disable()

        self.shot_line = ShotLine(self)
        self.shot_line.selection_changed.connect(self._on_shot_selection_changed)
        # self.shot_line.selection_changed.connect(self.select_casted_items)

        self.undo_shortcut.activated.connect(self.shot_line.undo)
        self.redo_shortcut.activated.connect(self.shot_line.redo)

        shot_line_ctrls = ShotLineCtrls(self, self.shot_line, self)

        v_layout = self.layout()

        title_layout = QtWidgets.QHBoxLayout()

        v_layout.addLayout(title_layout)

        title_layout.addWidget(self.title_lb, 5)
        title_layout.addWidget(self.help_btn)

        layout = QtWidgets.QVBoxLayout()
        v_layout.addLayout(layout)
        layout.addWidget(self.filter_field, 10)

        layout.addWidget(self.casting_tree, 30)
        layout.addWidget(shot_line_ctrls, 10)
        layout.addWidget(self.shot_line, 20)

        scene_path = self.get_layout_scene()
        if scene_path:
            self.set_title(os.path.basename(scene_path))
        else:
            self.set_title(self.layout_task.name())
        self.update_casting_tree()
        self.update_shots()
        self.resize(720, 500)

    def _open_help(self):
        help = Help(parent=self)
        help.setObjectName("help")

    def closeEvent(self, event):
        global _THE_PANEL
        _THE_PANEL = None
        event.accept()

    def get_layout_scene(self):
        if self._layout_scene is None:
            try:
                self._layout_scene = self.layout_task.get_work_file().path()
            except:
                pass
        return self._layout_scene

    def _filter_casting(self):
        self.apply_filter(self.filter_field.text())

    def apply_filter(self, filter):
        self.casting_tree.apply_filter(filter)

    def set_title(self, text):
        self.title_lb.setText(
            '<font size=+3><b>%s</b></font>' % (text,)
        )

    def update_casting_tree(self):
        self.casting_tree.clear()
        if not self._casting_info:
            self._casting_info = self.layout_task.get_casting_info()

            cam = self.layout_task.root().project().assets.get_default_cam()
            cam_namespace = cam.name()
            cam_oid = cam.oid()

            if cam_namespace + '_id1' not in self._casting_info:
                self._casting_info[cam_namespace] = {
                    'asset_oid': cam_oid, 'ref_id': 1, 'namespace': cam_namespace
                }

        self.casting_tree.set_casting(self._casting_info)

    def update_shots(self):
        self.shot_line.clear()
        self.shot_line.setEnabled(False)
        self._on_get_shots(self.layout_task.get_shots_info(self._casting_info), None)

    def _on_get_shots(self, result, err):
        self.shot_line.setEnabled(True)
        if err:
            self.set_title('Error getting shots: %s' % (err,))
            return
        for shot_infos in result:
            self.shot_line.add_shot(shot_infos)

    def save_shot(self, shot_infos):
        self.layout_task.set_shots_info([shot_infos])

    def _update_casting_display(self, casting):
        self.casting_tree.update_casted(casting)

    def _on_shot_selection_changed(self, selected_shots, clear_casting_selection=True):
        casting = set()

        if selected_shots:
            self.casting_tree.enable()
        else:
            self.casting_tree.disable()
        self.selected_shots = selected_shots

        for shot in selected_shots:
            casting.update(list(shot.casting.keys()))

        if selected_shots and self._maya:
            self._set_current_shot_in_maya(selected_shots[-1])
        self.casting_tree.update_casted(casting)

    def _set_current_shot_in_maya(self, shot):
        if not self._maya:
            return

        if shot.camera:
            model_panel = self._maya.cmds.getPanel(wf=True)
            if self._maya.cmds.getPanel(wf=True) in self._maya.cmds.getPanel(type='modelPanel'):
                self._maya.cmds.modelPanel(model_panel, e=True, camera=shot.camera)
        scene_first = self.layout_task.get_montage().get_scene_range()[0]
        self._maya.cmds.currentTime(int(scene_first + (shot.first + shot.last) / 2))
        self._maya.cmds.playbackOptions(min=scene_first + shot.first - 1, max=scene_first + shot.last - 1)

    def update_casted(self, casting):
        self.casting_tree.update_casted(casting)

    def select_casted_items(self, selected_shots):
        nodes = []
        for shot in selected_shots:
            for namespace, item in shot.casting.items():
                try:
                    ref_node = self._maya.cmds.ls(namespace + 'RN')[0]
                except IndexError:
                    continue
                nodes += self._maya.cmds.ls(self._maya.cmds.referenceQuery(ref_node, nodes=True), transforms=True, l=True)
        self._maya.cmds.select(nodes)

    def add_selected_assets_to_selected_shots(self):
        selected_asset_infos = self._get_selected_assets()
        selected_shots = self.shot_line.selected_shots()
        for shot in selected_shots:
            shot.add_casting(selected_asset_infos)
            shot.apply_edits()

        # update casting view:
        self._on_shot_selection_changed(selected_shots, clear_casting_selection=False)
        self._on_shot_selection_changed(selected_shots, clear_casting_selection=False)

    def remove_selected_assets_from_selected_shots(self):
        selected_asset_infos = self._get_selected_assets()
        selected_shots = self.shot_line.selected_shots()
        for shot in selected_shots:
            shot.remove_casting(selected_asset_infos)
            shot.apply_edits()

        # update casting view:
        self._on_shot_selection_changed(selected_shots, clear_casting_selection=False)

    def auto_arrange_shots(self):
        shots = sorted([(shot.shot_name, shot) for shot in self.shot_line.shots()])
        last_last = None
        undo_action = []
        for _, shot in shots:
            if last_last is None:
                last_last = shot.last
                continue
            new_first = last_last+1
            new_last = new_first+shot.nb_frames-1
            last_last = new_last
            frame_moved_first = shot.set_first(new_first)
            undo_action.append(partial(shot.move_first, -frame_moved_first))
            frame_moved_last = shot.set_last(new_last)
            undo_action.append(partial(shot.move_last, -frame_moved_last))

            shot.apply_edits()

        self.shot_line.undo_history.append(undo_action)

    def _auto_casting_shot(self, shot):
        scene_first = self.layout_task.get_montage().get_scene_range()[0]
        self._maya.cmds.playbackOptions(min=scene_first + shot.first, max=scene_first + shot.last - 1)
        self._maya.cmds.currentTime(scene_first + shot.first)

        select_visible_assets(self._maya, shot)

        objects = self._maya.cmds.ls(["*", "*::*"], sl=True, objectsOnly=True)
        casting = set_assets_to_shot(self.layout_task, shot, objects)
        self._update_casting_display(casting.keys())


    def auto_casting(self):
        shots = sorted([(shot.shot_name, shot) for shot in self.shot_line.shots() if shot.is_selected()])
        if not shots:
            QtWidgets.QMessageBox.critical(self, "Error", "No selected shots !", QtWidgets.QMessageBox.Ok)
        for _, shot in shots:
            self._auto_casting_shot(shot)


def create_panel(layout):
    from . import find_main_window
    mw = find_main_window()
    return LayoutPanel(mw, layout)
