'''

import smks_studio.flow.common.dcc_scripts.maya.layout_gui
reload(smks_studio.flow.common.dcc_scripts.maya.layout_gui)

'''

import os

try:
    from qtpy import QtGui, QtWidgets
    from qtpy import QtCore
except ImportError:
    from PySide import QtGui, QtWidgets
    from PySide import QtCore

_THE_PANEL = None
ICON_FOLDER = "L:/ICONS/"

def visible_assets_in_cameras(shot, maya, camera, frame):
    om = maya.OpenMaya
    mui = maya.OpenMayaUI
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

    shot_name = shot.shot_infos['name']

    items = []
    ## playbackOptions from shot first & last
    cam_shape = cmds.listRelatives(camera, shapes=True)

    min_time = cmds.playbackOptions(query=True, minTime=True)
    max_time = cmds.playbackOptions(query=True, maxTime=True)

    # pas = fraction du range + min & max
    for frame in range(int(min_time), int(max_time), 10):
        cmds.currentTime(frame)
        frustum_objects = maya_utils.list_objects_in_camera_frustum(camera, cam_shape)
        for obj in frustum_objects:
            if obj in items:
                continue

            items.append(obj)

    # om.MGlobal.selectFromScreen(0, 0, activeView.portWidth(), activeView.portHeight(), om.MGlobal.kReplaceList)
    # items = cmds.ls(["*", "*::*"], sl=True, objectsOnly=True, long=True)
    return items


def select_visible_assets(maya, frame, layout, shot):
    if shot.camera:
        camera = shot.camera
    else:
        model_panel = maya.cmds.getPanel(wf=True)
        if maya.cmds.getPanel(wf=True) not in maya.cmds.getPanel(type='modelPanel'):
            raise RuntimeError("Please select a viewer !")
        camera = maya.cmds.modelPanel(model_panel, q=True, camera=True)

    objects = visible_assets_in_cameras(shot, maya, camera, frame)
    maya.cmds.select(objects, replace=True)

    # add_assets_to_shot(layout, shot, objects)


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
        
    def __init__(self, shot_infos, save_callback):
        super(Shot, self).__init__()

        try:
            import maya
            import maya.cmds
        except ImportError:
            self._maya = None
        else:
            self._maya = maya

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
        
        self._default_bg_color = QtGui.QColor('#8888FF')
        self._need_save_bg_color = QtGui.QColor('#FF8888')
        self._saving_bg_color = QtGui.QColor('#FFFF88')
        self.bg_color = self._default_bg_color
        
        self._default_bg_color_hi = QtGui.QColor('#DDDDFF')
        self._need_save_bg_color_hi = QtGui.QColor('#FFDDDD')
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
        self.first = self.shot_infos.get('first')
        self.last = self.shot_infos.get('last')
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
        self._edited_infos['move_first'] = nb_frames
        self.status = self.STATUS.EDITING
        self.update_label()
        self.update_colors()
    
    def set_first(self, first):
        self.move_first(first-self.first)
        
    def edited_last(self):
        return self.last+self._edited_infos.get('move_last', 0)
    
    def move_last(self, nb_frames):
        self._edited_infos['move_last'] = nb_frames
        self.status = self.STATUS.EDITING
        self.update_label()
        self.update_colors()
    
    def set_last(self, last):
        self.move_last(last-self.last)
        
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
        self.label = '%s\n%d->%s\n%s' % (self.shot_name, self.first, self.last, self.nb_frames)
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
        
        if self.rect.right() > 0 :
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
    
    def __init__(self, layout_panel):
        super(ShotLine, self).__init__(layout_panel)
        self.layout_panel = layout_panel

        self._shots = []

        self.frame_width = 1
        
        self._press_pos = None
        self._edited = None
        self._edit_pos = None
        self._panning = False
        self._shot_clipboard = None
        self._time_offset = 0
        
        self.dirty = True
        
        self._edit_mode = self.LOCKED
        
        self.setMouseTracking(True)

        self.setSizePolicy(QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding))
        self.selection_changed = Signal()
        
        try:
            import maya
            import maya.cmds
        except ImportError:
            self._maya = None
        else:
            self._maya = maya
            
        if self._maya is None:
            self._shot_actions = (
                ('Sorry, no actions (Maya Needed)', lambda x:None),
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
            
    def set_edit_mode(self, mode):
        self._edit_mode = mode
        
    def edit_mode(self):
        return self._edit_mode
    
    def clear(self):
        self._shots = []
        self._time_offset = 0
        self.frame_width = 1
        self._press_pos = None
        self._edited = None
        self._edit_pos = None
        self._panning = False
        self._time_offset = 0
        
        self.dirty = True

    def add_shot(self, shot_info):
        self._shots.append(Shot(shot_info, self._save_shot))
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
        rect = QtCore.QRect(
            self._time_offset+self.frame_width*(shot.edited_first()-1), 
            0,
            self.frame_width*shot.edited_nb_frames(),
            self.height(),
        )
        rect.adjust(1,1,-1,-1)
        shot.set_rect(rect)

    def _do_popup(self, shot, pos):
        menu = QtWidgets.QMenu(self)
        for label, callback in self._shot_actions:
            menu.addAction(label, lambda _shot=shot, _cb=callback: _cb(_shot))

        menu.popup(self.mapToGlobal(pos))
        
    def _do_select(self, shot):
        km = QtWidgets.QApplication.keyboardModifiers()
        if km & QtCore.Qt.ControlModifier:
            shot.set_selected(not shot.is_selected())
        elif km & QtCore.Qt.ShiftModifier:
            shot.set_selected(True)
        else:
            for s in self._shots:
                s.set_selected(False)
            if shot is not None:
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
                #print px, shot.rect.x(), shot.rect.width()/handle_fraction
                left = px < shot.rect.x()+shot.rect.width()/handle_fraction 
                right = px > shot.rect.x()+(shot.rect.width()/handle_fraction)*(handle_fraction-1)
                center = not left and not right
                #print left, center, right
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
                return []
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
                return []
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
        return (x-self._time_offset) / self.frame_width
    
    def mousePressEvent(self, event):
        self._press_pos = event.pos()
        if event.button() == QtCore.Qt.LeftButton:
            if event.modifiers() & QtCore.Qt.AltModifier:
                self.unsetCursor()
                self._panning = [self._time_offset or 1, self.frame_width]
            else:
                hit, left, center, right = self.hit(self._press_pos)
                if hit is not None and (left or right or center):
                    self._edit_pos = event.pos()
                    self._edited = self._edit_hit(hit, left, center, right)
                    
        elif event.button() == QtCore.Qt.RightButton and self._edited is None:
            self.unsetCursor()
            shot, left, center, right = self.hit(self._press_pos)
            if shot is not None:
                if not shot.is_selected():# and event.button() != QtCore.Qt.RightButton:
                    self._do_select(shot)
            #self._on_shot_popup(hit, left, center, right, event.pos())
                
    def mouseReleaseEvent(self, event):
        dist = event.pos().x() - self._press_pos.x()
        if self._edited is not None:
            for shot, left, center, right in self._edited:
                if shot.has_edits():
                    if event.button() == QtCore.Qt.LeftButton:
                        shot.apply_edits()
                    else:
                        shot.cancel_edits()
                    self.dirty = True
            self.update()
            
        elif not self._panning and dist < 3:
            shot, left, center, right = self.hit(event.pos())
            if event.button() == QtCore.Qt.RightButton:
                self._do_popup(shot, event.pos())
            else:
                self._do_select(shot)
            
        self._edited = None
        self._edit_pos = None
        self._panning = 0
        return super(ShotLine, self).mouseReleaseEvent(event)
    
    def mouseMoveEvent(self, event):
        self.frame_at(event.pos().x())
        if self._panning:
            fwo = (event.pos().y() - self._press_pos.y())/40.0
            if fwo:
                prev = self.frame_at(event.pos().x())
                self.frame_width = int(min(25, max(1, self._panning[1]+fwo)))
                now = self.frame_at(event.pos().x())
                self._panning[0] += (now-prev)*self.frame_width

            self._time_offset = self._panning[0] + event.pos().x() - self._press_pos.x()
            self.dirty = True
            
        elif self._edited is None:
            # Highlight under mouse:
            if not self.dirty:
                for shot in self._shots:
                    shot.set_highlight(False, False, False, False)
                hit, left, center, right = self.hit(event.pos())
                if hit is not None:
                    for shot, left, center, right in self._edit_hit(hit, left, center, right):
                        shot.set_highlight(True, left, center, right)
                if left or right:
                    self.setCursor(QtCore.Qt.SizeHorCursor)
                else:
                    self.unsetCursor()
                
        else:
            # apply edit
            xo =  event.pos().x() - self._edit_pos.x()
            nb_frames = xo/self.frame_width
            for shot, left, center, right in self._edited:
                if left:
                    shot.move_first(nb_frames)
                    self.update_shot_layout(shot)
                if right:
                    shot.move_last(nb_frames)
                    self.update_shot_layout(shot)
                if center:
                    shot.move_first(nb_frames)
                    shot.move_last(nb_frames)
                    self.update_shot_layout(shot)
            
        self.update()
        return super(ShotLine, self).mouseMoveEvent(event)

    def paintEvent(self, ev):
        if self.dirty:
            self.update_layout()
            
        p = QtGui.QPainter(self)
        
        # Frame 0:
        p.setRenderHint(p.Antialiasing, True)
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(QtGui.QBrush(QtGui.QColor('#901040')))
        p.drawRect(self._time_offset-int(self.frame_width/2), 0, self.frame_width, self.height())
        
        # Shots
        p.setRenderHint(p.Antialiasing, False)
        view_rect = self.rect()
        for shot in self._shots:
            shot.paint(p, view_rect)
        
        # Frame center:
        p.setRenderHint(p.Antialiasing, True)
        aw = int(self.width()/2)
        f = self.frame_at(aw)
        p.setPen(QtCore.Qt.NoPen)
        #p.setBrush(QtGui.QBrush(QtGui.QColor('#109040')))
        p.setBrush(QtCore.Qt.NoBrush)
        p.setPen(QtGui.QPen(QtGui.QColor('#109040')))
        p.drawRect(aw, 0, self.frame_width, self.height())
        p.drawText(aw, int(self.height()/2), ' %i' % (f,))
        
    def _set_playback_range(self, shot):
        scene_first = self.layout_panel.layout_task.get_montage().get_scene_range()[0]
        self._maya.cmds.playbackOptions(min=scene_first+shot.first, max=scene_first+shot.last)
        self._maya.cmds.currentTime(scene_first+shot.first)

    def _select_visible_assets(self, shot):
        scene_first = self.layout_panel.layout_task.get_montage().get_scene_range()[0]
        self._set_playback_range(shot)
        select_visible_assets(self._maya, (scene_first*2+shot.first+shot.last)/2, self.layout_panel.layout_task, shot)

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


class ShotLineCtrls(QtWidgets.QToolBar):
    
    def __init__(self, parent, shot_line, layout_panel):
        super(ShotLineCtrls, self).__init__(parent)
        self.shot_line = shot_line
        self.layout_panel = layout_panel
        
        current_mode = self.shot_line.edit_mode()
        modes = QtWidgets.QActionGroup(self)
        self.lock_action = QtWidgets.QAction('lock', modes)
        self.lock_action.setCheckable(True)
        self.lock_action.setChecked(current_mode==self.shot_line.LOCKED)
        self.lock_action.triggered.connect(self._on_lock_button_pressed)
        self.lock_action.setToolTip("lock/unlock handles\n"
                     "(current : LOCKED)")
        self.lock_action.setIcon(QtGui.QIcon("{}lock.png".format(ICON_FOLDER)))
        self.addAction(self.lock_action)
        
        a = QtWidgets.QAction('<|', modes)
        a.setCheckable(True)
        a.setChecked(current_mode==self.shot_line.SINGLE)
        a.triggered.connect(self._on_edit_mode_single)
        a.setToolTip("enable single handles")
        a.setIcon(QtGui.QIcon("{}arrow_bracket.png".format(ICON_FOLDER)))
        self.addAction(a)
        
        a = QtWidgets.QAction('<|>', modes)
        a.setCheckable(True)
        a.setChecked(current_mode==self.shot_line.BOTH)
        a.triggered.connect(self._on_edit_mode_both)
        a.setToolTip("enable merged handles \n"
                     "(handles control both end and start of shots)")
        a.setIcon(QtGui.QIcon("{}arrow_brackets_bar.png".format(ICON_FOLDER)))
        self.addAction(a)
        
        a = QtWidgets.QAction('<|>+', modes)
        a.setCheckable(True)
        a.setChecked(current_mode==self.shot_line.ALL)
        a.triggered.connect(self._on_edit_mode_all)
        a.setToolTip("enable merged handles and beyond \n"
                     "(handles control both end and start of shots, and shots beyond will adjust accordingly)")
        a.setIcon(QtGui.QIcon("{}double_arrow_brackets_bar.png".format(ICON_FOLDER)))
        self.addAction(a)

        space = QtWidgets.QWidget()
        space.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
        self.addWidget(space)
        
        self._auto_arrange_action = self.addAction('Auto Arrange Shots', self._on_auto_arrange_shots)
        self._auto_arrange_action.setEnabled(False)

        a = QtWidgets.QAction('Reload All', modes)
        a.setIcon(QtGui.QIcon("{}update.png".format(ICON_FOLDER)))
        self.addAction(a)

    def _on_lock_button_pressed(self):

        if self.shot_line.edit_mode() is self.shot_line.LOCKED:
            self._on_edit_mode_unlocked()
            self.shot_line.set_edit_mode(self.shot_line.SINGLE)
        else:
            self._on_edit_mode_locked()

    def _on_edit_mode_locked(self):

        self.shot_line.set_edit_mode(self.shot_line.LOCKED)
        self._auto_arrange_action.setEnabled(False)
        self.lock_action.setIcon(QtGui.QIcon("{}lock.png".format(ICON_FOLDER)))
        self.lock_action.setToolTip("lock/unlock handles\n"
                                    "(current : LOCKED)")

    def _on_edit_mode_unlocked(self):

        self._auto_arrange_action.setEnabled(True)
        self.lock_action.setIcon(QtGui.QIcon("{}unlock.png".format(ICON_FOLDER)))
        self.lock_action.setToolTip("lock/unlock handles\n"
                                    "(current : UNLOCKED)")

    def _on_edit_mode_single(self):

        self.shot_line.set_edit_mode(self.shot_line.SINGLE)
        self._on_edit_mode_unlocked()

    def _on_edit_mode_both(self):
        self.shot_line.set_edit_mode(self.shot_line.BOTH)
        self._on_edit_mode_unlocked()

    def _on_edit_mode_all(self):
        self.shot_line.set_edit_mode(self.shot_line.ALL)
        self._on_edit_mode_unlocked()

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

        self._items = []
        self._layout_panel = layout_panel

        layout = QtWidgets.QHBoxLayout()
        self.setLayout(layout)
        self._uncasted_list = CastingList()
        self._casted_list = CastingList()
        self._add_button = QtWidgets.QPushButton()
        self._add_button.setToolTip("Add to casting")
        self._add_button.setIcon(QtGui.QIcon("{}arrow.png".format(ICON_FOLDER)))
        self._remove_button = QtWidgets.QPushButton()
        self._remove_button.setToolTip("Remove from casting")
        t = QtGui.QTransform()
        t.rotate(180)
        _image = QtGui.QPixmap("{}arrow.png".format(ICON_FOLDER))
        _transformed_image = _image.transformed(t)
        self._remove_button.setIcon(_transformed_image)

        buttons = QtWidgets.QWidget()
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
            bank, asset_type, name, index, namespace, for_anim = info
            item = QtWidgets.QListWidgetItem()
            self._uncasted_list.addItem(item)
            item.setText(namespace)
            item._casting_info = [bank, asset_type, name, index, namespace, for_anim]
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

        self.layout_task = layout
        self._layout_scene = None
        self._casting_info = None
        self.selected_shots = []

        self.setLayout(QtWidgets.QVBoxLayout())
        
        self.title_lb = QtWidgets.QLabel(self)

        self.filter_field = QtWidgets.QLineEdit(self)
        self.filter_field.setPlaceholderText("Filter...")
        self.filter_field.editingFinished.connect(self._filter_casting)

        self.casting_tree = CastingLists(self)
        self.casting_tree.disable()

        self.shot_line = ShotLine(self)
        self.shot_line.selection_changed.connect(self._on_shot_selection_changed)
        # self.shot_line.selection_changed.connect(self.select_casted_items)
        shot_line_ctrls = ShotLineCtrls(self, self.shot_line, self)
        
        layout = self.layout()
        layout.addWidget(self.title_lb, 5)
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
        self._maya.cmds.playbackOptions(min=scene_first + shot.first, max=scene_first + shot.last)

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
            
    def remove_selected_assets_from_selected_shots(self):
        selected_asset_infos = self._get_selected_assets()
        selected_shots = self.shot_line.selected_shots()
        for shot in selected_shots:
            shot.remove_casting(selected_asset_infos)
            shot.apply_edits()
        
        # update casting view:
        self._on_shot_selection_changed(selected_shots, clear_casting_selection=False)
    
    def auto_arrange_shots(self):
        shots = sorted([ (shot.shot_name, shot) for shot in self.shot_line.shots() ])
        last_last = None
        for _, shot in shots:
            if last_last is None:
                last_last = shot.last
                continue
            new_first = last_last+1
            new_last = new_first+shot.nb_frames
            last_last = new_last
            shot.set_first(new_first)
            shot.set_last(new_last)
            shot.apply_edits()


def create_panel(layout):
    from . import find_main_window
    mw = find_main_window()
    return LayoutPanel(mw, layout)
