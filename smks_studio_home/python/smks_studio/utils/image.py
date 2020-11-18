import os
from PIL import Image
# def is_image(filename):
#     return filename[-3:].lower() in ["png", "jpg", "jpeg", "bmp", "tif"]  # A voir avec Steeve pour les extensions.

# use is_image from the corresponding module
from smks_studio.utils.file import is_image


def resize_images_from_folder(source_path, destination_path, new_resolution):
    """
    :param source_path: folder which contains images to resize
    :param destination_path: destination folder
    :param new_resolution: destination resolution
    :type new_resolution: int
    """
    # new_dest = destination_path  # Chemin du Dossier Destination
    # new_dest_512 = destination_path + '\LD'  # 512px
    # new_dest_2048 = destination_path + '\MD'  # 2048px
    # new_dest_4096 = destination_path + '\HD'  # 4096px

    # Use directly destination path

    # Creation des dossiers destinations
    if not os.path.exists(destination_path):
        # try/except only the code which can raise an exception
        try:
            os.makedirs(destination_path)
        except Exception as e:  # get Exception or OSError
            # print('Error when creating destination path %s: %s' % (destination_path, e))
            # write the message in english
            # We don't need to catch this exception normally, the exception raised by os.makedirs is already clear
            raise

    # -------------------------------------------------------------------------------------------------------------------------------------#

    for src_file in os.listdir(source_path):
        full_path = os.path.join(source_path, src_file)
        # RESIZE DES IMAGES
        if is_image(full_path):
            # print(full_path)
            img = Image.open(full_path)

            # resize only to new_resolution
            img.resize((new_resolution, new_resolution)).save(os.path.join(destination_path, src_file))

            # path_dest = new_dest_4096 + "/" + os.path.basename(full_path)
            # if is_image(full_path):
            #     shutil.copy(full_path, path_dest)  # Copie des fichiers sources
            #
            # img = img.resize((2048, 2048))
            # path_dest = new_dest_2048 + "/" + os.path.basename(full_path)
            # img.save(path_dest)
            #
            # img = img.resize((512, 512))
            # path_dest = new_dest_512 + "/" + os.path.basename(full_path)
            # img.save(path_dest)
        # else:
        #     print(' Erreur dans les redimensionnements de l\'image')
        # just skip the file if it's not an image


# use this condition for your tests otherwise it will be executed when the module is imported
if __name__ == '__main__':
    source_path = "E:\system\profiles\mboukhedouma\Desktop\hi"
    destination_path = "E:\system\profiles\mboukhedouma\Desktop\BassDef"
    # list = [512, 1024, 2048, 4096]
    resolutions = [512, 1024, 2048, 4096]
    # do not use "list" as variable name since it's a native type of python
    for new_resolution in resolutions:
        resize_images_from_folder(source_path, destination_path, new_resolution)
