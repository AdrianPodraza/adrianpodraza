import readline
import sys
import os
import subprocess

BUILTINS = ["echo", "type", "exit", "pwd", "cd", "history", "jobs"]
history = []
saved_history_index = 0
background_jobs = []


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
    extracted = {"stdout": None, "stderr": None, "args": [], "mode": "w"}
    i = 0
    while i < len(arguments):
        if arguments[i] in (">", "1>"):
            extracted["stdout"] = arguments[i + 1]
            i += 2
        elif arguments[i] == "2>":
            extracted["stderr"] = arguments[i + 1]
            i += 2
        elif arguments[i] in (">>", "1>>"):
            extracted["stdout"] = arguments[i + 1]
            extracted["mode"] = "a"
            i += 2
        elif arguments[i] == "2>>":
            extracted["stderr"] = arguments[i + 1]
            extracted["mode"] = "a"
            i += 2
        else:
            extracted["args"].append(arguments[i])
            i += 1
    return extracted


def parse_command(command_str):
    if not command_str:
        return []
    history.append(command_str)
    pipeline = []
    current_cmd = []
    current_word = []
    in_single = False
    in_double = False
    escaped = False

    for char in command_str:
        if escaped:
            current_word.append(char)
            escaped = False
            continue

        if char == "\\" and not in_single:
            escaped = True
            continue

        if char == "'" and not in_double:
            in_single = not in_single
            continue

        if char == '"' and not in_single:
            in_double = not in_double
            continue

        if char == "|" and not in_single and not in_double:
            if current_word:
                current_cmd.append("".join(current_word))
                current_word = []
            if current_cmd:
                pipeline.append(current_cmd)
                current_cmd = []
            continue

        if char == " " and not in_single and not in_double:
            if current_word:
                current_cmd.append("".join(current_word))
                current_word = []
            continue

        current_word.append(char)
    if current_word:
        current_cmd.append("".join(current_word))
    if current_cmd:
        pipeline.append(current_cmd)

    return pipeline


ALL_COMMANDS = sorted(set(BUILTINS) | set(get_path_executables()))


def complete(text, state):
    full_line = readline.get_line_buffer()
    parts = full_line.split()

    after_space = full_line.endswith(" ")
    is_command_context = (len(parts) <= 1) and not after_space

    # COMMAND COMPLETION
    if is_command_context:
        matches = [c for c in ALL_COMMANDS if c.startswith(text)]

        if state < len(matches):
            return matches[state] + " "

        return None

    # FILE/DIRECTORY COMPLETION
    if after_space:
        last = ""
    else:
        last = parts[-1]

    if "/" in last:
        sub = os.path.dirname(last)
        target = os.path.join(os.getcwd(), sub)
        prefix = sub + "/"
    else:
        target = os.getcwd()
        prefix = ""

    try:
        files = [prefix + f for f in os.listdir(target)]
    except FileNotFoundError:
        return None

    matches = [f for f in files if f.startswith(last)]

    if state < len(matches):
        m = matches[state]

        if os.path.isdir(m):
            return m + "/"

        return m + " "

    return None


def exist_in_path(name):
    for p in os.environ["PATH"].split(os.pathsep):
        full = os.path.join(p, name)
        if os.path.isfile(full) and os.access(full, os.X_OK):
            return full
    return None


def run_builtin(cmd):
    global saved_history_index, history
    name = cmd[0]
    out, err = "", ""
    arg_list = cmd[1:]
    if name == "history":
        if "-r" in arg_list:
            try:
                r_index = arg_list.index("-r")
                file_path = arg_list[r_index + 1]

                with open(file_path, "r") as f:
                    history.extend([line.strip() for line in f.readlines()])
            except IndexError:
                sys.stderr.write("fikle path not included after -r flag")
            except FileNotFoundError:
                sys.stderr.write("file doesn 't exist")
        elif "-w" in arg_list:
            try:
                w_index = arg_list.index("-w")
                file_path = arg_list[w_index + 1]
                with open(file_path, "w") as f:
                    for element in history:
                        f.write(f"{element}\n")
            except IndexError:
                sys.stderr.write("fikle path not included after -w flag")
            except FileNotFoundError:
                sys.stderr.write("file doesn 't exist")
        elif "-a" in arg_list:
            try:
                a_index = arg_list.index("-a")
                file_path = arg_list[a_index + 1]

                with open(file_path, "a") as f:
                    for element in history[saved_history_index:]:
                        f.write(f"{element}\n")
                saved_history_index = len(history)
            except IndexError:
                sys.stderr.write("fikle path not included after -r flag")
            except FileNotFoundError:
                sys.stderr.write("file doesn 't exist")

        else:
            limit = 0
            if len(cmd) > 1:
                try:
                    limit = len(history) - int(cmd[1])
                except ValueError:
                    sys.stderr.write("history: Argument musi być liczbą\n")
                    limit = 0
            for i, h_cmd in enumerate(history):
                if i >= limit:
                    sys.stdout.write(f"{i + 1} {h_cmd}\n")
                    sys.stdout.flush()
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
            out = f"{arg} is {path}\n" if path else f"{arg}: not found\n"

    elif name == "cd":
        path = cmd[1] if len(cmd) > 1 else os.getenv("HOME")
        if path == "~":
            path = os.getenv("HOME")
        try:
            os.chdir(path)
        except FileNotFoundError:
            err = f"cd: {path}: No such file or directory\n"

    return out, err


def run_external(cmd, input_data, async_job):
    p = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if async_job:
        background_jobs.append(p)
        print(f"[{len(background_jobs)}] {p.pid}")
        return "", ""
    return p.communicate(input_data)


def execute_command(cmd):
    ex = extract_redirection(cmd)
    args = ex["args"]
    async_job = True if ex["args"][-1] == "&" else False
    if async_job:
        args = ex["args"][:-1]

    if not args:
        return "", ""

    name = args[0]

    if name == "exit":
        sys.exit(0)

    if name in BUILTINS:
        out, err = run_builtin(args)
    else:
        if exist_in_path(name):
            out, err = run_external(args, None, async_job)
        else:
            out, err = "", f"{name}: command not found\n"

    return out, err


def execute_pipeline(pipeline):
    processes = []
    prev_read = None

    for i, cmd in enumerate(pipeline):
        r, w = (None, None)

        if i < len(pipeline) - 1:
            r, w = os.pipe()

        stdin = prev_read
        stdout = w

        if cmd[0] in BUILTINS:
            out, err = run_builtin(cmd)

            if out:
                if stdout is not None:
                    os.write(stdout, out.encode())
                else:
                    sys.stdout.write(out)
                    sys.stdout.flush()

            if err:
                sys.stderr.write(err)
                sys.stderr.flush()

        else:
            p = subprocess.Popen(
                cmd,
                stdin=stdin,
                stdout=stdout,
                stderr=subprocess.PIPE,
                text=True,
            )
            processes.append(p)

        if prev_read is not None:
            os.close(prev_read)

        if w is not None:
            os.close(w)

        prev_read = r
        for p in processes:
            p.wait()


def main():
    readline.parse_and_bind("tab: complete")
    readline.set_completer(complete)
    readline.set_completer_delims(" \t\n")

    global history, saved_history_index
    histfile_path = os.environ.get("HISTFILE")

    if histfile_path and os.path.exists(histfile_path):
        try:
            with open(histfile_path, "r", encoding="utf-8") as f:
                for line in f:
                    clean_line = line.strip()
                    if clean_line:
                        history.append(clean_line)
            saved_history_index = len(history)
        except Exception:
            pass

    try:
        while True:
            try:
                line = input("$ ").strip()
            except EOFError:
                break

            if not line:
                continue

            pipeline = parse_command(line)
            if not pipeline:
                continue

            if pipeline[0] and pipeline[0][0] == "exit":
                break

            if len(pipeline) == 1:
                ex = extract_redirection(pipeline[0])
                out, err = execute_command(pipeline[0])

                if ex["stdout"]:
                    with open(ex["stdout"], ex["mode"]) as f:
                        if out:
                            f.write(out)
                else:
                    if out:
                        sys.stdout.write(out)
                        sys.stdout.flush()

                if ex["stderr"]:
                    with open(ex["stderr"], ex["mode"]) as f:
                        if err:
                            f.write(err)
                else:
                    if err:
                        sys.stderr.write(err)
                        sys.stderr.flush()
            else:
                execute_pipeline(pipeline)

    finally:
        if histfile_path:
            try:
                with open(histfile_path, "a", encoding="utf-8") as f:
                    for element in history[saved_history_index:]:
                        if isinstance(element, list):
                            f.write(f"{' '.join(element)}\n")
                        else:
                            f.write(f"{element}\n")
                saved_history_index = len(history)
            except Exception:
                pass


if __name__ == "__main__":
    main()
