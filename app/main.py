import readline
import sys
import os
import subprocess

# Lista wbudowanych komend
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
        if arguments[i] == ">" or arguments[i] == "1>":
            extracted_arguments["stdout"] = arguments[i + 1]
            i += 2
            continue
        elif arguments[i] == "2>":
            extracted_arguments["stderr"] = arguments[i + 1]
            i += 2
            continue
        elif arguments[i] == ">>" or arguments[i] == "1>>":
            extracted_arguments["stdout"] = arguments[i + 1]
            extracted_arguments["mode"] = "a"
            i += 2
            continue
        elif arguments[i] == "2>>":
            extracted_arguments["stderr"] = arguments[i + 1]
            extracted_arguments["mode"] = "a"
            i += 2
            continue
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
        else:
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


def print_result(output, error, redirect_file=None, redirect_file_err=None, mode="w"):
    if redirect_file:
        with open(redirect_file, mode) as f:
            f.write(output)
    else:
        sys.stdout.write(output)
        sys.stdout.flush()
    if redirect_file_err:
        with open(redirect_file_err, mode) as f:
            f.write(error)
    else:
        sys.stderr.write(error)
        sys.stderr.flush()


def parse_command(command_str):

    if not command_str:
        return []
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


def execute_command(cmd_parts):
    # 1. Wyciągamy przekierowania
    # Zakładamy, że cmd_parts to np. ['echo', 'hello', '>', 'file.txt']
    extracted = extract_redirection(cmd_parts)
    args = extracted["args"]
    program_name = args[0] if args else None

    if not program_name:
        return

    # Przygotowujemy zmienne na wynik
    result_out, result_err = "", ""
    redirect_out = extracted["stdout"]
    redirect_err = extracted["stderr"]
    mode = extracted["mode"]

    # 2. Logika Builtins
    if program_name == "exit":
        sys.exit(0)

    elif program_name == "cd":
        path = args[1] if len(args) > 1 else os.getenv("HOME")
        if path == "~":
            path = os.getenv("HOME")
        try:
            os.chdir(path)
        except FileNotFoundError:
            print(f"cd: {path}: No such file or directory")
        return  # cd nie wypisuje nic do print_result zazwyczaj

    elif program_name == "pwd":
        result_out = os.getcwd() + "\n"

    elif program_name == "echo":
        result_out = " ".join(args[1:]) + "\n"

    elif program_name == "type":
        arg = args[1] if len(args) > 1 else ""
        if arg in BUILTINS:
            result_out = f"{arg} is a shell builtin\n"
        else:
            path = exist_in_path(arg)
            if path:
                result_out = f"{arg} is {path}\n"
            else:
                result_err = f"{arg}: not found\n"

    # 3. Logika Komend Zewnętrznych
    else:
        full_path = exist_in_path(program_name)
        if full_path:
            # Używamy run dla pojedynczych komend (prościej)
            res = subprocess.run(args, capture_output=True, text=True)
            result_out, result_err = res.stdout, res.stderr
        else:
            print(f"{program_name}: command not found")
            return

    # 4. Wyświetlenie/Przekierowanie wyniku
    print_result(result_out, result_err, redirect_out, redirect_err, mode)


def execute_pipeline(pipeline):
    cmd_args1 = pipeline[0]
    cmd_args2 = pipeline[1]

    p1 = subprocess.Popen(
        cmd_args1, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1
    )
    p2 = subprocess.Popen(
        cmd_args2,
        stdin=p1.stdout,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    p1.stdout.close()
    try:
        stdout = p2.stdout.read()
        stderr = p2.stderr.read()
        p2.wait()
        if p1.poll() is None:
            p1.kill()
        p1.wait()
        print_result(stdout, stderr)
    except Exception as e:
        if p1.poll() is None:
            p1.kill()
        if p2.poll() is None:
            p2.kill()


def main():
    readline.parse_and_bind("tab: complete")
    readline.set_completer(complete)
    readline.set_completer_delims(" \t\n")
    while True:
        try:
            line = input("$ ")
            line = line.strip()
        except EOFError:
            break

        pipeline = parse_command(line)
        if len(pipeline) == 1:
            execute_command(pipeline[0])

        else:
            execute_pipeline(pipeline)


if __name__ == "__main__":
    main()
