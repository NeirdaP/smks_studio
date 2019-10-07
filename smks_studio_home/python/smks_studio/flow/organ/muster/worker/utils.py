

def get_function_script(callable, imports=None):
    '''
    Same as get_call_script, but without the call to the function.
    '''
    import inspect
    if imports is None:
        imports = []
    import_script = '\n'.join([ 'import %s' % (module.__name__,) for module in imports ])+'\n'

    definition_script = inspect.getsource(callable)

    return import_script+definition_script


def _get_folder_path(session, folder_job):
    import MClientAPI
    import MTemplateAPI

    path = folder_job.getName()
    parentId = folder_job.getParentId()
    if parentId == -1:
        return [path]
    parentJob = MClientAPI.MJob()
    err = MClientAPI.GetJob(session, parentJob, parentId)
    if err.getErrorCode() != 0:
        MClientAPI.Disconnect(session)
        raise Exception(err.getDescription())
    return _get_folder_path(session, parentJob) + [path]


def _get_folders(session):
    import MClientAPI
    import MTemplateAPI

    _jobs = MClientAPI.MJobs()
    err = MClientAPI.GetJobs(session, 0, _jobs, False)

    if err.getErrorCode() != 0:
        MClientAPI.Disconnect(session)
        raise Exception(err.getDescription())
    jobs = []
    for job in _jobs:
        if job.getJobType() == job.kJobTypeFolder:
            jobs.append(job)
    return jobs


def _get_folder(session, path, jobs=None):
    if not jobs:
        jobs = _get_folders(session)

    for job in jobs:
        if path[-1] == job.getName():
            job_path = _get_folder_path(session, job)
            if path == job_path:
                return job.getJobId()
    return None


def _create_folders(session, path, parent_id=None):
    import MClientAPI
    import MTemplateAPI

    if not path:
        return parent_id
    name = str(path[0])

    newJob = MClientAPI.MJob()
    newJob.setName(name)
    newJob.setJobType(MClientAPI.MJob.kJobTypeFolder)
    newJob.setPriority(1)
    if parent_id is not None:
        newJob.setParentId(parent_id)

    err = MClientAPI.ActionCreateFolder(session, newJob)
    if err.getErrorCode() != 0:
        MClientAPI.Disconnect(session)
        raise Exception(err.getDescription())
    return _create_folders(session, path[1:], newJob.getJobId())


def create_folder(session, folder_path, jobs=None):
    if not jobs:
        jobs = _get_folders(session)
    parent_id = None
    i = 0
    for i, name in enumerate(folder_path):
        _parent_id = _get_folder(session, folder_path[0:i + 1], jobs)
        if _parent_id is None:
            break
        parent_id = _parent_id
    return _create_folders(session, folder_path[i:], parent_id)


def ensure_folder_exists(session, job_path, folders=None):
    if not folders:
        folders = _get_folders(session)

    folder_id = _get_folder(session, job_path, folders)
    if folder_id is None:
        return create_folder(session, job_path, folders)
    return folder_id


def get_session(session_params):
    import sys
    import MClientAPI
    import MTemplateAPI

    err = MClientAPI.InitializeLibrary("")
    if err.getErrorCode() != 0:
        raise RuntimeError(err.getDescription())
    session = MClientAPI.InitializeSession()

    address = str(session_params['host'])
    port = int(session_params['port'])

    err = MClientAPI.Connect(session, address, port)
    if err.getErrorCode() != 0:
        raise RuntimeError(err.getDescription())

    username, password = str(session_params['username']), str(session_params['password'])
    err = MClientAPI.Authenticate(session, username, password)
    if err.getErrorCode() != 0:
        raise RuntimeError(err.getDescription())
    sys.stdout.flush()
    return session


def get_muster_utils_scripts():
    return '\n'.join([
        get_function_script(_get_folder_path),
        get_function_script(_get_folders),
        get_function_script(_get_folder),
        get_function_script(_create_folders),
        get_function_script(create_folder),
        get_function_script(ensure_folder_exists),
        get_function_script(get_session),
        ''
    ])


def check_connection(session_params):
    import json
    import sys

    try:
        get_session(session_params)
    except RuntimeError as e:
        sys.stdout.write(json.dumps([False, str(e)]))
    else:
        sys.stdout.write(json.dumps([True, "Connection Successful !"]))


def submit_job(session, template_id, project_name, env, parent_id,
               job_name, job_file, output_folder, job_project_path, frames,
               priority, packet_size, pools, dept, paused,
               specific_params=None, extra='', notes=''):
    """
    This function send a Job configured with the given parameters
    The Muster Client API will be initialised and a connection will be set with the server thanks to the session params
    It should be called in Muster environment. The best way is to call this function with the MPython
    provided  by Virtual Vertex in the Muster installation folder.
    :param session_params dict of connection parameters, must contains 'host', 'port', 'username' and 'password'. This
    dictionary can be generated by a Muster instance
    """
    import sys
    import os
    import logging

    import MClientAPI
    import MTemplateAPI

    if specific_params is None:
        specific_params = dict()

    logger = logging.getLogger('kabaret.muster')

    def dict_to_env_str(env):
        def nice(v):
            r = v
            if os.path.exists(r):
                r = os.path.abspath(os.path.normpath(r)).replace('\\', '/')
            if ';' in r:
                r = ';'.join([nice(sub_r) for sub_r in r.split(';')])
            for c in '\\;=':
                r = r.replace(c, '\\'+c)
            return r

        return ';'.join(['%s=%s' % (k, nice(v)) for k, v in sorted(env.items())])

    try:
        newJob = MClientAPI.MJob()
        newJob.setName(str(job_name))

        newJob.setParentId(-1)
        newJob.setDependMode(MClientAPI.MJob.kJobDependSuccess)
        newJob.setJobType(MClientAPI.MJob.kJobTypeJob)

        newJob.setPriority(priority)
        newJob.setPacketType(MTemplateAPI.kTemplateMultiframe)
        newJob.setPacketSize(packet_size)

        newJob.setTemplateID(template_id)
        # newJob.setMaximumNodes(4)
        newJob.setIncludedPools(pools)
        newJob.setProject(project_name)
        newJob.setDepartment(dept)
        newJob.attributeSetInt('overridestatus', paused and 2 or 1)

        ''' Template specific attributes '''
        if notes:
            newJob.attributeSetString('memo', notes)
        newJob.attributeSetString('job_file', job_file)
        newJob.attributeSetString('job_project_path', job_project_path)
        newJob.attributeSetString('output_folder', output_folder)
        newJob.attributeSetString('frames_range', '%r-%rx%r' % (frames[0], frames[1], frames[2]))
        newJob.attributeSetFloat('by_frame', frames[2])
        newJob.attributeSetInt('step_by', frames[2])

        for key, value in specific_params.items():
            getattr(newJob, "attributeSet%s" % value[0].title())(key, value[1])

        # newJob.attributeSetString('SMKS_STUDIO_HOME', os.path.dirname(os.path.dirname(smks_studio.__file__)))

        logger.debug("Job: %r: %s" % (newJob.getJobId(), newJob.getName()))
        sys.stdout.flush()

        env_str = dict_to_env_str(env)
        newJob.attributeSetString('environmental_variables', env_str)

        if extra:
            newJob.attributeSetString('ADD_FLAGS', extra)

        if parent_id is not None:
            newJob.setParentId(parent_id)
        logger.debug("Sending Job %r: %s" % (newJob.getJobId(), newJob.getName()))
        sys.stdout.flush()

        err = MClientAPI.ActionSendJob(session, newJob)
        if err.getErrorCode() != 0:
            raise RuntimeError("Muster Error %d: %s" % (err.getErrorCode(), err.getDescription()))
        logger.debug("Success !")
    except Exception:
        import traceback
        traceback.print_exc()
        if session:
            MClientAPI.Disconnect(session)
            MClientAPI.ShutdownLibrary()
        raise
    if session:
        MClientAPI.Disconnect(session)
        MClientAPI.ShutdownLibrary()
    return newJob.getJobId()

