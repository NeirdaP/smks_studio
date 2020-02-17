print("Create " + document_path);
document = new_project(document_path, args[0], args[1]["width"], args[1]["height"])
new_layer = document.artLayers.add();
new_layer.name = "Main";
var select_region = Array(Array(0, 0),
                          Array(document.width.value, 0), Array(document.width.value, document.height.value),
                          Array(0, document.height.value), Array(0, 0));


var background_color = args[1]["background_color"] || [0, 0, 0];
var background_layer = app.activeDocument.backgroundLayer
app.activeDocument.activeLayer = background_layer
app.activeDocument.selection.selectAll()
app.foregroundColor.rgb.red = background_color[0]
app.foregroundColor.rgb.green = background_color[1]
app.foregroundColor.rgb.blue = background_color[2]
app.activeDocument.selection.fill(app.foregroundColor)


for(var i=0; i<args[2].length; i++)
{
    input = args[2][i];
    try
    {
        input_file = File(input[1]);
        var input_doc = app.open(input_file);
    }
    catch(e)
    {
        err(e.fileName + '- line ' + e.line + ': ' + e.message);
        continue;
    }

    app.activeDocument = input_doc;
    input_doc.activeLayer.copy();
    app.activeDocument = document;
    document.selection.select(select_region);
    new_layer = document.paste(true);
    new_layer.name = input[0];
    input_doc.close(SaveOptions.DONOTSAVECHANGES);
}
save_project()

if (!args[3])
    exit()
