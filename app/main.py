import sys
import os
import subprocess


commands =['echo', 'type', 'exit','pwd','cd']
escape_characters=['"','\\','$','`','<newline>']

def exist_in_path(filename):
    for dir in os.environ["PATH"].split(os.pathsep):
        full_path=os.path.join(dir,filename)
        if os.path.isfile(full_path) and os.access(full_path,os.X_OK):
            return full_path
    return False

def execute_program(command):
    if command[0]=='"' or command[0]=="'":
        quote_char=command[0]
        end_quote_index=command.find(quote_char,1)
        if end_quote_index==-1:
            print(f"Error: unmatched {quote_char}")
            return
        program_name=command[1:end_quote_index]
        remaining_command=command[end_quote_index+1:].strip()
    else:
        parts=command.split(' ')
        program_name=parts[0]
    full_path = exist_in_path(program_name)
    if full_path:
        arguments = parse_arguments(command)
        subprocess.run([program_name] + arguments)
def parse_arguments(command):
    parts = command.split(" ", 1)
    if len(parts) < 2:
        return []

    args_str = parts[1]

    parsed = []
    current = []

    in_single = False
    in_double = False
    escaped = False

    for char in args_str:
        # Escape handling
        if escaped:
            current.append(char)
            escaped = False
            continue

        if char == "\\" and not in_single:
            escaped = True
            continue

        # Quote handling
        if char == "'" and not in_double:
            in_single = not in_single
            continue

        if char == '"' and not in_single:
            in_double = not in_double
            continue

        # Separator (space outside quotes)
        if char == " " and not in_single and not in_double:
            if current:
                parsed.append("".join(current))
                current = []
            continue

        # Default case
        current.append(char)

    if current:
        parsed.append("".join(current))

    return parsed

def main():
    while True:
        sys.stdout.write("$ ")
        command = input()
        parts=command.split()
        program_name=parts[0]
        arguments=parse_arguments(command)
        if command=="exit":
            break
        
        elif program_name=="cd":
            if os.path.isdir(arguments[0]):
                os.chdir(arguments[0])
            else:
                if arguments[0]=='~':
                    os.chdir(os.getenv('HOME'))
                else:
                    print(f"cd: {arguments[0]}: No such file or directory ")
        elif program_name == "pwd":
            print(os.getcwd())

        elif program_name== "echo":
                print(f"{' '.join(arguments)}")
        elif program_name=="type":
            arg = command[5:].strip()
            if arg in commands:
                print(f"{arg} is a shell builtin")
            else:
                full_path = exist_in_path(arg)
                if full_path:
                    print(f"{arg} is {full_path}")
                else:
                    print(f"{arg}: not found")         
        else:
            if exist_in_path(program_name):
                execute_program(command)
            else:
                print(f"{command}: command not found")

    


if __name__ == "__main__":
    main()
