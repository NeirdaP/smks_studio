def main(session, MClientAPI, MTemplateAPI):
    import sys
    import json

    if not session:
        sys.stdout.write(json.dumps([False, "Connection failed !"]))
    else:
        sys.stdout.write(json.dumps([True, "Connection Successful !"]))
