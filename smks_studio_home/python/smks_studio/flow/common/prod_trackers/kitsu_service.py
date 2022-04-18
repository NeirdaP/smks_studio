"""
Module to launch a kitsu service that will update smks studio infos
"""
import gazu

def listen_events(self):
    from threading import Lock

    s_print_lock = Lock()

    def s_print(*a, **b):
        """Thread safe print function"""
        with s_print_lock:
            print(*a, **b)

    gazu.set_event_host("{}/api".format(self.kitsu_url.get()))

    def my_callback(data):
        last_event = gazu.client.get("data/events/last?page_size=1")[0]
        s_print("POUET")
        s_print(last_event)
        task_id = last_event["data"]["task_id"]
        s_print(task_id)
        task = gazu.task.get_task(task_id)
        task_status = self.get_task_status(task)
        for i in task.items():
            s_print(i)
        s_print(task_status)

    event_client = gazu.events.init()
    gazu.events.add_listener(event_client, "task:status-changed", my_callback)
    gazu.events.run_client(event_client)