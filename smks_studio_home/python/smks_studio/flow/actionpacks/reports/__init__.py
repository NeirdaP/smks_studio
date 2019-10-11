

USE_INGRID = True
try:
    import kabaret.ingrid.flow_objects
except ImportError:
    USE_INGRID = False
