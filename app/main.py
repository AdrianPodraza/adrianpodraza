import sys
import os


commands =['echo', 'type', 'exit']

def exist_in_path(filename):
    for dir in os.environ["PATH"].split(os.pathsep):
        full_path=os.path.join(dir,filename)
        if os.path.isfile(full_path) and os.access(full_path,os.X_OK):
            return f'{filename} is {full_path}'
    return f'{filename}: not found'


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
                print(exist_in_path(command[5:]))
                    
        else:

            print(f"{command}: command not found")

    


if __name__ == "__main__":
    main()
