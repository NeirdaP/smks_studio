def main(session, MClientAPI, MTemplateAPI):
    import sys
    import json

    pools = MClientAPI.MPools()
    err = MClientAPI.GetPools(session, pools)

    if err.getErrorCode() != 0:
        raise RuntimeError(err.getDescription())
    else:
        sys.stdout.write(json.dumps([pool.getName() for pool in pools.getPools()]))
