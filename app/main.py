import readline
import sys
import os
import subprocess

BUILTINS = [
    "echo",
    "type",
    "exit",
    "pwd",
    "cd",
    "history",
    "jobs",
    "complete",
    "declare",
]
history = []
saved_history_index = 0
background_jobs = []
complete_dict = {}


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
    for cmd in pipeline:
        for i in range(len(cmd)):
            current_str = cmd[i]
            idx = 0

            while idx < len(current_str):
                if current_str[idx] == "$":
                    dolar_index = idx
                    in_front_dolar = current_str[:dolar_index]

                    # Przypadek 1: ${missing}world
                    if (
                        dolar_index + 1 < len(current_str)
                        and current_str[dolar_index + 1] == "{"
                    ):
                        index_open = dolar_index + 1
                        if "}" in current_str[index_open:]:
                            index_close = current_str.index("}", index_open)
                            variable = current_str[index_open + 1 : index_close]
                            after_bracket = current_str[index_close + 1 :]

                            # Pobieramy wartość lub pusty string jeśli nie istnieje
                            new_var = os.environ.get(variable, "")

                            current_str = in_front_dolar + new_var + after_bracket
                            # Przesuwamy indeks za nowo wstawioną wartość
                            idx = dolar_index + len(new_var)
                        else:
                            # Brak domknięcia klamry, ignorujemy ten znak $ i idziemy dalej
                            idx += 1

                    # Przypadek 2: $missing
                    else:
                        j = dolar_index + 1
                        var_chars = []

                        while j < len(current_str):
                            char = current_str[j]
                            if (
                                j == dolar_index + 1 and (char.isalpha() or char == "_")
                            ) or (
                                j > dolar_index + 1 and (char.isalnum() or char == "_")
                            ):
                                var_chars.append(char)
                                j += 1
                            else:
                                break

                        variable = "".join(var_chars)
                        after_var = current_str[j:]

                        if variable:
                            new_var = os.environ.get(variable, "")
                            current_str = in_front_dolar + new_var + after_var
                            idx = dolar_index + len(new_var)
                        else:
                            # Samotny znak $ (np. na końcu słowa), idziemy dalej
                            idx += 1
                else:
                    idx += 1

            cmd[i] = current_str
    return pipeline


ALL_COMMANDS = sorted(set(BUILTINS) | set(get_path_executables()))


def complete(text, state):
    full_line = readline.get_line_buffer()
    parts = full_line.split()
    after_space = full_line.endswith(" ")
    is_command_context = (len(parts) <= 1) and not after_space
    is_command_in_dict = True if len(parts) > 0 and parts[0] in complete_dict else False

    os.environ["COMP_LINE"] = full_line
    os.environ["COMP_POINT"] = str(len(full_line))

    # 1. Kontekst zarejestrowanego skryptu (wywoływany tylko dla argumentów komendy)
    if is_command_in_dict and not is_command_context:
        # Bezpieczne wyliczanie zmiennych kontekstowych dla skryptu
        cmd_name = parts[0]
        if after_space:
            preceding_word = parts[-1]
        else:
            preceding_word = parts[-2]

        script_path = complete_dict[parts[0]]
        p = subprocess.run(
            [script_path, cmd_name, text.strip(), preceding_word],
            capture_output=True,
            text=True,
        )
        completion = p.stdout.splitlines()
        completion.sort()
        if not completion:
            if state == 0:
                sys.stdout.write("\x07")
                sys.stdout.flush()
            return None
        if len(completion) == 1:
            if state == 0:
                return f"{completion[0]} "
        if state == 0:
            sys.stdout.write("\x07")
            sys.stdout.flush()
        return completion[state] if state < len(completion) else None

    # 2. Kontekst wpisywania nazwy samej komendy (np. xyz_)
    if is_command_context:
        matches = [c for c in ALL_COMMANDS if c.startswith(text)]
        if matches:
            prefix = os.path.commonprefix(matches)
            if len(prefix) > len(text):
                if state == 0:
                    if len(matches) == 1:
                        return prefix + " "
                    return prefix
                else:
                    return None
        if state < len(matches):
            m = matches[state]
            if len(matches) == 1:
                return m + " "
            return m
        return None

    # 3. Domyślny fallback dla plików i katalogów
    last = "" if after_space else parts[-1]

    if "/" in last:
        sub = os.path.dirname(last)
        target = os.path.join(os.getcwd(), sub)
        prefix = sub + "/"
        search_text = os.path.basename(last)
    else:
        target = os.getcwd()
        prefix = ""
        search_text = last

    try:
        files = os.listdir(target)
        matches = []
        for f in files:
            if f.startswith(search_text):
                full_path = os.path.join(target, f)
                display_path = prefix + f
                if os.path.isdir(full_path):
                    matches.append(display_path + "/")
                else:
                    matches.append(display_path + " ")

        matches.sort()

        if state < len(matches):
            return matches[state]
        return None
    except Exception:
        return None


def exist_in_path(name):
    for p in os.environ["PATH"].split(os.pathsep):
        full = os.path.join(p, name)
        if os.path.isfile(full) and os.access(full, os.X_OK):
            return full
    return None


def run_builtin(cmd):
    global saved_history_index, history, background_jobs
    name = cmd[0]
    out, err = "", ""
    arg_list = cmd[1:]
    if name == "declare":
        if "=" in arg_list[0]:
            name, variable = arg_list[0].split("=")
            valid = (
                name
                and (name[0].isalpha() or name[0] == "_")
                and all(c.isalnum() or c == "_" for c in name[1:])
            )
            if valid:
                os.environ[name] = variable
            else:
                print(f"declare: `{arg_list[0]}': not a valid identifier")
        if "-p" in arg_list:
            p_index = arg_list.index("-p")
            variable = arg_list[p_index + 1]
            if variable in os.environ:
                value = os.environ[variable]
                print(f'declare -- {variable}="{value}"')
            else:
                print(f"declare: {variable}: not found")
    if name == "complete":
        if "-p" in arg_list:
            p_index = arg_list.index("-p")
            command_name = arg_list[p_index + 1]
            if command_name in complete_dict:
                print(f"complete -C '{complete_dict[command_name]}' {command_name}")

            else:
                print(f"complete: {command_name}: no completion specification")
        if "-C" in arg_list:
            c_index = arg_list.index("-C")
            path = arg_list[c_index + 1]
            command_name = arg_list[c_index + 2]
            complete_dict[command_name] = path
        if "-r" in arg_list:
            r_index = arg_list.index("-r")
            command_name = arg_list[r_index + 1]
            complete_dict.pop(command_name)

    if name == "history":
        if "-r" in arg_list:
            try:
                r_index = arg_list.index("-r")
                file_path = arg_list[r_index + 1]
                with open(file_path, "r") as f:
                    history.extend([line.strip() for line in f.readlines()])
            except IndexError:
                sys.stderr.write("file path not included after -r flag\n")
            except FileNotFoundError:
                sys.stderr.write("file doesn't exist\n")
        elif "-w" in arg_list:
            try:
                w_index = arg_list.index("-w")
                file_path = arg_list[w_index + 1]
                with open(file_path, "w") as f:
                    for element in history:
                        f.write(f"{element}\n")
            except IndexError:
                sys.stderr.write("file path not included after -w flag\n")
            except FileNotFoundError:
                sys.stderr.write("file doesn't exist\n")
        elif "-a" in arg_list:
            try:
                a_index = arg_list.index("-a")
                file_path = arg_list[a_index + 1]
                with open(file_path, "a") as f:
                    for element in history[saved_history_index:]:
                        f.write(f"{element}\n")
                saved_history_index = len(history)
            except IndexError:
                sys.stderr.write("file path not included after -a flag\n")
            except FileNotFoundError:
                sys.stderr.write("file doesn't exist\n")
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

    elif name == "echo":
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

    elif name == "jobs":
        total_jobs = len(background_jobs)
        jobs_to_remove = []

        symbols = {}
        for idx, job in enumerate(background_jobs):
            if idx == total_jobs - 1:
                symbols[job["id"]] = "+"
            elif idx == total_jobs - 2:
                symbols[job["id"]] = "-"
            else:
                symbols[job["id"]] = " "

        for job in background_jobs:
            p = job["p"]
            symbol = symbols[job["id"]]
            cmd_str = " ".join(p.args)

            if p.poll() is None:
                status = "Running"
                sys.stdout.write(f"[{job['id']}]{symbol}  {status:<24}{cmd_str} &\n")
            else:
                status = "Done"
                sys.stdout.write(f"[{job['id']}]{symbol}  {status:<24}{cmd_str}\n")
                jobs_to_remove.append(job)

            sys.stdout.flush()

        for job in jobs_to_remove:
            background_jobs.remove(job)

    return out, err


def get_next_job_id():
    existing_ids = {job["id"] for job in background_jobs}
    current_id = 1
    while current_id in existing_ids:
        current_id += 1
    return current_id


def execute_pipeline(pipeline, async_job=False):
    processes = []
    prev_read = None

    for i, original_cmd in enumerate(pipeline):
        r, w = (None, None)
        if i < len(pipeline) - 1:
            r, w = os.pipe()

        ex = extract_redirection(original_cmd)
        cmd = ex["args"]

        stdin = prev_read
        stdout = w
        stderr = sys.stderr

        if ex["stdout"]:
            stdout = open(ex["stdout"], ex["mode"])

        if ex["stderr"]:
            stderr = open(ex["stderr"], ex["mode"])

        if cmd[0] in BUILTINS:
            out, err = run_builtin(cmd)
            if out:
                if stdout is not None:
                    if isinstance(stdout, int):
                        os.write(stdout, out.encode())
                    else:
                        stdout.write(out)
                else:
                    sys.stdout.write(out)
                    sys.stdout.flush()
            if err:
                if stderr != sys.stderr:
                    stderr.write(err)
                else:
                    sys.stderr.write(err)
                    sys.stderr.flush()
        else:
            if not exist_in_path(cmd[0]):
                sys.stderr.write(f"{cmd[0]}: command not found\n")
                sys.stderr.flush()
                if stdin is not None:
                    os.close(stdin)
                if w is not None:
                    os.close(w)
                continue

            fds = [fd for fd in [stdin, stdout] if isinstance(fd, int)]

            p = subprocess.Popen(
                cmd,
                stdin=stdin,
                stdout=stdout if stdout is not None else sys.stdout,
                stderr=stderr,
                pass_fds=fds,
            )
            processes.append(p)

        if stdin is not None:
            os.close(stdin)
        if w is not None:
            os.close(w)

        if ex["stdout"] and not isinstance(stdout, int):
            stdout.close()
        if ex["stderr"] and stderr != sys.stderr:
            stderr.close()

        prev_read = r

    if prev_read is not None:
        os.close(prev_read)

    if async_job:
        for p in processes:
            next_id = get_next_job_id()
            background_jobs.append({"id": next_id, "p": p})
            print(f"[{next_id}] {p.pid}")
    else:
        for p in processes:
            p.wait()


def reap_background_jobs():
    global background_jobs
    still_running = []
    total_jobs = len(background_jobs)

    symbols = {}
    for idx, job in enumerate(background_jobs):
        if idx == total_jobs - 1:
            symbols[job["id"]] = "+"
        elif idx == total_jobs - 2:
            symbols[job["id"]] = "-"
        else:
            symbols[job["id"]] = " "

    for job in background_jobs:
        p = job["p"]

        if p.poll() is None:
            still_running.append(job)
        else:
            symbol = symbols[job["id"]]
            status = "Done"
            cmd_str = " ".join(p.args)

            sys.stdout.write(f"[{job['id']}]{symbol}  {status:<24}{cmd_str}\n")
            sys.stdout.flush()

    background_jobs = still_running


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
            reap_background_jobs()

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

            async_job = False
            if pipeline[-1] and pipeline[-1][-1] == "&":
                async_job = True
                pipeline[-1].pop()
                if not pipeline[-1]:
                    pipeline.pop()

            if not pipeline:
                continue

            if len(pipeline) == 1 and pipeline[0][0] in BUILTINS:
                ex = extract_redirection(pipeline[0])
                out, err = run_builtin(ex["args"])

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
                execute_pipeline(pipeline, async_job)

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
