import os


def watch_and_wait_process(process, on_process_ended=None, timeout=-1, check_io=False):
    """
    Watch a process created by subprocess module and call a function at the end of the process
    :param process:
    :param on_process_ended: Callable(process, bool). This handler is called with True if
    the process end without any problems and False otherwise
    :param timeout: Time in seconds. if greater than 0, kill the process after this delay
    :return: process exit code
    """
    import time
    import sys

    endline = ' \n'.encode()
    try:
        start = time.time()
        while process and process.poll() is None:
            time.sleep(0.5)
            if check_io:
                process.stdin.write(b'\n')
                process.stdin.flush()
                for stream in [process.stdout, process.stderr]:
                    stream.flush()
                    line = stream.readline()
                    while line:
                        line = line.decode("latin1")
                        if 'FATAL' in line.upper():
                            raise RuntimeError(line)
                        sys.stdout.write(line)
                        line = stream.readline()
            if process.poll() is None:
                if check_io:
                    try:
                        process.stdin.write(endline)  # check if process is yet available
                    except IOError as e:
                        if e.errno != 22:
                            raise
                if (time.time() - start) > timeout > 0:
                    raise RuntimeError('Timeout reached: process aborted')
    except (OSError, IOError, RuntimeError):
        import traceback
        traceback.print_exc()
        if on_process_ended:
            on_process_ended(process, False)
        if process and process.returncode is None:
            try:
                process.terminate()
            except OSError:
                pass
        raise
    if check_io:
        for stream in [process.stdout, process.stderr]:
            line = stream.readline()
            while line:
                line = line.decode("latin1")
                if 'FATAL' in line.upper():
                    raise RuntimeError(line)
                sys.stdout.write(line)
                line = stream.readline()
    if on_process_ended:
        on_process_ended(process, True)
    return process.returncode


def watch_process(process, on_process_ended=None, timeout=-1, check_io=False):
    """
    Watch a process created by subprocess module and call a function at the end of the process
    :param process:
    :param on_process_ended: Callable(process, bool). This handler is called with True if
    the process end without any problems and False otherwise
    :param timeout: Time in seconds. if greater than 0, kill the process after this delay
    :return: process exit code
    """
    import threading

    # TODO: make it asynchrone
    watch_and_wait_process(process, on_process_ended, timeout, check_io)


def pid_exists(pid):
    """
    Check whether pid exists in the current process table.
    https://github.com/giampaolo/psutil/blob/962cb9ad58ca3bc21b20130f435f8d507d931051/psutil/_psposix.py
    """
    if pid == 0:
        # According to "man 2 kill" PID 0 has a special meaning:
        # it refers to <<every process in the process group of the
        # calling process>> so we don't want to go any further.
        # If we get here it means this UNIX platform *does* have
        # a process with id 0.
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # EPERM clearly means there's a process to deny access to
        return True
    # According to "man 2 kill" possible error values are
    # (EINVAL, EPERM, ESRCH)
    else:
        return True
