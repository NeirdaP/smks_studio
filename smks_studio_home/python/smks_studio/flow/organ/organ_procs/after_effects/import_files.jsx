﻿function pad(num, size) {
    var s = String(num);
    while (s.length < size)
        s = "0" + s;
    return s;
}

var main_comp_name = args[1];
var comp_settings = {};
var inputs = [];
try {
    inputs = JSON.parse(args[2].split("\\").join("\\\\"));
} catch(e) {
    error("error when reading argument \n" + args[2]);
}

open_project();
app.project.timeDisplayType = TimeDisplayType.FRAMES;

src_folder = ensure_folder_item("SRC");
images_folder = ensure_folder_item("IMAGES");
images_folder.parentFolder = src_folder;
inputs_folder = ensure_folder_item("INPUTS");
inputs_folder.parentFolder = images_folder;
sounds_folder = ensure_folder_item("SOUNDS");
sounds_folder.parentFolder = src_folder;

compos_folder = ensure_folder_item("COMPOS");
works_folder = ensure_folder_item("WORKS");
works_folder.parentFolder = compos_folder;
out_folder = ensure_folder_item("OUT");
out_folder.parentFolder = compos_folder;

solids_folder = ensure_folder_item("SOLIDS");

main_comp = find_item(main_comp_name+"_WORK");

function find_input(input)
{
    for (var i=1; i<=inputs_folder.items.length; i++)
    {
        if (inputs_folder.items[i].file.absoluteURI == input.absoluteURI)
            return inputs_folder.items[i].file;
    }
    return undefined;
}

for(var i = 0; i < inputs.length; i++)
{
    name = inputs[i][0];
    path = inputs[i][1];
    start = inputs[i][2];
    end = inputs[i][3];
    try{
        file = new File(path);
        if (find_input(file))
            continue;
        import_options = new ImportOptions(file);
        if (end > start)
        {
            import_options.sequence = true;
            import_options.rangeStart = start;
            import_options.rangeEnd = end;
        }
        item = project.importFile(import_options);
        item.parentFolder = inputs_folder;
        path = String(path);
        parts = path.split(".")
        item.name = name + ".[" + start + "-" + end + "]." + parts[parts.length-1];
        if (main_comp)
        {
            layer = main_comp.layers.add(item);
            layer.startTime = start/main_comp.frameRate;
        }

    }
    catch(e) {
        stderr.writeln(e.toString());
    }
    progress(5.0 + 90.0 * i /inputs.length);
}

save_project();