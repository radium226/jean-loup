"""Reads and writes the registers of an I2C device, with the only call of the kernel which is needed."""

import ctypes
import os
import time
from fcntl import ioctl
from pathlib import Path
from types import TracebackType
from typing import Self

# From linux/i2c-dev.h and linux/i2c.h
I2C_SLAVE = 0x0703
I2C_SMBUS = 0x0720
I2C_SMBUS_WRITE = 0
I2C_SMBUS_READ = 1
I2C_SMBUS_BYTE_DATA = 2
I2C_SMBUS_BLOCK_MAX = 32

# The PiSugar sometimes misses a call, and replies to the next one
ATTEMPT_COUNT = 3
RETRY_DELAY = 0.05  # In seconds


class _SMBusData(ctypes.Union):
    _fields_ = (
        ("byte", ctypes.c_uint8),
        ("word", ctypes.c_uint16),
        ("block", ctypes.c_uint8 * (I2C_SMBUS_BLOCK_MAX + 2)),
    )


class _SMBusCall(ctypes.Structure):
    _fields_ = (
        ("read_write", ctypes.c_uint8),
        ("command", ctypes.c_uint8),
        ("size", ctypes.c_uint32),
        ("data", ctypes.POINTER(_SMBusData)),
    )


class I2CDevice:
    def __init__(self, bus: int, address: int) -> None:
        self.bus_file_path = Path(f"/dev/i2c-{bus}")
        self.address = address
        self.descriptor = -1

    def __enter__(self) -> Self:
        self.descriptor = os.open(self.bus_file_path, os.O_RDWR | os.O_CLOEXEC)
        try:
            ioctl(self.descriptor, I2C_SLAVE, self.address)
        except OSError:
            os.close(self.descriptor)
            raise
        return self

    def __exit__(self, _type: type[BaseException] | None, _: BaseException | None, _tb: TracebackType | None) -> None:
        os.close(self.descriptor)

    def read(self, register: int) -> int:
        data = _SMBusData()
        self._call(I2C_SMBUS_READ, register, data)
        return data.byte

    def write(self, register: int, value: int) -> None:
        self._call(I2C_SMBUS_WRITE, register, _SMBusData(byte=value))

    def _call(self, read_write: int, register: int, data: _SMBusData) -> None:
        call = _SMBusCall(read_write, register, I2C_SMBUS_BYTE_DATA, ctypes.pointer(data))
        for attempt in range(1, ATTEMPT_COUNT + 1):
            try:
                ioctl(self.descriptor, I2C_SMBUS, call)
            except OSError:
                if attempt == ATTEMPT_COUNT:
                    raise
                time.sleep(RETRY_DELAY)
            else:
                return
