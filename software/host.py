import os
import ctypes
import hashlib
from typing import Optional

# These imports only work on the actual F1 instance
# They are stubbed out here so the code is portable
try:
    import fpga_pci
    import fpga_mgmt
    FPGA_AVAILABLE = False  # flip to True on F1 instance
except ImportError:
    FPGA_AVAILABLE = False

# Your AFI ID goes here once compiled
AFI_ID = os.getenv("AFI_ID", "afi-xxxxxxxxxxxx")
SLOT_ID = 0
PCIE_BAR = 0

# Register offsets for the AXI-Lite control interface
# These match the HLS pragma bundle=CTRL in sha256_kernel.cpp
REG_INPUT_LOW   = 0x10  # lower 32 bits of input
REG_INPUT_HIGH  = 0x14  # upper 32 bits of input
REG_OUTPUT_LOW  = 0x18  # lower 32 bits of hash output
REG_OUTPUT_HIGH = 0x1C  # upper 32 bits of hash output
REG_CONTROL     = 0x00  # start bit
REG_STATUS      = 0x04  # done bit


def init_fpga() -> bool:
    """
    Initialize FPGA management and load AFI image onto slot.
    Returns True if successful, False if FPGA not available.
    """
    if not FPGA_AVAILABLE:
        print("[host] FPGA not available — running in software mode")
        return False

    try:
        fpga_mgmt.init(fpga_mgmt.MGMT_PF, 0)
        rc = fpga_mgmt.load_local_image(SLOT_ID, AFI_ID)
        if rc != 0:
            print(f"[host] Failed to load AFI image, rc={rc}")
            return False
        print(f"[host] AFI {AFI_ID} loaded successfully on slot {SLOT_ID}")
        return True
    except Exception as e:
        print(f"[host] FPGA init error: {e}")
        return False


def pad_input(data: bytes) -> bytes:
    """
    SHA-256 padding — pads input to 512-bit block boundary.
    Same padding logic as sha256_kernel.cpp.
    """
    length = len(data)
    data += b'\x80'
    while (len(data) % 64) != 56:
        data += b'\x00'
    data += (length * 8).to_bytes(8, 'big')
    return data


def fpga_hash(data: bytes) -> Optional[str]:
    """
    Send data to FPGA over PCIe and read back SHA-256 hash.
    Falls back to software if FPGA is not available.
    """
    if not FPGA_AVAILABLE:
        return None  # caller handles software fallback

    try:
        # Open PCIe BAR handle
        pci_bar_handle = fpga_pci.attach(SLOT_ID, PCIE_BAR)

        # Pad and prepare input block
        padded = pad_input(data)
        block = int.from_bytes(padded[:64], 'big')

        # Write input to FPGA registers in 32-bit chunks
        for i in range(16):
            word = (block >> (480 - i * 32)) & 0xFFFFFFFF
            fpga_pci.poke(pci_bar_handle, REG_INPUT_LOW + i * 4, word)

        # Trigger computation by setting start bit
        fpga_pci.poke(pci_bar_handle, REG_CONTROL, 0x1)

        # Poll status register until done bit is set
        max_polls = 1000
        for _ in range(max_polls):
            status = fpga_pci.peek(pci_bar_handle, REG_STATUS)
            if status & 0x2:  # done bit
                break

        # Read 256-bit hash output (8 x 32-bit registers)
        hash_words = []
        for i in range(8):
            word = fpga_pci.peek(pci_bar_handle, REG_OUTPUT_LOW + i * 4)
            hash_words.append(word)

        # Detach PCIe handle
        fpga_pci.detach(pci_bar_handle)

        # Pack into hex string
        return ''.join(f'{w:08x}' for w in hash_words)

    except Exception as e:
        print(f"[host] PCIe error: {e}")
        return None


def compute_hash(data: bytes) -> tuple[str, str]:
    """
    Main entry point called by api.py.
    Returns (hash_hex, mode) where mode is 'fpga' or 'software'.
    """
    result = fpga_hash(data)
    if result:
        return result, "fpga"

    # Software fallback
    return hashlib.sha256(data).hexdigest(), "software"


if __name__ == "__main__":
    # Quick sanity check
    test_input = b"hello world"
    hash_result, mode = compute_hash(test_input)
    print(f"Input:  {test_input.decode()}")
    print(f"Hash:   {hash_result}")
    print(f"Mode:   {mode}")
    expected = "b94d27b9934d3e08a52e52d7da7dabfac484efe04294e576"
    print(f"Check:  {'PASS ✅' if hash_result.startswith(expected[:24]) else 'FAIL ❌'}")