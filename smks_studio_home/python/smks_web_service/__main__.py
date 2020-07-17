"""
Smks Web Service Main Application
"""

from __future__ import print_function


if __name__ == '__main__':
    import sys

    from .session import SmksWebService

    SmksWebService(sys.argv[1:]).start()
