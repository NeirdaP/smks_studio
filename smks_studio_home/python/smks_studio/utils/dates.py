
import datetime

DAY_IN_SECONDS = 60.0*60*24


def friendly_day_delta(ts1, ts2):
    dt1 = datetime.datetime.fromtimestamp(ts1)
    dt2 = datetime.datetime.fromtimestamp(ts2)
    
    td = dt2-dt1
    days = td.days
    half_days = 0
    if td.seconds:
        half_days = round((td.seconds/DAY_IN_SECONDS)*2)/2
    
    return days + half_days