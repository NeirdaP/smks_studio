IMG_EXTS = ['.tiff', '.tif', '.exr', '.jpeg', '.jpg', '.png', '.tx']


def is_image(file):
    return any(file[-6:].lower().endswith(ext) for ext in IMG_EXTS)
