IMG_EXTS = ['.tiff', '.tif', '.exr', '.jpeg', '.jpg', '.png', '.tx']
VID_EXTS = ['.mp4', '.avi', '.mov', '.mkv', '.webm']


def is_image(file):
    return any(file[-6:].lower().endswith(ext) for ext in IMG_EXTS)


def is_video(file):
    return any(file[-6:].lower().endswith(ext) for ext in VID_EXTS)
