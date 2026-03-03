"""Script to create a minimal valid MP4 test fixture using Python only."""
import struct
import os


def write_box(box_type: str, data: bytes = b"") -> bytes:
    size = 8 + len(data)
    return struct.pack(">I", size) + box_type.encode("ascii") + data


def create_minimal_mp4(path: str) -> None:
    # ftyp box
    ftyp_data = b"isom" + struct.pack(">I", 0) + b"isomiso2avc1mp41"
    ftyp = write_box("ftyp", ftyp_data)

    # free box
    free = write_box("free", b"")

    # mdat box
    mdat = write_box("mdat", b"\x00" * 32)

    # mvhd box (version 0)
    mvhd_data = (
        b"\x00\x00\x00\x00"  # version + flags
        + b"\xc3\x03\x8d\x00"  # creation time
        + b"\xc3\x03\x8d\x00"  # modification time
        + struct.pack(">I", 1000)  # time scale
        + struct.pack(">I", 1000)  # duration (1 second)
        + b"\x00\x01\x00\x00"  # preferred rate (1.0)
        + b"\x01\x00"  # preferred volume
        + b"\x00" * 10  # reserved
        # identity matrix
        + b"\x00\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
        + b"\x00\x00\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00"
        + b"\x00\x00\x00\x00\x00\x00\x00\x00\x40\x00\x00\x00"
        + b"\x00" * 24  # pre-defined
        + struct.pack(">I", 2)  # next track ID
    )
    mvhd = write_box("mvhd", mvhd_data)
    moov = write_box("moov", mvhd)

    mp4_data = ftyp + free + mdat + moov
    with open(path, "wb") as f:
        f.write(mp4_data)
    print(f"Created: {path} ({len(mp4_data)} bytes)")


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(__file__), "sample_video.mp4")
    create_minimal_mp4(out)
