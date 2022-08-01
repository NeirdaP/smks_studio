var replacements = [];
try {
    args[1] = args[1].split("\\").join("/");
    replacements = JSON.parse(args[1]);
} catch(e) {
    error("error when reading argument \n" + args[1]);
}
open_project();

var result = {};
progression_end = app.project.numItems * replacements.length;
progression = 1;
for(var i = 1; i <= app.project.numItems; i++)
{ 
    item = app.project.item(i);
    progression = i * replacements.length;
    if(item instanceof FootageItem && item.file != null) 
    {
        try {
            for (var j = 0; j < replacements.length; j++)
            {
                paths = replacements[j];
                current_name = item.name;
                current_source_data = [
                    item.mainSource.alphaMode,
                    item.mainSource.fieldSeparationType,
                    item.mainSource.premulColor,
                    item.mainSource.isStill
                ];
                current_path = paths[0];
                new_path = paths[1];
                start = paths[2];
                end = paths[3];
                if (current_name && item.file.fsName.split("\\").join("/") == current_path)
                {
                    new_file = new File(new_path);
                    if (new_file.exists)
                    {
                        stdout.writeln("Replace " + item.file.fsName + " with " + current_path);
                        if (end == start || current_source_data[3])
                        {
                            item.replace(new_file);
                            try
                            {
                                item.mainSource.fieldSeparationType = current_source_data[1];
                            }
                            catch(e) {}
                        }
                        else
                        {
                            item.replaceWithSequence(new_file, false);
                        }
                        item.name = current_name;
                        item.mainSource.alphaMode = current_source_data[0];
                        item.mainSource.premulColor = current_source_data[2];
                    }
                    break;
                }
                progression = progression + 1;
            }
        }
        catch(e) {
        }
    }
    progress(100 * progression/progression_end);
}

save_project()
