if (typeof(args) === "undefined")
{
    app.exitCode = 1;
    app.quit();
}
app.beginSuppressDialogs();

$.evalFile("I:/bin/AEScript/rootscript.jsx");
var replacements = JSON.parse(args[1]);
var stdout = new File(args[2]) ;
var stderr = new File(args[3]) ;
stdout.open("w");
stderr.open("w");

function err(errString) { stderr.writeln(errString); }
app.onError = err;

 
var project_file = new File(args[0]);
project = app.open(project_file); 

var result = {};
for(var i = 1; i <= app.project.numItems; i++) 
{ 
    item = app.project.item(i);
    if(item instanceof FootageItem && item.file != null) 
    {
        for (var paths in replacements)
        {
            if (item.file.fsName == paths[0])
            {
                item.replace(paths[1], True);
                break;
            }
        }

    }
}

stdout.close();
stderr.close();
app.project.save()
app.project.close(CloseOptions.DO_NOT_SAVE_CHANGES);
app.exitCode = 0;
app.quit();
