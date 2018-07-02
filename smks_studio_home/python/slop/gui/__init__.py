'''

    slop.gui - GUI for slop app
    
    We could talk about this sub-packages for ages...
    
    The most important things to note are:
        
        * Qt *
        We never import PyQt4 or PySide directly. We use:
            from slop.gui.qt import QtCore, QtGui
        
        If available, PyQt4 will be used instead of PySide.
        This is sad but since PyQt4 sucks way more than PySide, we have more chances to see PySide 
        works on PyQt4 code than the other way. So the primary package is PyQt4
        
        * standalone *
        This is where you run a slop GUI:
            slop.gui.standalone.main(title='MySlopApp', argv=sys.argv)
        or in command line:
            python -m slop.gui.standalone
        (don't forget to set the SLOP_PLUGIN_PATH env var to locate your plugins)
        
        Run it and play with it, it should be (kind of) straightforward...
        
        * embedded *
        This is where you embed slop into your own gui (or Maya's or Nuke's...)
            show(title='SLOP', parent=None, argv=[]): 
        
        (don't forget to set the SLOP_PLUGIN_PATH env var to locate your plugins)
        
'''