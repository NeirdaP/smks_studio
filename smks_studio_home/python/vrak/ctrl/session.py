
raise Exception('OBSOLETE MODULE '+__name__)


_SESSION = None

def get_session():
    global _SESSION
    return _SESSION

def set_session(session):
    global _SESSION
    _SESSION = session