'''



'''

from ..value_editors.python_value import PythonValueEditor, QtWidgets, QtCore, QtGui

class ColorPicker(PythonValueEditor):
    '''
    Accepts values like: (float, float, float)
    ''' 
    _SHOW_ALPHA = False
    
    def _after_set(self):
        
        options = QtWidgets.QColorDialog.DontUseNativeDialog
        if self._SHOW_ALPHA:
            options = QtWidgets.QColorDialog.ShowAlphaChannel
        
        initial = self._to_qcolor(self._value)
        if 1:
            dialog = QtWidgets.QColorDialog(self.parentWidget())
            dialog.setCurrentColor(initial)
            dialog.setOptions(options)
            extra_lo = QtWidgets.QHBoxLayout()
            picker = ScreenColorPicker(dialog)
            extra_lo.addWidget(picker)
            hexcol = HexColorLineEdit(dialog, initial)
            extra_lo.addWidget(hexcol)
            dialog.layout().addLayout(extra_lo)
            dialog.exec_()
            color = dialog.currentColor()
        else:
            color = QtWidgets.QColorDialog.getColor(
                initial, self.parentWidget(), 'Select Color', options
            )
        if color is None or not color.isValid():
            return
        
        self._set_value(self._from_qcolor(color))

    def _to_qcolor(self, value):
        '''
        Returns a QColor corresponding to the given value.
        '''
        if value is None:
            return QtGui.QColor()
        try:
            ret = QtGui.QColor(*value)
        except TypeError:
            ret = QtGui.QColor()
        return ret
    
    def _from_qcolor(self, color):
        '''
        Returns the value the editor would set when choosing this color.
        '''
        ret = color.getRgbF()
        if self._SHOW_ALPHA:
            ret += (color.alphaF(),)
        return ret

class AColorPicker(ColorPicker):
    '''
    Accepts values like: ((float, float, float), float)
    ''' 
    _SHOW_ALPHA = True


class ScreenColorPicker(QtWidgets.QToolButton):
    
    def __init__(self, dialog):
        super(ScreenColorPicker, self).__init__(dialog)
        self.setText('Pick...')
        self._dialog = dialog
        self._picking = False
        self.clicked.connect(self.on_click)
    
    def start_pick(self):
        self.setText('<Picking>')
        self._picking = True
        self.grabMouse(QtCore.Qt.CrossCursor)
        self.grabKeyboard()
        self.setMouseTracking(True)

    def stop_pick(self):
        self.setText('Pick...')
        self._picking = False
        self.releaseMouse()
        self.releaseKeyboard()
        self.setMouseTracking(False)

    def on_click(self):
        self.start_pick()

    def get_screen_color(self, point):
        try:
            desktop = QtWidgets.QApplication.desktop()
            screen_pix = QtWidgets.QPixmap.grabWindow(
                desktop.winId(), point.x(), point.y(), 1, 1
            )        
            return QtGui.QColor(screen_pix.toImage().pixel(0,0))
        except:
            import traceback
            traceback.print_exc()
            return QtGui.QColor()
        
    def mouseReleaseEvent(self, e):
        if self._picking:
            self._dialog.setCurrentColor(self.get_screen_color(e.globalPos()))
            self.stop_pick()
        super(ScreenColorPicker, self).mouseReleaseEvent(e)    
    
    def keyPressEvent(self, e):
        if self._picking:
            if e.key() == QtCore.Qt.Key_Escape:
                self.stop_pick()
            elif e.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
                self._dialog.setCurrentColor(self.get_screen_color(e.globalPos()))
                self.stop_pick()
            e.accept()
            return
        super(ScreenColorPicker, self).keyPressEvent(e)    
        
class HexColorLineEdit(QtWidgets.QLineEdit):
    
    def __init__(self, dialog, color):
        super(HexColorLineEdit, self).__init__(dialog)
        self._sync = True
        self._dialog = dialog
        self._dialog.currentColorChanged.connect(self.on_dialog_color_change)
        self.textEdited.connect(self.on_edit)
        self.set_color(color)

    def set_color(self, color):
        self.setText(color.name())
        
    def on_dialog_color_change(self, color):
        if self._sync:
            self.set_color(color)
        
    def on_edit(self):
        self._sync = False
        color = QtGui.QColor()
        text = self.text().strip()
        if not text.startswith('#') or len(text) == 7:
            color.setNamedColor(self.text())
            if color.isValid():
                self._dialog.setCurrentColor(color)
        self._sync = True
        
#class HueSatPicker(QtWidgets.QFrame):
#    
#    def __init__(self, parent):
#        super(HueSatPicker, self).__init__(parent)
#        
#        self._v = None
#
#        self._minS = 0
#        self._maxS = 255
#        self._minH = 0
#        self._maxH = 359
#        self._v = 200
#        self._pt = QtCore.QPoint(0, 0)
#        
#        self._px = QtWidgets.QPixmap()
#        self._pxs = QtCore.QSize()
#        self._color = QtGui.QColor()
#        
#        self._buildPixmap()
#        self.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
#        
#    def hueFromX(self, x):
#        return self._maxH-x*(self._maxH-self._minH)/self.contentsRect().width()
#
#    def satFromY(self, y):
#        return self._maxS-y*(self._maxS-self._minS)/self.contentsRect().height()
#
#    def satToY(self, s):
#        ys = self.contentsRect().height()*1.0/(self._maxS-self._minS)
#        dist = s*ys;
#        return int(self.contentsRect().height() - dist)
#
#    def hueToX(self, h):
#        xs = self.contentsRect().width()*1.0/(self._maxH-self._minH) # pixels per hue
#        dist = h*xs;
#        return int(self.contentsRect().width()-dist)
#
#    def setValue(self, v):
#        if self._v == v or (v<0 or v>255):
#            return 
#        self._v = v
#        #emit valueChanged(v)
#        self._pxs = QtCore.QSize()
#        self._buildPixmap()
#        self.update()
#    
#    def sizeHint(self):
#        return QtCore.QSize(
#            (self._maxH-self._minH)+2*self.frameWidth(),
#            (self._maxS-self._minS)+2*self.frameWidth(),
#        )
#    
#    def minimumSizeHint(self):
#        return QtCore.QSize(
#            min((self._maxH-self._minH)/4, 40)+2*self.frameWidth(),
#            min((self._maxS-self._minS)/4, 40)+2*self.frameWidth()
#        )
#    
#
#    def _buildPixmap(self):
#        cy = self.contentsRect().height()
#        cx = self.contentsRect().width()
#        img = QtGui.QImage(cx, cy, QtGui.QImage.Format_RGB32)
#        for y in range(cy):
#            for x in range(cx):
#                c = QtGui.QColor()
#                c.setHsv(self.hueFromX(x), self.satFromY(y), self._v)
#                img.setPixel(x, y, c.rgb())
#        self._px = QtGui.QPixmap.fromImage(img)
#        self._pxs = self._px.size()
#    
#    def paintEvent(self, e):
#        p = QtGui.QPainter(self)
#        self.drawFrame(p)
#        rct = self.contentsRect()
#        opt = QtGui.QStyleOptionFrame()
#        opt.initFrom(self)
#        if (opt.state & QtGui.QStyle.State_Enabled):
#            p.drawPixmap(rct.topLeft(), self._px)
#            self.drawCrosshair(p, self._pt)
#        else:
#            i = QtGui.QIcon(self._px)
#            i.paint(p, rct, 0, QtGui.QIcon.Disabled)
#        
#    def drawCrosshair(self, p, pt):
#        QPoint = QtCore.QPoint
#        p.save()
#        p.setPen(QtCore.Qt.black)
#        p.drawLine(pt-QPoint(0, -3), pt-QPoint(0, -1))
#        p.drawLine(pt-QPoint(0, 1), pt-QPoint(0, 3))
#        p.drawLine(pt-QPoint(-3, 0), pt-QPoint(-1, 0))
#        p.drawLine(pt-QPoint(1, 0), pt-QPoint(3, 0))
#        p.restore()
#
#    def mousePressEvent(self, me):
#        if (me.button() == QtCore.Qt.LeftButton):
#            pt = me.pos()
#            h = self.hueFromX(pt.x()-self.contentsRect().x())
#            s = self.satFromY(pt.y()-self.contentsRect().y())
#            if h<0 or s<0 or h>359 or s>255:
#                return
#            #emit colorPicked(QColor::fromHsv(h, s, d->m_v));
#            self._pt = pt
#            self.update()
#        else:
#            super(HueSatPicker, self).mousePressEvent(me)
#
#    def mouseMoveEvent(self, me):
#        if (me.buttons() & QtCore.Qt.LeftButton):
#            pt = me.pos()
#            if not self.contentsRect().contains(pt):
#                return
#            h = self.hueFromX(pt.x()-self.contentsRect().x())
#            s = self.satFromY(pt.y()-self.contentsRect().y())
#            if h<0 or s<0 or h>359 or s>255:
#                return
#            #emit colorPicked(QColor::fromHsv(h, s, d->m_v));
#            self._pt = pt
#            self.update()
#        else:
#            super(HueSatPicker, self).mouseMoveEvent(me)
#
#    def setMinimumSat(self, v):
#        self.setSatRange(v, max(self._maxS, v))
#
#    def setMinimumHue(self, h):
#        self.setHueRange(h, max(self._maxH, h))
#
#    def setMaximumSat(self, v):
#        self.setSatRange(min(self._minS, v), v)
#
#    def setMaximumHue(self, h):
#        self.setHueRange(min(self._minH, h), h)
#
#    def setHueRange(self, mi, ma):
#        if mi<0 or ma<0 or mi>359 or ma>359 or mi>ma:
#            return
#        maC = self._maxH != ma
#        miC = self._minH != mi
#        self._maxH = ma
#        self._minH = mi
#        if maC:
#            pass #emit maximumHueChanged(ma);
#        if miC:
#            pass #emit minimumHueChanged(mi);
#        if miC or maC:
#            pass #emit hueRangeChanged(mi, ma);
#        else:
#            return
#    
#        self.updateGeometry()
#        self._buildPixmap()
#        self.update()
#
#
#    def setSatRange(self, mi, ma):
#        if mi<0 or ma<0 or mi>255 or ma>255 or mi>ma:
#            return
#        maC = self._maxS != ma
#        miC = self._minS != mi
#        self._maxS = ma
#        self.m_minS = mi
#        if maC:
#            pass #emit maximumSatChanged(ma);
#        if miC:
#            pass #emit minimumSatChanged(mi);
#        if miC or maC:
#            pass #emit satRangeChanged(mi, ma);
#        else:
#            return
#
#        self.updateGeometry()
#        self._buildPixmap()
#        self.update()
#
#    def setColor(self, c):
#        if self._color == c:
#            return
#        h, s, v, a = c.getHsv()
#        if self._v != v:
#            self.setValue(v)
#        Hspan = self._maxH-self._minH
#        Sspan = self._maxS-self._minS
#        if s < self._minS or s > self._maxS:
#            ss = max(0, s-Sspan/2)
#            self.setSatRange(ss, ss+Sspan)
#
#        if h < self._minH or h > self._maxH:
#            hh = max(0, h-Hspan/2)
#            self.setHueRange(hh, hh+Hspan)
#
#        self._pt = QtCore.QPoint(self.hueToX(h), self.satToY(s))
#        self._color = c
#        #emit colorPicked(c);
#        self.update();
#    
#    def resizeEvent(self, re):
#        super(HueSatPicker, self).resizeEvent(re)
#        self._buildPixmap()
#        self.update()
#    
#    def color(self):
#        return self._color
#    
#    
#    def minimumSat(self):
#        return self._minS
#    
#    def maximumSat(self):
#        return self._maxS
#    
#    def minimumHue(self):
#        return self._minH
#    
#    def maximumHue(self):
#        return self._maxH
#    
#    def value(self):
#        return self._v

