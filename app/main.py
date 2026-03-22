import sys
import os
import subprocess

commands = ['echo', 'type', 'exit', 'pwd', 'cd']

def exist_in_path(filename):
    if not filename: return False
    for dir in os.environ["PATH"].split(os.pathsep):
        full_path = os.path.join(dir, filename)
        if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
            return full_path
    return False

def command_parse(command):
   
    command = command.strip()
    if not command:
        return "", ""
    
    if command[0] in ('"', "'"):
        quote = command[0]
        # Split na 2 części po zamykającym cudzysłowie
        parts = command[1:].split(quote, 1)
        name = parts[0]
        args = parts[1].strip() if len(parts) > 1 else ""
        return name, args
    else:
        parts = command.split(' ', 1)
        name = parts[0]
        args = parts[1] if len(parts) > 1 else ""
        return name, args

def parse_arguments(args_str):
    if not args_str:
        return []
    parsed = []
    current = []
    in_single = False
    in_double = False
    escaped = False

    for char in args_str:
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
        line = sys.stdin.readline()
        if not line: break
        command_raw = line.strip()
        if not command_raw: continue

        # 1. Pobieramy nazwę i surowy ciąg argumentów
        program_name, raw_args = command_parse(command_raw)
        
        # 2. Parsujemy argumenty na listę
        arguments = parse_arguments(raw_args)

        if program_name == "exit":
            break
        elif program_name == "cd":
            path = arguments[0] if arguments else os.getenv('HOME')
            if path == '~': path = os.getenv('HOME')
            if os.path.isdir(path):
                os.chdir(path)
            else:
                print(f"cd: {path}: No such file or directory")
        elif program_name == "pwd":
            print(os.getcwd())
        elif program_name == "echo":
            print(" ".join(arguments))
        elif program_name == "type":
            arg = arguments[0] if arguments else ""
            if arg in commands:
                print(f"{arg} is a shell builtin")
            else:
                full_path = exist_in_path(arg)
                if full_path:
                    print(f"{arg} is {full_path}")
                else:
                    print(f"{arg}: not found")
        else:
            full_path = exist_in_path(program_name)
            if full_path:
                subprocess.run([full_path] + arguments)
            else:
                print(f"{program_name}: command not found")

if __name__ == "__main__":
    main()