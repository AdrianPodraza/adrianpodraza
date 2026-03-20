import sys
import os
import subprocess


commands =['echo', 'type', 'exit']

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
        full_path=exist_in_path(command)
        arguments=command.split(' ')[1:]
        subprocess.run([program_name]+arguments, executable=full_path)


        



def main():
    
    while True:
        sys.stdout.write("$ ")
        command = input()
        parts=command.split(' ')
        program_name=parts[0]
       
        
        if command=="exit":
            break
        elif command.startswith("echo "):
            print(f"{command[5:]}")
        elif command.startswith("type"):
            if command[5:] in commands:
                print(f"{command[5:]} is a shell builtin")
            else:
                if exist_in_path(program_name):
                    print(f'{filename} is {full_path}')
                else:
                    print('f{filename}: not found')

                    
        else:
            if(exist_in_path(program_name)):
                execute_program(command)
            else:
                print(f"{command}: command not found")

    


if __name__ == "__main__":
    main()
