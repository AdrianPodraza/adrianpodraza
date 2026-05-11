import readline
import sys
import os
import subprocess

BUILTINS = ["echo", "type", "exit", "pwd", "cd"]


def get_path_executables():
    executables = set()
    path_env = os.environ.get("PATH", "")

    for directory in path_env.split(":"):
        if os.path.isdir(directory):
            try:
                for filename in os.listdir(directory):
                    file_path = os.path.join(directory, filename)
                    if os.path.isfile(file_path) and os.access(file_path, os.X_OK):
                        executables.add(filename)
            except PermissionError:
                continue
    return list(executables)


def extract_redirection(arguments):
    extracted_arguments = {"stdout": None, "stderr": None, "args": [], "mode": "w"}
    i = 0
    while i < len(arguments):
        if arguments[i] in (">", "1>"):
            extracted_arguments["stdout"] = arguments[i + 1]
            i += 2
        elif arguments[i] == "2>":
            extracted_arguments["stderr"] = arguments[i + 1]
            i += 2
        elif arguments[i] in (">>", "1>>"):
            extracted_arguments["stdout"] = arguments[i + 1]
            extracted_arguments["mode"] = "a"
            i += 2
        elif arguments[i] == "2>>":
            extracted_arguments["stderr"] = arguments[i + 1]
            extracted_arguments["mode"] = "a"
            i += 2
        else:
            extracted_arguments["args"].append(arguments[i])
            i += 1
    return extracted_arguments


ALL_COMMANDS = sorted(list(set(BUILTINS) | set(get_path_executables())))


def complete(text, state):
    full_line = readline.get_line_buffer()
    full_line_parts = full_line.split(" ")

    if len(full_line_parts) <= 1:
        matches = [x for x in ALL_COMMANDS if x.startswith(text)]
        if state < len(matches):
            return matches[state] + " "
        return None

    last_part = full_line_parts[-1]

    if "/" in last_part:
        sub_dir = os.path.dirname(last_part)
        target_dir = os.path.join(os.getcwd(), sub_dir)
        path_prefix = sub_dir + "/"
    else:
        target_dir = os.getcwd()
        path_prefix = ""

    try:
        files = [path_prefix + f for f in os.listdir(target_dir)]
    except FileNotFoundError:
        return None

    matches = [x for x in files if x.startswith(text)]

    if state < len(matches):
        match = matches[state]
        if os.path.isdir(match):
            return match + "/"
        return match + " "

    return None


def exist_in_path(filename):
    if not filename:
        return False
    for path_dir in os.environ["PATH"].split(os.pathsep):
        full_path = os.path.join(path_dir, filename)
        if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
            return full_path
    return False


def run_builtin(cmd):
    name = cmd[0]
    out = ""
    err = ""

    if name == "echo":
        out = " ".join(cmd[1:]) + "\n"

    elif name == "pwd":
        out = os.getcwd() + "\n"

    elif name == "type":
        arg = cmd[1] if len(cmd) > 1 else ""
        if arg in BUILTINS:
            out = f"{arg} is a shell builtin\n"
        else:
            path = exist_in_path(arg)
            if path:
                out = f"{arg} is {path}\n"
            else:
                err = f"{arg}: not found\n"

    elif name == "cd":
        path = cmd[1] if len(cmd) > 1 else os.getenv("HOME")
        if path == "~":
            path = os.getenv("HOME")
        try:
            os.chdir(path)
        except FileNotFoundError:
            err = f"cd: {path}: No such file or directory\n"

    return out, err


def run_external(cmd, input_data):
    p = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return p.communicate(input_data)


def execute_command(cmd_parts):
    extracted = extract_redirection(cmd_parts)
    args = extracted["args"]
    if not args:
        return "", ""

    program = args[0]
    out, err = "", ""

    if program == "exit":
        sys.exit(0)

    elif program == "cd":
        path = args[1] if len(args) > 1 else os.getenv("HOME")
        if path == "~":
            path = os.getenv("HOME")
        try:
            os.chdir(path)
        except FileNotFoundError:
            err = f"cd: {path}: No such file or directory\n"
        return "", err

    elif program == "pwd":
        out = os.getcwd() + "\n"

    elif program == "echo":
        out = " ".join(args[1:]) + "\n"

    elif program == "type":
        arg = args[1] if len(args) > 1 else ""
        if arg in BUILTINS:
            out = f"{arg} is a shell builtin\n"
        else:
            path = exist_in_path(arg)
            if path:
                out = f"{arg} is {path}\n"
            else:
                err = f"{arg}: not found\n"

    else:
        if exist_in_path(program):
            res = subprocess.run(args, capture_output=True, text=True)
            out, err = res.stdout, res.stderr
        else:
            err = f"{program}: command not found\n"

    return out, err


def execute_pipeline(pipeline):
    input_data = None

    for cmd in pipeline:
        if cmd[0] in BUILTINS:
            out, err = run_builtin(cmd)
        else:
            out, err = run_external(cmd, input_data)

        input_data = out

        if err:
            sys.stderr.write(err)
            sys.stderr.flush()

    if input_data:
        sys.stdout.write(input_data)
        sys.stdout.flush()


def main():
    readline.parse_and_bind("tab: complete")
    readline.set_completer(complete)
    readline.set_completer_delims(" \t\n")

    while True:
        try:
            line = input("$ ").strip()
        except EOFError:
            break

        pipeline = parse_command(line)

        if len(pipeline) == 1:
            out, err = execute_command(pipeline[0])
            if out:
                sys.stdout.write(out)
            if err:
                sys.stderr.write(err)
        else:
            execute_pipeline(pipeline)


if __name__ == "__main__":
    main()

