import MClientAPI
job = MClientAPI.MJob()
print(job.getName())
err = MClientAPI.InitializeLibrary("")
if err.getErrorCode() != 0:
	raise RuntimeError(err.getDescription())
session = MClientAPI.InitializeSession()
err = MClientAPI.Connect(session, "supa-muster", 9881)
if err.getErrorCode() != 0:
	raise RuntimeError(err.getDescription())
err = MClientAPI.Authenticate(session, "rbandet", "supamonk09,")
if err.getErrorCode() != 0:
    raise RuntimeError(err.getDescription())
err = MClientAPI.GetJob(session, job, 72400)
if err.getErrorCode() != 0:
	print("Error : {}".format(err.getDescription()))