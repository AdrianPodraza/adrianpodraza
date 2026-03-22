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
    parts=command.split(' ')
    program_name=parts[0]
    full_path = exist_in_path(program_name)
    if full_path:
        arguments = parse_arguments(command)
        subprocess.run([program_name] + arguments)
def parse_arguments(command):
    parts = command.split(' ', maxsplit=1)
    if len(parts) < 2:
        return []
        
    arguments = parts[1]
    in_double_quotes = False
    in_single_quotes = False
    is_escaped = False
    cur_argument = ''
    parsed_arguments = []
    
    for char in arguments:
        
        if char=="\\" and not in_single_quotes and not is_escaped:
            if in_double_quotes and char in escape_characters:
                is_escaped=True
                continue
            is_escaped=True
            continue
        if is_escaped and not in_single_quotes:
            cur_argument+=char
            is_escaped=False
            continue
        if char=="'" and in_double_quotes:
            cur_argument+=char
            continue
        if char == "'":
            in_single_quotes  = not in_single_quotes 
            continue
        if char=='"' and in_single_quotes:
            cur_argument+=char
            continue
        if char=='"':
            in_double_quotes=not in_double_quotes
            continue
        if char == " " and(not in_single_quotes and not in_double_quotes) :
            if cur_argument:
                parsed_arguments.append(cur_argument)
                cur_argument = ''
            continue
        cur_argument += char
    if cur_argument:
        parsed_arguments.append(cur_argument)
        
    return parsed_arguments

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
