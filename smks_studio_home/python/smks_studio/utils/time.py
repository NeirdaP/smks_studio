
import datetime

DAY_IN_SECONDS = 60.0*60*24


def frames_to_timecode(frames, frame_rate, milliseconds=True):
    frames = int(frames)
    frame_rate = int(frame_rate)
    seconds = int(frames / frame_rate)

    if milliseconds:
        m_secs = int(((float(frames) / float(frame_rate)) - seconds) * 100)
    else:
        m_secs = frames % frame_rate

    hours = int(seconds / 3600)
    seconds = seconds % 3600

    minutes = int(seconds / 60)
    seconds = seconds % 60

    return hours, minutes, seconds, m_secs


def str_timecode(timecode):
    return "%02d:%02d:%02d.%02d" % timecode


def friendly_day_delta(ts1, ts2):
    dt1 = datetime.datetime.fromtimestamp(ts1)
    dt2 = datetime.datetime.fromtimestamp(ts2)
    
    td = dt2-dt1
    days = td.days
    half_days = 0
    if td.seconds:
        half_days = round((td.seconds/DAY_IN_SECONDS)*2)/2
    
    return days + half_days