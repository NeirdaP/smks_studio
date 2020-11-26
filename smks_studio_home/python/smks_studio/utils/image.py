import os
from PIL import Image
# def is_image(filename):
#     return filename[-3:].lower() in ["png", "jpg", "jpeg", "bmp", "tif"]  # A voir avec Steeve pour les extensions.

# use is_image from the corresponding module
from smks_studio.utils.file import is_image


def default_progress_visitor(message, progress):
    print(message, "%s%%" % (progress*100))


def resize_images_from_folder(source_path, destination_path, new_resolution, progress_vistor=None):
    """
    :param source_path: folder which contains images to resize
    :param destination_path: destination folder
    :param new_resolution: destination resolution
    :type new_resolution: int
    """

    if not progress_vistor:
        progress_vistor = default_progress_visitor

    # Creation des dossiers destinations
    if not os.path.exists(destination_path):
        try:
            os.makedirs(destination_path)
        except Exception as e:  # get Exception or OSError
            raise

    # -------------------------------------------------------------------------------------------------------------------------------------#
    elements = os.listdir(source_path)
    files_count = float(len(elements))
    for i, src_file in enumerate(elements):
        full_path = os.path.join(source_path, src_file)
        if is_image(full_path):
            img = Image.open(full_path)
            dst_file = os.path.join(destination_path, src_file)
            img.resize((new_resolution, new_resolution)).save(dst_file)
            progress_vistor("Resize %s into %sx%s -> %s" % (src_file, new_resolution, new_resolution, dst_file),
                            float(i)/files_count)


# use this condition for your tests otherwise it will be executed when the module is imported
if __name__ == '__main__':
    source_path = "E:\system\profiles\mboukhedouma\Desktop\hi"
    destination_path = "E:\system\profiles\mboukhedouma\Desktop\BassDef"
    # list = [512, 1024, 2048, 4096]
    resolutions = [512, 1024, 2048, 4096]
    # do not use "list" as variable name since it's a native type of python
    for new_resolution in resolutions:
        resize_images_from_folder(source_path, destination_path, new_resolution)
