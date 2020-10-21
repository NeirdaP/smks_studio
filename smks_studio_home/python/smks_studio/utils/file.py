IMG_EXTS = ['.tiff', '.tif', '.exr', '.jpeg', '.jpg', '.png']


def is_image(file):
    return any(file.endswith(ext) for ext in IMG_EXTS)