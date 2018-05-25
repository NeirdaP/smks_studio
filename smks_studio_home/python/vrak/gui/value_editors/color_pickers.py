'''



'''

from ...entities.value_types import Color, AColor

from slop.gui.widgets.value_editors.color_picker import ColorPicker as _ColorPicker, QtGui

class ColorPicker(_ColorPicker):
    '''
    Accepts vrak.entities.value_types.Color values only.
    '''
    
    _SHOW_ALPHA = False

    def _from_qcolor(self, color):
        '''
        Returns the value the editor would set when choosing this color.
        '''
        r, g, b, a = color.getRgbF()
        return Color(r, g, b)
    
    def _to_qcolor(self, value):
        '''
        Returns a QColor corresponding to the given value.
        '''
        qcolor = QtGui.QColor()
        qcolor.setRgbF(*value._args)
        return qcolor

class AColorPicker(_ColorPicker):
    '''
    Accepts vrak.entities.value_types.AColor values only.
    '''
    
    _SHOW_ALPHA = True

    def _from_qcolor(self, color):
        '''
        Returns the value the editor would set when choosing this color.
        '''
        r, g, b, a = color.getRgbF()
        return AColor(r, g, b, a)
    
    def _to_qcolor(self, value):
        '''
        Returns a QColor corresponding to the given value.
        '''
        rgba = value._args
        qcolor = QtGui.QColor()
        qcolor.setRgbF(*rgba)
        return qcolor
        
