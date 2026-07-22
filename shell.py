from disk import Disk
from linfs import FileSystem
import shlex

BLOCK_SIZE = 512
NUM_BLOCKS = 256
DISK_FILE = "disk.img"

def main():
    disk = Disk(DISK_FILE, blocksize=BLOCK_SIZE, num_blocks=NUM_BLOCKS, create=False)
    fs = FileSystem(disk)
    
    try:
        fs.mount()
        print("LinFS mounted successfully.")
    except Exception as e:
        print(f"Error mounting disk: {e}. Try running mkfs.py first.")
        return

    while True:
        try:
            # for debug - used raw block number as a basic prompt indicator 
            # hierarchal paths weren't working - implimented shlex libray
            cmd_input = input(f"LinFS [{fs.current_path}]> ").strip()
            if not cmd_input:
                continue
                
            parts = shlex.split(cmd_input)
            cmd = parts[0].lower()
            args = parts[1:]

            if cmd in ("exit", "quit"):
                break
            elif cmd == "help":
                print("\n--- LinFS Command Reference ---")
                print(f"{'Command':<25} {'Description'}")
                print("-" * 65)
                print(f"{'ls':<25} List files and directories in the current path.")
                print(f"{'cd <path>':<25} Change the current working directory.")
                print(f"{'mkdir <path>':<25} Create a new directory at the specified path.")
                print(f"{'touch <path>':<25} Create an empty file.")
                print(f"{'write <path> <text>':<25} Write text data to a file (allocates contiguous blocks).")
                print(f"{'read <path>':<25} Read and display the contents of a file.")
                print(f"{'cp <src> <dest>':<25} Copy a file to a new location.")
                print(f"{'rm <path>':<25} Delete a file and free its blocks.")
                print(f"{'stats':<25} Print disk operational statistics (reads/writes).")
                print(f"{'map':<25} Display a grid visualization of the allocation bitmap.")
                print(f"{'help':<25} Display this help message.")
                print(f"{'exit / quit':<25} Exit the LinFS shell.\n")
            elif cmd == "ls":
                fs.ls()
            # ... (rest of your commands remain the same)
            elif cmd == "ls":
                fs.ls()
            elif cmd == "cd":
                if args:
                    fs.cd(args[0])
                else:
                    print("Usage: cd <path>")
            elif cmd == "map":
                #Initially used for debugging, (bit map wasn't updating)
                #left in an active 
                fs.print_map()
            elif cmd == "mkdir":
                if args:
                    fs.mkdir(args[0])
                else:
                    print("Usage: mkdir <path>")
            elif cmd == "write":
                if len(args) >= 2:
                    fs.write_file(args[0], args[1].encode('utf-8'))
                    print(f"Wrote {len(args[1])} bytes to {args[0]}")
                else:
                    print("Usage: write <path> <text_data>")
            elif cmd == "read":
                if args:
                    data = fs.read_file(args[0])
                    print(data.decode('utf-8', errors='replace'))
                else:
                    print("Usage: read <path>")
            elif cmd == "touch":
                if args:
                    fs.touch(args[0])
                else:
                    print("Usage: touch <path>")
            elif cmd in ("rm", "delete"):
                if args:
                    fs.rm(args[0])
                else:
                    print("Usage: rm <path>")
            elif cmd in ("cp", "copy"):
                if len(args) == 2:
                    fs.cp(args[0], args[1])
                else:
                    print("Usage: cp <src_path> <dest_path>")
            elif cmd == "stats":
                disk.printStats()
            else:
                print(f"Unknown command: {cmd}")

        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    main()