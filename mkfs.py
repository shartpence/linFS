from disk import Disk
from linfs import FileSystem

BLOCK_SIZE = 512
NUM_BLOCKS = 256

volume = input("Volume Name: ")

disk = Disk(
    "disk.img",
    BLOCK_SIZE,
    NUM_BLOCKS,
    create=True
)

fs = FileSystem(disk)

fs.format(
    volume_name=volume,
    block_size=BLOCK_SIZE,
    num_blocks=NUM_BLOCKS
)

print("LinFS filesystem created.")