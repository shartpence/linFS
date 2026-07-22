"""
linfs.py

Linear File System (LinFS)

Library provides support to create the disk.img file and format it (implimted in mkfs.py)

consolidated library after initial attempt
consolidated classes from separate files...

Filesystem library providing:
    - Superblock
    - Allocation Bitmap
    - Directory Entries
    - Directory Blocks
    - Filesystem operations
"""

import struct
import posixpath

############################################################
# Filesystem Constants
############################################################

# ---------- Offsets ----------
ENTRY_TYPE_OFFSET = 0
START_BLOCK_OFFSET = 2
RUN_LENGTH_OFFSET = 4
FILE_SIZE_OFFSET = 6
FILENAME_OFFSET = 10
FILENAME_SIZE = 22


# ---------- Signature ----------

SIGNATURE = b"LINFS01"

# ---------- Disk Layout ----------

DEFAULT_BLOCK_SIZE = 512
DEFAULT_NUM_BLOCKS = 256

SUPERBLOCK_BLOCK = 0
BITMAP_BLOCK = 1
ROOT_DIRECTORY_BLOCK = 2

# ---------- Directory Entries ----------

ENTRY_SIZE = 32
ENTRIES_PER_BLOCK = DEFAULT_BLOCK_SIZE // ENTRY_SIZE

TYPE_UNUSED = 0
TYPE_FILE = 1
TYPE_DIRECTORY = 2

# ---------- Superblock Offsets ----------

SIGNATURE_OFFSET = 0
SIGNATURE_SIZE = 7

VOLUME_NAME_OFFSET = 8
VOLUME_NAME_SIZE = 32

BLOCK_SIZE_OFFSET = 40
NUM_BLOCKS_OFFSET = 42
ROOT_DIRECTORY_OFFSET = 44

############################################################
# Directory Entry
############################################################

class DirectoryEntry:
    """
    Represents one 32-byte directory entry.

    Offset  Size
    -------------------------
      0      2   Entry Type
      2      2   Start Block
      4      2   Run Length
      6      4   File Size
     10     22   Filename
    """

    def __init__(self,
                 entry_type=TYPE_UNUSED,
                 start_block=0,
                 run_length=0,
                 file_size=0,
                 filename=""):

        self.entry_type = entry_type
        self.start_block = start_block
        self.run_length = run_length
        self.file_size = file_size
        self.filename = filename
    
    
    
    #use little endian as was used in FAT
    def pack(self):
        data = bytearray(ENTRY_SIZE)

        # Format numeric metadata (0..9)
        struct.pack_into("<H", data, 0, self.entry_type)
        struct.pack_into("<H", data, 2, self.start_block)
        struct.pack_into("<H", data, 4, self.run_length)
        struct.pack_into("<I", data, 6, self.file_size)

        # Truncate string to max 21 bytes
        name = self.filename.encode("ascii")[:21]

        # Write string bytes starting at offset 10
        # Bytes 10 + len(name) up to offset 31 remain zero-padded (\x00)
        data[10 : 10 + len(name)] = name

        return bytes(data)


    @classmethod
    def unpack(cls, data):
        if len(data) != ENTRY_SIZE:
            raise ValueError("Directory entry must be 32 bytes.")

        entry_type, start_block, run_length, file_size = struct.unpack_from(
            "<HHHI", data, 0
        )

        # Extract up to the first null byte within the 22-byte filename field (offsets 10..31)
        filename = data[10:32].split(b"\x00", 1)[0].decode("ascii")

        return cls(entry_type, start_block, run_length, file_size, filename)

    def is_directory(self):
        #simple add to clean up implimentation
        #replace if entry.entry_type == TYPE_DIRECTORY: with if entry.is_directory(): 
        return self.entry_type == TYPE_DIRECTORY
    
    def is_unused(self):
        return self.entry_type == TYPE_UNUSED

    def is_file(self):
        return self.entry_type == TYPE_FILE

    


    def __str__(self):
        #used (mostly) for debugging
        return (
            f"{self.filename:<22}"
            f" type={self.entry_type}"
            f" start={self.start_block}"
            f" run={self.run_length}"
            f" size={self.file_size}"
        )

############################################################
# Directory Block
############################################################

class DirectoryBlock:
    """
    Represents one 512-byte directory block.

    Each directory block contains exactly 16 directory entries.
    """

    def __init__(self):

        self.entries = [
            DirectoryEntry()
            for _ in range(ENTRIES_PER_BLOCK)
        ]
    def pack(self):
        """
        Convert this directory block into one disk block.
        """

        data = bytearray()

        for entry in self.entries:
            data.extend(entry.pack())

        return bytes(data)
    
    @classmethod
    def unpack(cls, data):

        if len(data) != DEFAULT_BLOCK_SIZE:
            raise ValueError(
                "Directory block must be exactly one block."
            )

        block = cls()

        for i in range(ENTRIES_PER_BLOCK):

            start = i * ENTRY_SIZE
            end = start + ENTRY_SIZE

            block.entries[i] = DirectoryEntry.unpack(
                data[start:end]
            )

        return block
    
    #I LOVE this dunder.  Found it working on this project
    #need to dig in the documenation more about built-in dunders
    def __iter__(self):
        return iter(self.entries)
    
    def __getitem__(self, index):
        return self.entries[index]


    def __setitem__(self, index, value):

        if not isinstance(value, DirectoryEntry):
            raise TypeError(
                "DirectoryBlock only stores DirectoryEntry objects."
            )

        self.entries[index] = value
    def __len__(self):
        return len(self.entries)



    def find_free(self):
        for entry in self.entries:
            if entry.is_unused():
                return entry
        return None
    def find(self, filename):

        for entry in self.entries:

            if entry.is_unused():
                continue

            if entry.filename == filename:
                return entry

        return None

    
    
    def __str__(self):

        lines = []

        for i, entry in enumerate(self.entries):

            lines.append(
                f"{i:2}: {entry}"
            )

        return "\n".join(lines)
    
############################################################
# Allocation Bitmap
############################################################

class Bitmap:
    """
    One-bit-per-block allocation bitmap.
    checks if blocks are allocated
    allocates blocks on write
    frees up blocks on del

    finds single free blocks ->returns
    finds contiguous free clocks (of specified lenght)

    Bit = 1   Allocated
    Bit = 0   Free
    """

    def __init__(self, num_blocks=DEFAULT_NUM_BLOCKS):

        self.num_blocks = num_blocks

        # one bit per block
        self.bitmap = bytearray((num_blocks + 7) // 8)

    
    def is_allocated(self, block):

        if block >= self.num_blocks:
            raise ValueError("Block out of range.")

        byte = block // 8
        bit = block % 8

        return (self.bitmap[byte] & (1 << bit)) != 0

    def allocate(self, block):

        if block >= self.num_blocks:
            raise ValueError("Block out of range.")

        byte = block // 8
        bit = block % 8

        self.bitmap[byte] |= (1 << bit)

    def free(self, block):

        if block >= self.num_blocks:
            raise ValueError("Block out of range.")

        byte = block // 8
        bit = block % 8

        self.bitmap[byte] &= ~(1 << bit)

    def find_free(self):

        for block in range(self.num_blocks):

            if not self.is_allocated(block):
                return block

        return None
    
    def find_contiguous(self, length):
        """Find 'length' contiguous free blocks.

        Returns starting block number or None.
        """
        run_start = None
        run_length = 0

        for block in range(self.num_blocks):
            if not self.is_allocated(block):
                if run_start is None:
                    run_start = block
                run_length += 1
                if run_length == length:
                    return run_start
            else:
                run_start = None
                run_length = 0

        return None

    def pack(self):

        data = bytearray(DEFAULT_BLOCK_SIZE)

        data[:len(self.bitmap)] = self.bitmap

        return bytes(data)
    
    @classmethod
    def unpack(cls, data, num_blocks=DEFAULT_NUM_BLOCKS):

        bitmap = cls(num_blocks)

        size = (num_blocks + 7) // 8

        bitmap.bitmap[:] = data[:size]

        return bitmap
    
    def __str__(self):

        s = []

        for block in range(self.num_blocks):

            s.append("1" if self.is_allocated(block) else "0")

        return "".join(s)

############################################################
# Superblock
############################################################

class Superblock:

    def __init__(self,
                 volume_name="LinFS",
                 block_size=DEFAULT_BLOCK_SIZE,
                 num_blocks=DEFAULT_NUM_BLOCKS):

        self.signature = SIGNATURE
        self.volume_name = volume_name
        self.block_size = block_size
        self.num_blocks = num_blocks
        self.root_directory = ROOT_DIRECTORY_BLOCK

    def pack(self):

        data = bytearray(DEFAULT_BLOCK_SIZE)

        #
        # Signature
        #

        data[SIGNATURE_OFFSET:
             SIGNATURE_OFFSET + len(self.signature)] = self.signature

        #
        # Volume Name
        #

        name = self.volume_name.encode("ascii")[:VOLUME_NAME_SIZE - 1]

        data[VOLUME_NAME_OFFSET:
             VOLUME_NAME_OFFSET + len(name)] = name

        #
        # Numeric values
        #

        struct.pack_into(
            "<H",
            data,
            BLOCK_SIZE_OFFSET,
            self.block_size)

        struct.pack_into(
            "<H",
            data,
            NUM_BLOCKS_OFFSET,
            self.num_blocks)

        struct.pack_into(
            "<H",
            data,
            ROOT_DIRECTORY_OFFSET,
            self.root_directory)

        return bytes(data)

    @classmethod
    def unpack(cls, data):

        signature = data[
            SIGNATURE_OFFSET:
            SIGNATURE_OFFSET + SIGNATURE_SIZE
        ]

        #tried to run implimentation on wrong disk.img - create handler
        #in case I run on wrong img - send error
        if signature != SIGNATURE:
            raise ValueError("Invalid LinFS signature.")

        volume_name = (
            data[
                VOLUME_NAME_OFFSET:
                VOLUME_NAME_OFFSET + VOLUME_NAME_SIZE
            ]
            .split(b'\0', 1)[0]
            .decode("ascii")
        )

        block_size = struct.unpack_from(
            "<H",
            data,
            BLOCK_SIZE_OFFSET)[0]

        num_blocks = struct.unpack_from(
            "<H",
            data,
            NUM_BLOCKS_OFFSET)[0]

        sb = cls(
            volume_name,
            block_size,
            num_blocks
        )

        sb.root_directory = struct.unpack_from(
            "<H",
            data,
            ROOT_DIRECTORY_OFFSET)[0]

        return sb

    def __str__(self):

        return (
            f"Volume : {self.volume_name}\n"
            f"Blocks : {self.num_blocks}\n"
            f"Size   : {self.block_size}\n"
            f"Root   : {self.root_directory}"
        )

############################################################
# FileSystem
############################################################

class FileSystem:
    

    def __init__(self, disk):
        self.disk = disk
        self.superblock = None
        self.bitmap = None
        self.cwd = ROOT_DIRECTORY_BLOCK
        self.current_path = "/"  # Initialize string path tracker
    

    #needed to support hierachal file paths
    def _resolve_path(self, path):
        """
        Traverses the directory structure to find the parent block and target name.
        Returns a tuple: (parent_block_number, target_filename)
        """
        if path.startswith("/"):
            curr_block = self.superblock.root_directory
            parts = path[1:].split("/")
        else:
            curr_block = self.cwd
            parts = path.split("/")

        parts = [p for p in parts if p != ""]

        if not parts:
            return curr_block, None

        # Traverse all directories except the final target
        for part in parts[:-1]:
            dir_block = self._read_directory(curr_block)
            entry = dir_block.find(part)
            
            if not entry or not entry.is_directory():
                raise ValueError(f"Directory not found in path: {part}")
            
            curr_block = entry.start_block

        return curr_block, parts[-1]


    def mkdir(self, path):
        """Creates a new directory at the specified path."""
        parent_block, name = self._resolve_path(path)
        if not name:
            raise ValueError("Cannot create root directory.")
            
        parent_dir = self._read_directory(parent_block)
        if parent_dir.find(name):
            raise ValueError(f"File or directory '{name}' already exists.")
            
        free_entry = parent_dir.find_free()
        if not free_entry:
            raise ValueError("Target directory is full.")
            
        new_block = self.bitmap.find_free()
        if new_block is None:
            raise ValueError("Disk is out of space.")
            
        self.bitmap.allocate(new_block)
        self._save_bitmap()

        # Update parent directory
        free_entry.entry_type = TYPE_DIRECTORY
        free_entry.start_block = new_block
        free_entry.run_length = 1
        free_entry.filename = name
        self._write_directory(parent_block, parent_dir)

        # Initialize new directory with . and ..
        new_dir = DirectoryBlock()
        new_dir[0] = DirectoryEntry(TYPE_DIRECTORY, new_block, 1, 0, ".")
        new_dir[1] = DirectoryEntry(TYPE_DIRECTORY, parent_block, 1, 0, "..")
        self._write_directory(new_block, new_dir)

    def cd(self, path):
        """Changes the current working directory."""
        if path == "/":
            self.cwd = self.superblock.root_directory
            self.current_path = "/"
            return

        # Resolve the raw block first to ensure the directory actually exists
        target_block, name = self._resolve_path(path)
        
        if not name:
            self.cwd = target_block
            self.current_path = "/"
            return

        parent_dir = self._read_directory(target_block)
        entry = parent_dir.find(name)
        
        if not entry or not entry.is_directory():
            raise ValueError(f"Not a valid directory: {name}")
            
        self.cwd = entry.start_block

        # If traversal succeeded, update the string path
        if path.startswith("/"):
            new_path = path
        else:
            new_path = posixpath.join(self.current_path, path)
        
        # normpath cleanly collapses "dir/../dir" into "dir"
        self.current_path = posixpath.normpath(new_path)
    
    def _read_directory(self, block_number):
        """Read a directory block from disk."""
        data = self.disk.read_block(block_number)
        return DirectoryBlock.unpack(data)


    def _write_directory(self, block_number, directory):
        """Write a directory block to disk."""
        self.disk.write_block(block_number, directory.pack())

    def write_file(self, path, data_bytes):
        """Writes data to a contiguous run of blocks."""
        parent_block, name = self._resolve_path(path)
        parent_dir = self._read_directory(parent_block)
        entry = parent_dir.find(name)

        # Deallocate old blocks if file exists
        if entry and entry.is_file():
            for b in range(entry.start_block, entry.start_block + entry.run_length):
                self.bitmap.free(b)
        elif entry and entry.is_directory():
            raise ValueError(f"Cannot overwrite directory '{name}' with a file.")
        else:
            entry = parent_dir.find_free()
            if not entry:
                raise ValueError("Parent directory is full.")

        # Calculate required blocks
        block_size = self.superblock.block_size
        required_blocks = (len(data_bytes) + block_size - 1) // block_size
        if required_blocks == 0:
            required_blocks = 1  # Minimum 1 block for an empty touched file

        # Find contiguous allocation
        start_block = self.bitmap.find_contiguous(required_blocks)
        if start_block is None:
            raise ValueError(f"Could not find {required_blocks} contiguous free blocks.")

        # Mark blocks allocated
        for i in range(required_blocks):
            self.bitmap.allocate(start_block + i)
        self._save_bitmap()

        # Update metadata
        entry.entry_type = TYPE_FILE
        entry.start_block = start_block
        entry.run_length = required_blocks
        entry.file_size = len(data_bytes)
        entry.filename = name
        self._write_directory(parent_block, parent_dir)

        # Write actual data chunks to disk
        for i in range(required_blocks):
            chunk_start = i * block_size
            chunk = data_bytes[chunk_start : chunk_start + block_size]
            padded_chunk = chunk.ljust(block_size, b'\x00')
            self.disk.write_block(start_block + i, padded_chunk)

    def read_file(self, path):
        """Reads a file entirely from its contiguous blocks."""
        parent_block, name = self._resolve_path(path)
        if not name:
            raise ValueError("Cannot read root directory as a file.")
            
        parent_dir = self._read_directory(parent_block)
        entry = parent_dir.find(name)
        
        if not entry or not entry.is_file():
            raise ValueError(f"File not found: {name}")

        data = bytearray()
        for i in range(entry.run_length):
            data.extend(self.disk.read_block(entry.start_block + i))

        return bytes(data[:entry.file_size])
    
    def rm(self, path):
        """Deletes a file and frees its allocated blocks."""
        parent_block, name = self._resolve_path(path)
        if not name:
            raise ValueError("Cannot delete the root directory.")

        parent_dir = self._read_directory(parent_block)
        entry = parent_dir.find(name)

        if not entry:
            raise ValueError(f"File not found: {name}")

        if entry.is_directory():
            raise ValueError(f"'{name}' is a directory. Use rmdir.")

        # Free the blocks in the bitmap
        for i in range(entry.run_length):
            self.bitmap.free(entry.start_block + i)
        self._save_bitmap()

        # Mark directory entry as unused to remove it from listings
        entry.entry_type = TYPE_UNUSED
        self._write_directory(parent_block, parent_dir)

    def touch(self, path):
        """Creates an empty file. If it exists, does nothing."""
        try:
            # Check if it already exists
            self.read_file(path)
        except ValueError:
            # File doesn't exist, create an empty one (allocates 1 block)
            self.write_file(path, b"")

    def cp(self, src_path, dest_path):
        """Copies a file by reading the source and writing to a new destination."""
        # Leverage our existing contiguous read/write logic
        data = self.read_file(src_path)
        self.write_file(dest_path, data)
    
    def format(self,
            volume_name="LinFS",
            block_size=DEFAULT_BLOCK_SIZE,
            num_blocks=DEFAULT_NUM_BLOCKS):

        #
        # Create filesystem structures
        #

        self.superblock = Superblock(
            volume_name,
            block_size,
            num_blocks
        )

        self.bitmap = Bitmap(num_blocks)

        #
        # Reserve system blocks
        #

        self.bitmap.allocate(SUPERBLOCK_BLOCK)
        self.bitmap.allocate(BITMAP_BLOCK)
        self.bitmap.allocate(ROOT_DIRECTORY_BLOCK)

        #
        # Create root directory
        #

        root = DirectoryBlock()

        root[0] = DirectoryEntry(
            TYPE_DIRECTORY,
            ROOT_DIRECTORY_BLOCK,
            1,
            0,
            "."
        )

        root[1] = DirectoryEntry(
            TYPE_DIRECTORY,
            ROOT_DIRECTORY_BLOCK,
            1,
            0,
            ".."
        )

        #
        # Write filesystem to disk
        #

        self.disk.write_block(
            SUPERBLOCK_BLOCK,
            self.superblock.pack()
        )

        self.disk.write_block(
            BITMAP_BLOCK,
            self.bitmap.pack()
        )

        self._write_directory(
            ROOT_DIRECTORY_BLOCK,
            root
        )

        self.cwd = ROOT_DIRECTORY_BLOCK

    def mount(self):
        """
        Mount an existing LinFS filesystem.
        """
        self.superblock = Superblock.unpack(
            self.disk.read_block(SUPERBLOCK_BLOCK)
        )
        self.bitmap = Bitmap.unpack(
            self.disk.read_block(BITMAP_BLOCK),
            self.superblock.num_blocks
        )
        self.cwd = self.superblock.root_directory
        self.current_path = "/"  # Reset path on mount
    
    def _read_directory(self, block):

        data = self.disk.read_block(block)

        return DirectoryBlock.unpack(data)
    def _write_directory(self, block, directory):

        self.disk.write_block(
            block,
            directory.pack()
        )

    def _load_bitmap(self):

        self.bitmap = Bitmap.unpack(
            self.disk.read_block(BITMAP_BLOCK),
            self.superblock.num_blocks
        )

    def _save_bitmap(self):

        self.disk.write_block(
            BITMAP_BLOCK,
            self.bitmap.pack()
        )
    def print_map(self):
        """Prints a grid visualization of the disk's allocation bitmap."""
        print("\n--- Disk Allocation Bitmap ---")
        print("Legend: [1] Allocated  |  [0] Free")
        
        bitmap_str = str(self.bitmap)
        row_length = 32
        
        # Print a header for the columns
        print("      " + " ".join(f"{i:02}" for i in range(8, 40, 8)))
        print("    " + "-" * 37)

        for i in range(0, len(bitmap_str), row_length):
            row = bitmap_str[i : i + row_length]
            # Break the row into chunks of 8 bits for readability
            chunks = [row[j : j + 8] for j in range(0, len(row), 8)]
            formatted_row = " ".join(chunks)
            
            # Print row index and the formatted chunks
            print(f"{i:03d} | {formatted_row}")
        print("")

    def ls(self):

        directory = self._read_directory(self.cwd)

        print(f"{'Name':22} {'Type':<5} {'Size':>8} {'Blocks'}")
        print("-" * 50)

        for entry in directory:

            if entry.is_unused():
                continue

            kind = "<DIR>" if entry.is_directory() else "FILE"

            print(
                f"{entry.filename:22}"
                f"{kind:6}"
                f"{entry.file_size:8}"
                f"  {entry.run_length}"
            )
    def _current_directory(self):
        return self._read_directory(self.cwd)