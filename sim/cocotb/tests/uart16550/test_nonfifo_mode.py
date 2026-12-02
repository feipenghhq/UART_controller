# -------------------------------------------------------------------
# Copyright 2025 by Heqing Huang (feipenghhq@gamil.com)
# -------------------------------------------------------------------
#
# Project: UART Controller
# Author: Heqing Huang
# Date Created: 12/01/2026
#
# -------------------------------------------------------------------
# Test the UART16550 non-FIFO mode
# - Default configuration
#   - 8 bit data
#   - no parity
#   - 1 stop bit
# -------------------------------------------------------------------

import random
import sys
from pathlib import Path

COCOTB_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COCOTB_ROOT / "tb"))
sys.path.insert(0, str(COCOTB_ROOT / "bfm"))

import cocotb
from APBUart16550BFM import APBUart16550BFM, Reg
from cocotb.triggers import Timer
from UartConfig import UartConfig

#--------------------------------------
# Common function
#--------------------------------------

async def uart_send_one_data(uart16550):
    """
    Send one data to DUT through UART
    """
    data = random.randint(0, 0xFF)
    await uart16550.uart.send(data)
    return data

async def check_reg(uart16550, reg, expected, mask):
    data, rsp = await uart16550.apb.apb_read(reg)
    assert rsp == 0, f"{reg.name}: APB access failed"
    if data & mask != expected & mask:
        raise ValueError(f"Register [{reg}] check failed: Expected: {expected & mask} .Actual: {data & mask}")

#--------------------------------------
# LSR
#--------------------------------------

@cocotb.test()
async def test_LSR_empty(dut):
    config = UartConfig()
    uart16550 = APBUart16550BFM(dut, config)
    await uart16550.setup()
    receive = cocotb.start_soon(uart16550.uart.receive())

    # LSR reset should be 0x60
    await check_reg(uart16550, Reg.LSR, 0x60, 0xFF)
    # THR empty and THR Transmitter Empty should be 0 after writing to THR.
    await uart16550.write(0xAB)
    await check_reg(uart16550, Reg.LSR, 0x00, 0xFF)
    # THR empty should be 1 after a few cycle as the data is transferred into the shift register
    await check_reg(uart16550, Reg.LSR, 0x20, 0xFF)
    # Send another data and LSR THR empty should be 0 again.
    await uart16550.write(0xCD)
    await check_reg(uart16550, Reg.LSR, 0x00, 0xFF)

    # wait for the first data to be send
    data = await receive
    receive = cocotb.start_soon(uart16550.uart.receive())
    assert data == 0xAB
    # wait for some more time as the hardware has some inaccuracy on baud rate calculation
    await uart16550.uart.wait_half_stop()
    # LSR should be 0x20 as the THR should be loaded into the shift register
    await check_reg(uart16550, Reg.LSR, 0x20, 0xFF)

    # wait for the second data to be send
    data = await receive
    assert data == 0xCD
    # LSR should be 0x60
    # wait for some more time as the hardware has some inaccuracy on baud rate calculation
    await uart16550.uart.wait_half_stop()
    await check_reg(uart16550, Reg.LSR, 0x60, 0xFF)

@cocotb.test()
async def test_LSR_overrun(dut):
    config = UartConfig()
    uart16550 = APBUart16550BFM(dut, config)
    await uart16550.setup()
    # LSR reset should be 0x60
    await check_reg(uart16550, Reg.LSR, 0x60, 0xFF)

    # send 2 data from UART BFM and don't read anything.
    await uart16550.uart.send_multiple([0xAB, 0xCD])
    await uart16550.uart.wait_half_stop()

    # LSR reset should be 0x63
    await check_reg(uart16550, Reg.LSR, 0x63, 0xFF)

@cocotb.test()
@cocotb.parametrize(parity=["odd", "even", "mark", "space"])
async def test_LSR_parity(dut, parity):
    config = UartConfig(parity=parity)
    uart16550 = APBUart16550BFM(dut, config)
    await uart16550.setup()
    # LSR reset should be 0x60
    await check_reg(uart16550, Reg.LSR, 0x60, 0xFF)
    await uart16550.uart.send(0xAB,  insert_parity=True)
    await uart16550.uart.wait_half_stop()
    # LSR reset should be 0x65
    await check_reg(uart16550, Reg.LSR, 0x65, 0xFF)

@cocotb.test()
async def test_LSR_frame(dut):
    config = UartConfig()
    uart16550 = APBUart16550BFM(dut, config)
    await uart16550.setup()
    # LSR reset should be 0x60
    await check_reg(uart16550, Reg.LSR, 0x60, 0xFF)
    await uart16550.uart.send(0xAB,  insert_frame=True)
    await uart16550.uart.wait_half_stop()
    # LSR reset should be 0x65
    await check_reg(uart16550, Reg.LSR, 0x69, 0xFF)

@cocotb.test()
async def test_LSR_break(dut):
    config = UartConfig()
    uart16550 = APBUart16550BFM(dut, config)
    await uart16550.setup()
    # LSR reset should be 0x60
    await check_reg(uart16550, Reg.LSR, 0x60, 0xFF)
    await uart16550.uart.send(0xAB,  set_break=True)
    await uart16550.uart.wait_half_stop()
    # LSR reset should be 0x65
    await check_reg(uart16550, Reg.LSR, 0x79, 0xFF)
