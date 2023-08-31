from contextlib import contextmanager


@contextmanager
def block_method_signals(qt_object):
    """
    Block any Qt signals.
    Should be implemented using the 'with' statement.
    """
    qt_object.blockSignals(True)
    yield
    qt_object.blockSignals(False)
