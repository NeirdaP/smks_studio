"""
Smks Web Service Main Application
"""

from __future__ import print_function


if __name__ == '__main__':
    import sys
    # import gazu
    import threading

    from .session import SmksWebService

    # gazu.client.set_host("http://192.168.1.127/api")
    # gazu.log_in("admin@example.com", "mysecretpassword")
    #
    # gazu.set_event_host("http://192.168.1.127/socket.io")
    #
    #
    # def my_callback(data):
    #     print("Asset created %s" % data["asset_id"])
    #
    #
    # event_client = gazu.events.init()
    # print('\n'.join(("%s: %s" % (event['name'], event) for event in gazu.client.get("data/events/last?page_size=100"))))
    #
    # gazu.events.add_listener(event_client, "asset:new", my_callback)

    # event_watcher = threading.Thread(target=gazu.events.run_client, args=(event_client,))

    SmksWebService(sys.argv[1:]).start()
