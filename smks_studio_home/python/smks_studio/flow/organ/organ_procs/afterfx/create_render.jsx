var comp_name = args[1];
var newLocation = new File(args[2]);

main_comp = null;
for(var i=1; i <= app.project.numItems; i++)
{
    item = app.project.item(i);
    if(item instanceof CompItem && item.name.indexOf(comp_name) >= 0)
    {
        main_comp = item;
        break;
    }
}

if (main_comp)
{
    new_render = app.project.renderQueue.items.add(main_comp);
    for (var i=1; i <=new_render.numOutputModules; ++i) {
        var curOM = new_render.outputModule(i);

        var oldLocation = curOM.file;
        curOM.file = newLocation;
    }
}

app.endUndoGroup();
save_project();