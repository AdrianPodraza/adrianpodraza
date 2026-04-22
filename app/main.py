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


ALL_COMMANDS = sorted(list(set(BUILTINS) | set(get_path_executables())))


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


def complete(text, state):
    full_line = readline.get_line_buffer()
    full_line_parts = full_line.split(" ")
    last_part = full_line_parts[-1]

    # Określamy katalog, w którym szukamy
    if "/" in last_part:
        sub_dir = os.path.dirname(last_part)
        target_dir = os.path.join(os.getcwd(), sub_dir)
        # Prefiks, który musimy dodać do wyników, żeby readline wiedziało,
        # że uzupełniamy ścieżkę, a nie samo słowo (np. "banana/pear/")
        path_prefix = sub_dir + "/"
    else:
        target_dir = os.getcwd()
        path_prefix = ""

    # Pobieramy pliki i dodajemy im prefiks ścieżki
    try:
        files = [path_prefix + file for file in os.listdir(target_dir)]
    except FileNotFoundError:
        files = []

    matches = []
    if text == "":
        matches = ALL_COMMANDS
    elif len(full_line_parts) < 2:
        matches = [x for x in ALL_COMMANDS if x.startswith(text)]
    else:
        # Porównujemy tekst z plikami (które mają już doklejone foldery)
        matches = [x for x in files if x.startswith(text)]

        # DODATEK DLA FOLDERÓW: jeśli to folder, dodaj '/', jeśli plik, dodaj spację
        matches = [x + "/" if os.path.isdir(x) else x + " " for x in matches]

    if state >= len(matches):
        return None

    return matches[state]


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

    parsed = []
    current = []
    in_single = False
    in_double = False
    escaped = False

    for char in command_str:
        if escaped:
            current.append(char)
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
        if char == " " and not in_single and not in_double:
            if current:
                parsed.append("".join(current))
                current = []
            continue
        current.append(char)

    if current:
        parsed.append("".join(current))
    return parsed


def main():
    readline.parse_and_bind("tab: complete")
    readline.set_completer(complete)
    readline.set_completer_delims(" \t\n")
    while True:
        line = input("$ ")
        try:
            line = line.strip()
        except EOFError:
            break
        parts = parse_command(line)
        if not parts:
            continue
        program_name = parts[0]
        arguments = parts[1:]
        extracted_arguments = extract_redirection(arguments)
        redirect_file_out = extracted_arguments["stdout"]
        redirect_file_err = extracted_arguments["stderr"]
        arguments = extracted_arguments["args"]
        mode = extracted_arguments["mode"]
        error, result = "", ""
        if program_name == "exit":
            break

        elif program_name == "cd":
            path = arguments[0] if arguments else os.getenv("HOME")
            if path == "~":
                path = os.getenv("HOME")
            if os.path.isdir(path):
                os.chdir(path)
            else:
                print(f"cd: {path}: No such file or directory")

        elif program_name == "pwd":
            result = os.getcwd() + "\n"
            print_result(result, error, redirect_file_out, redirect_file_err, mode)
        elif program_name == "echo":
            result = " ".join(arguments) + "\n"
            print_result(result, error, redirect_file_out, redirect_file_err, mode)
        elif program_name == "type":
            if not arguments:
                continue
            arg = arguments[0]
            if arg in BUILTINS:
                result = f"{arg} is a shell builtin\n"
            else:
                path = exist_in_path(arg)
                if path:
                    result = f"{arg} is {path}\n"
                else:
                    error = f"{arg}: not found\n"
            print_result(result, error, redirect_file_out, redirect_file_err, mode)
        else:
            full_path = exist_in_path(program_name)
            if full_path:
                result = subprocess.run(
                    [program_name] + arguments, capture_output=True, text=True
                )
                print_result(
                    result.stdout,
                    result.stderr,
                    redirect_file_out,
                    redirect_file_err,
                    mode,
                )
            else:
                print(f"{program_name}: command not found")


if __name__ == "__main__":
    main()
