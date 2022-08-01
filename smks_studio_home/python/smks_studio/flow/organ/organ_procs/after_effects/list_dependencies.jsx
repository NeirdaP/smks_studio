open_project();

var result = {};
for(var i = 1; i <= app.project.numItems; i++) 
{ 
    item = app.project.item(i);
    if(item instanceof FootageItem && item.file != null) 
    {
        result[item.name] = item.file.fsName;
    }
    progress(5.0 + 90.0 * i /app.project.numItems);
}
stdout.writeln(JSON.stringify(result));
