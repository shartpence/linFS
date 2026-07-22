import os


class Disk:

    def __init__(self, diskfile, blocksize, num_blocks=256, create=False):
        self.blocksize = blocksize
        self.num_blocks = num_blocks
        self.blockreads = 0
        self.blockwrites = 0
        self.diskfile = None  # Initialize attribute early to prevent __del__ errors

        # Create or clear image file if requested or missing
        if create or not os.path.exists(diskfile):
            with open(diskfile, "wb") as f:
                f.write(b"\x00" * (blocksize * num_blocks))

        try:
            self.diskfile = open(diskfile, "r+b")
        except IOError:
            raise Exception("Failed to open disk file")

    def __del__(self):
        # Safely close the file if it exists and is open
        if (
            hasattr(self, "diskfile")
            and self.diskfile
            and not self.diskfile.closed
        ):
            self.diskfile.close()

    # Support both snake_case and camelCase calls
    def read_block(self, n):
        return self.readBlock(n)

    def write_block(self, n, data):
        self.writeBlock(n, data)

    def readBlock(self, n):
        self.diskfile.seek(self.blocksize * n)
        data = self.diskfile.read(self.blocksize)
        self.blockreads += 1
        return data

    def writeBlock(self, n, data):
        self.diskfile.seek(self.blocksize * n)
        self.diskfile.write(data)
        self.blockwrites += 1

    def printStats(self):
        print("")
        print("===== Disk usage statistics =====")
        print(f" Total block reads:  {self.blockreads}")
        print(f" Total block writes: {self.blockwrites}")
        print("=================================")
        print("")