function error(message)
{
    alert(message);
    app.exitCode = 2;
    throw new Error(message);
    app.quit();
}
if (typeof(args) === "undefined")
{
    error("no arguments !");
}
app.beginSuppressDialogs();

$.evalFile("I:/bin/AEScript/rootscript.jsx");
var stdout = new File(args[2]) ;
var stderr = new File(args[3]) ;
stdout.open("w");
stderr.open("w");

function err(errString) { stderr.writeln(errString); }
app.onError = err;

var replacements = [];
try {
    replacements = JSON.parse(args[1].split("\\").join("\\\\"));
} catch(e) {
    error("error when reading argument \n" + args[1]);
}

var project_file = new File(args[0]);
var current_project_file = null;
if (app.project.file && app.project.file.exists)
{
    app.exitAfterLaunchAndEval = false;
    current_project_file = app.project.file;
    if (app.project.file.name != project_file.name)
    {
        app.project.close(CloseOptions.PROMPT_TO_SAVE_CHANGES);
        project = app.open(project_file);
    }
    else
        project = app.project;
}
else
{
    project = app.open(project_file);
}

var result = {};
for(var i = 1; i <= app.project.numItems; i++) 
{ 
    item = app.project.item(i);
    if(item instanceof FootageItem && item.file != null) 
    {
        for (var j = 0; j < replacements.length; j++)
        {
            paths = replacements[j];
            current_name = item.name;
            current_path = paths[0];
            new_path = paths[1];
            is_seq = paths[2];
            if (current_name && item.file.fsName == current_path)
            {

                new_file = new File(new_path);
                if (new_file.exists)
                {
                    if (!is_seq)
                        item.replace(new_file);
                    else
                        item.replaceWithSequence(new_file, true);
                     item.name = current_name;
                }
                break;
            }
        }

    }
}

app.project.save(project_file);
stdout.close();
stderr.close();
if (app.exitAfterLaunchAndEval)
{
    app.project.close(CloseOptions.DO_NOT_SAVE_CHANGES);
    app.exitCode = 0;
    app.quit();
}
else
{
    if (current_project_file)
         app.open(current_project_file);
}