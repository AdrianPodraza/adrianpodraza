import sys
import os
import subprocess


commands =['echo', 'type', 'exit','pwd','cd']

def exist_in_path(filename):
    for dir in os.environ["PATH"].split(os.pathsep):
        full_path=os.path.join(dir,filename)
        if os.path.isfile(full_path) and os.access(full_path,os.X_OK):
            return full_path
    return False

def execute_program(command):
    parts=command.split(' ')
    program_name=parts[0]
    if exist_in_path(program_name):
        full_path=exist_in_path(program_name)
        arguments=command.split(' ')[1:]
        subprocess.run([program_name] + arguments, executable=full_path)
def parse_arguments(command):
    parts = command.split(' ', maxsplit=1)
    if len(parts) < 2:
        return []
        
    arguments = parts[1]
    in_quotes = False
    cur_argument = ''
    parsed_arguments = []
    
    for char in arguments:
        # 1. Wejście w cudzysłów
        if char == "'" and not in_quotes:
            in_quotes = True
            continue # Nie resetujemy cur_argument!
            
        # 2. Wyjście z cudzysłowu
        if char == "'" and in_quotes:
            in_quotes = False
            continue # Nie dodajemy do listy jeszcze! Czekamy na spację.
            
        # 3. Spacja poza cudzysłowami - to tutaj kończymy argument
        if char == " " and not in_quotes:
            if cur_argument:
                parsed_arguments.append(cur_argument)
                cur_argument = ''
            continue
            
        # 4. Dodawanie znaków (liter LUB spacji wewnątrz cudzysłowu)
        cur_argument += char
    
    # Dodanie ostatniego argumentu
    if cur_argument:
        parsed_arguments.append(cur_argument)
        
    return parsed_arguments

# Test, który pokazałeś:
print(parse_arguments("echo 'hello     ' script shell 'test world'example"))
# Wynik: ['hello     ', 'script', 'shell', 'test worldexample']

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
