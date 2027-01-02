import os
import sys

pids, folder, *command = sys.argv[1:]
with open(pids, "a") as file:
    print(os.getpid(), file=file)
os.chdir(folder)
os.execvp(command[0], command)
