import sys
import os


commands =['echo', 'type', 'exit']

def exist_in_path(filename):
    for dir in os.environ["PATH"].split(os.pathsep):
        full_path=os.path.join(dir,filename)
        if os.path.isfile(full_path) and os.access(full_path,os.X_OK):
            return full_path
    return False

def execute_program(command):
    if exist_in_path(command):
        full_path=exist_in_path(command)
        arguments=command.split(' ')[1:]
        os.system(f'{full_path} {' '.join(arguments)}')

        



def main():
    
    while True:
        sys.stdout.write("$ ")
        command = input()
       
        
        if command=="exit":
            break
        elif command.startswith("echo "):
            print(f"{command[5:]}")
        elif command.startswith("type"):
            if command[5:] in commands:
                print(f"{command[5:]} is a shell builtin")
            else:
                if exist_in_path(command[5:]):
                    print(f'{filename} is {full_path}')
                else:
                    print('f{filename}: not found')

                    
        else:
            execute_program(command)

            print(f"{command}: command not found")

    


if __name__ == "__main__":
    main()
