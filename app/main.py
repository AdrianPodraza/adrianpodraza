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

    if is_command_context:
        matches = [c for c in ALL_COMMANDS if c.startswith(text)]
        if state < len(matches):
            return matches[state] + " "
        return None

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
        # Obsługa wbudowanej komendy 'jobs' do podglądu tła
        clean_background_jobs()
        for idx, p in enumerate(background_jobs):
            print(f"[{idx + 1}] Running\t\tPID: {p.pid}")

    return out, err


def run_external(cmd, input_data, async_job):
    # Usunięto błąd z deadlockiem na stderr przekierowując do sys.stderr
    p = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE if input_data else None,
        stdout=subprocess.PIPE,
        stderr=sys.stderr,
        text=True,
    )
    if async_job:
        background_jobs.append(p)
        print(f"[{len(background_jobs)}] {p.pid}")
        return "", ""
    return p.communicate(input_data)


def execute_command(cmd, async_job=False):
    ex = extract_redirection(cmd)
    args = ex["args"]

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


def execute_pipeline(pipeline, async_job=False):
    processes = []
    prev_read = None

    for i, original_cmd in enumerate(pipeline):
        r, w = (None, None)
        if i < len(pipeline) - 1:
            r, w = os.pipe()

        # Obsługa przekierowań dla każdego członu potoku
        ex = extract_redirection(original_cmd)
        cmd = ex["args"]

        # Konfiguracja strumieni wejścia/wyjścia
        stdin = prev_read
        stdout = w

        # Jeśli dla danej komendy jawnie ustawiono przekierowanie pliku
        if ex["stdout"]:
            # Nadpisujemy potok plikiem docelowym (zazwyczaj na końcu potoku)
            stdout = open(ex["stdout"], ex["mode"])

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
                sys.stderr.write(err)
                sys.stderr.flush()
        else:
            # Tworzymy listę deskryptorów dla bezpiecznego przekazania do Popen
            fds = [fd for fd in [stdin, stdout] if isinstance(fd, int)]

            p = subprocess.Popen(
                cmd,
                stdin=stdin,
                stdout=stdout if stdout is not None else sys.stdout,
                stderr=sys.stderr,  # Przekierowanie do sys.stderr zapobiega deadlockom bufora
                pass_fds=fds,
            )
            processes.append(p)

        # Ważne: Zamykamy kopie deskryptorów w procesie rodzica natychmiast!
        if stdin is not None:
            os.close(stdin)
        if w is not None:
            os.close(w)

        if ex["stdout"] and not isinstance(stdout, int):
            stdout.close()

        prev_read = r

    if prev_read is not None:
        os.close(prev_read)

    # --- POPRAWKA WAIT / ASYNC ---
    if async_job:
        for p in processes:
            background_jobs.append(p)
        if processes:
            print(f"[{len(background_jobs)}] {processes[-1].pid}")
    else:
        # Pętla oczekiwania wyciągnięta CAŁKOWICIE poza pętlę tworzącą potok!
        for p in processes:
            p.wait()


def clean_background_jobs():
    """Czyszczenie procesów zombie z tła, które już skończyły pracę."""
    global background_jobs
    still_running = []
    for p in background_jobs:
        if p.poll() is None:
            still_running.append(p)
        else:
            print(f"\n[{background_jobs.index(p) + 1}]+ Done\t\tPID: {p.pid}")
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
            # Przed wyświetleniem promptu sprawdź stan procesów w tle
            clean_background_jobs()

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

            # --- GLOBALNA DETEKCJA ZNAKU '&' ---
            # Sprawdzamy czy ostatni element ostatniej komendy to '&'
            async_job = False
            if pipeline[-1] and pipeline[-1][-1] == "&":
                async_job = True
                pipeline[-1].pop()  # Usuwamy '&' z argumentów komendy
                if not pipeline[-1]:  # Jeśli komenda została pusta, usuń ją z potoku
                    pipeline.pop()

            if not pipeline:
                continue

            if len(pipeline) == 1:
                ex = extract_redirection(pipeline[0])
                out, err = execute_command(pipeline[0], async_job)

                # Przekierowania dla komend pojedynczych (niebędących w tle)
                if not async_job:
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
                # Wywołanie potoku z informacją czy ma działać w tle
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
