import sys
import os
import subprocess

# Lista wbudowanych komend
BUILTINS = ["echo", "type", "exit", "pwd", "cd"]


def exist_in_path(filename):
    if not filename:
        return False
    for path_dir in os.environ["PATH"].split(os.pathsep):
        full_path = os.path.join(path_dir, filename)
        if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
            return full_path
    return False


def print_result(arguments, result):
    print(arguments)
    print(result)
    if ">" in arguments or "1>" in arguments:
        with open(arguments[-1], "w") as f:
            f.write(str(" ".join(arguments[:-2])))
    else:
        sys.stdout.write(str(result))
        sys.stdout.flush()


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
    while True:
        sys.stdout.write("$ ")
        sys.stdout.flush()
        try:
            line = input().strip()
        except EOFError:
            break
        parts = parse_command(line)
        if not parts:
            continue
        program_name = parts[0]
        arguments = parts[1:]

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
            print_result(arguments, os.getcwd())
        elif program_name == "echo":
            result = " ".join(arguments)
            print_result(arguments, result)
        elif program_name == "type":
            if not arguments:
                continue
            arg = arguments[0]
            if arg in BUILTINS:
                print_result(arguments, f"{arg} is a shell builtin")
            else:
                path = exist_in_path(arg)
                if path:
                    print_result(arguments, f"{arg} is {path}")
                else:
                    print(f"{arg}: not found")
        else:
            full_path = exist_in_path(program_name)
            if full_path:
                if ">" in arguments:
                    idx = arguments.index(">")
                    real_args = arguments[:idx]
                else:
                    real_args = arguments
                result = subprocess.run(
                    [program_name] + real_args, capture_output=True, text=True
                )
                print_result(arguments, result.stdout)
            else:
                print(f"{program_name}: command not found")


if __name__ == "__main__":
    main()
