import os
from smks_studio.utils.file import is_image


SUPA_LOGO = r"L:\IMAGESBANK\_SUPA_LOGO\SUPAMONKS-PICTO_whitesmall.png"


def default_progress_visitor(message, progress):
    print(message, "%s%%" % (progress*100))


def resize_images_from_folder(source_path, destination_path, new_resolution, progress_vistor=None):
    """
    :param source_path: folder which contains images to resize
    :param destination_path: destination folder
    :param new_resolution: destination resolution
    :type new_resolution: int
    """
    from PIL import Image, ImageDraw, ImageFont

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


def reduce_images_from_folder(source_path, destination_path, new_resolution, progress_vistor=None):
    """
    :param source_path: folder which contains images to resize
    :param destination_path: destination folder
    :param new_resolution: destination resolution
    :type new_resolution: int
    """
    from PIL import Image, ImageDraw, ImageFont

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
            if new_resolution < img.width():
                img = img.resize((new_resolution, new_resolution))
                progress_vistor("Resize %s into %sx%s -> %s" % (src_file, new_resolution, new_resolution, dst_file),
                                float(i) / files_count)
            else:
                progress_vistor("%s is smaller than %sx%s, save as it" % (src_file, new_resolution, new_resolution),
                                float(i) / files_count)
            img.save(dst_file)


def burn_text_blender_rendered(path, dest, alignX="right", alignY="top", sizeFont=12, logo_size=(0.1, 0.1),
                                date=True, host_name=True, file_path=True, frame=True, frame_range=True,
                                scene_name=False, camera=True, lens=True, time_code=True, render_time=True,
                                memory_ram=True, extra_metadata=True, extra=None):
    """
    ADD METADATA INFORMATION INTO IMAGE RENDER FROM BLENDER
    .. codeauthor:: Meddy Boy <https://gitlab.com/meddyboy>

    Change log:
        Display metadata information from Blender rendering, check the "True" or "False" elements to display or not the element on the rendered image.
        extraMetadataUser ="" --> put the key to identify the User
        extraMetadataVersion ="" --> put the key to identify the Version and put TRUE --> chkExtraMetadata = True

        #Position of Information Table in Percent
        posX = 9 --> % image x position
        posY = 14 --> % image y position

            #Key to Add
            extraMetadataUser = "" #Key to Add here to looking for User
            extraMetadataVersion = "" #Key to Add here to looking for Version

       -----------------------------------Customize Displaying Informations--------------------------------
        chkDate = True #Date and Time Render
        chkHostName = True #Hostname of machine Render
        chkFile = True #Name File Blender
        chkFrame = True #Current Frame of Render
        chkFrameRange = True #Range Frame of Render
        chkScene = False #Scene Name
        chkSeparate = True #-----------------------
        chkCamera = True #Name of Camera
        chkLens = True #Name of Camera Render
        chkTimeCode = True #Timecode
        chkRenderTime = True #Render Time
        chkMemoryRam = True #Memory Ram

    chkLogo = True #Supamonks Logo
    chkExtraMetadata = True #ExtraMetadata
    Example to use
    path = r"C:\\Users\\Meddy\\OneDrive\\Bureau\\SCRIPT_BURN\\test\\burn_out"
    dest = r"C:\\Users\\Meddy\\OneDrive\\Bureau\\SCRIPT_BURN\\test\\burn_out\\out"
    LogoSupaMonks = r"C:\\Users\\Meddy\\OneDrive\\Bureau\\SCRIPT_BURN\\logoSupamonk.jpg"
    BurnText(path,dest,chkLogo = False,chkExtraMetadata = False)
    -->No Displaying logo and Desactivate ExtraData

    BurnText(path,dest,chkLogo = False,chkExtraMetadata = False)
    -->No Displaying logo and Desactivate ExtraData

    """
    import logging
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return

    logger = logging.getLogger("kabaret.smks_studio.images")
    logger.info("Burning metadata\nprogress:0")
    max = len(os.listdir(path))
    for i, image_basename in enumerate(os.listdir(path)):
        logger.info("Burning metadata\nprogress:%s" % (100*i/max))
        if is_image(image_basename):
            info = []
            image_path = os.path.join(path, image_basename)
            image = Image.open(image_path)
            if date:
                info.append('Date: ' + image.info.get("Date", "unknown"))
            if host_name:
                info.append('Hostname: ' + image.info.get("Hostname", "unknown"))
            if file_path:
                info.append('File: ' + os.path.basename(image.info.get("File", "unknown")))
            if scene_name:
                info.append('Scene: ' + image.info.get("Scene", "unknown"))

            if time_code:
                info.append('Time: ' + image.info.get("Time", "unknown"))
            if frame_range:
                info.append('FrameRange: ' + image.info.get("FrameRange", "unknown"))
            if frame:
                info.append('Frame: ' + image.info.get("Frame", "unknown"))

            if camera:
                info.append('Camera: ' + image.info.get("Camera", "unknown"))
            if lens:
                info.append('Lens: ' + image.info.get("Lens", "unknown"))
            if render_time:
                info.append('RenderTime: ' + image.info.get("RenderTime", "unknown"))
            if memory_ram:
                info.append('Memory: ' + image.info.get("Memory", "unknown"))

            if extra:
                for key, value in extra.items():
                    info.append('%s: %s' % (key, value))
            burn_text(image, '\n'.join(info), os.path.join(dest, image_basename), size_font=sizeFont,
                      align_x=alignX, align_y=alignY, supa_logo_size=logo_size)
    logger.info("Burning metadata\nprogress:100")


def burn_text(src_path, text, dst_path, font="verdana", size_font=12, align_x="left", align_y="top",
              margin_x=10, margin_y=10, supa_logo_size=(0.1, 0.1)):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return

    # get a font
    font = ImageFont.truetype(font, size_font)
    # Make text info

    w, h = font.getsize_multiline(text)

    text_image = Image.new('RGBA', (w+20, h+20), (0, 0, 0, 50))
    d = ImageDraw.Draw(text_image)

    # put Text in the imageBase
    d.text((10, 10), text, (255, 255, 255), font=font)

    if isinstance(src_path, Image.Image):
        img = src_path
    else:
        img = Image.open(src_path)
    img = img.convert('RGBA')

    # Add Supamonks Logo
    if sum(supa_logo_size) > 0.001:
        # LOGO SUPAMONKS
        imgLogo = Image.open(SUPA_LOGO)
        size = [int(supa_logo_size[0]*img.width), int(supa_logo_size[1]*img.height)]
        size[1] = int(size[0]*imgLogo.height/imgLogo.width)
        imgLogo = imgLogo.resize(size)
        img.paste(imgLogo, mask=Image.frombuffer("L", imgLogo.size, bytes([int(pix[-1]/2) for pix in imgLogo.getdata()])))

    # set the information text in the final image
    if align_x == "left":
        x = margin_x
    else:
        x = img.width - w - margin_x

    if align_y == "top":
        y = margin_y
    else:
        y = img.height - margin_y

    img.paste(text_image, (int(x), int(y)), mask=text_image)

    # Verifing the folder destination existing
    if not os.path.isfile(dst_path):
        os.mkdir(os.path.dirname(dst_path))
    img.save(dst_path)
