# -------------------------------------------------------------------
# Copyright 2025 by Heqing Huang (feipenghhq@gamil.com)
# -------------------------------------------------------------------
#
# Project: UART Controller
# Author: Heqing Huang
# Date Created: 11/26/2026
#
# -------------------------------------------------------------------
# Test the UART module correctness including:
# - Data width
# - Parity bit
# - Stop bit
# -------------------------------------------------------------------

import random
import sys
from pathlib import Path

COCOTB_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COCOTB_ROOT / "tb"))
sys.path.insert(0, str(COCOTB_ROOT / "bfm"))

import cocotb
from APBUart16550BFM import APBUart16550BFM
from UartConfig import UartConfig

#--------------------------------------
# Common function
#--------------------------------------

async def test_tx(dut, config):
    uart16550 = APBUart16550BFM(dut, config)
    await uart16550.setup()
    receive = cocotb.start_soon(uart16550.uart.receive())
    data = random.randint(0, 0xFF)
    data &= (1 << config.data_bits) - 1
    await uart16550.write(data)
    rdata = await receive
    if not config.break_enable:
        assert rdata == data

async def test_rx(dut, config):
    uart16550 = APBUart16550BFM(dut, config)
    await uart16550.setup()
    await uart16550.config_lcr()
    data = random.randint(0, 0xFF)
    data &= (1 << config.data_bits) - 1
    # Send from uart
    send = cocotb.start_soon(uart16550.uart.send(data))
    # Start read pulling
    read = cocotb.start_soon(uart16550.read())
    await send
    rdata = await read
    if not config.break_enable:
        assert rdata == data

# -------------------------------------
# Test all configuration
# -------------------------------------

CONFIGS = [
    *[cocotb.Param(UartConfig(data_bits=n), name=f"{n}-bits") for n in range(5, 9)],    # Data width
    *[cocotb.Param(UartConfig(parity=p), name=f"{p}-parity") for p in ("odd", "even", "mark", "space")],    # Parity bit
    cocotb.Param(UartConfig(stop_bits=2), name="2-stop"),                # Stop bit - 2 bits
    cocotb.Param(UartConfig(data_bits=5, stop_bits=2), name="1.5-stop"), # Stop bit - 1.5 bits
    cocotb.Param(UartConfig(break_enable=True), name="break")
]

@cocotb.test()
@cocotb.parametrize(config=CONFIGS)
async def test_transmit(dut, config):
    await test_tx(dut, config)

@cocotb.test()
@cocotb.parametrize(config=CONFIGS)
async def test_receive(dut, config):
    await test_rx(dut, config)

# -------------------------------------
# Test Random combination
# -------------------------------------

DATA_BITS = (5, 6, 7, 8)
PARITY_BITS = ("none", "odd", "even", "mark", "space")
STOP_BITS = (1, 2)

def random_config():
    return UartConfig(data_bits=random.choice(DATA_BITS),
                      stop_bits=random.choice(STOP_BITS),
                      parity=random.choice(PARITY_BITS))

CONFIGS_RANDOM = [random_config() for _ in range(10)]

@cocotb.test()
@cocotb.parametrize(config=CONFIGS_RANDOM)
async def test_transmit_random(dut, config):
    await test_tx(dut, config)

@cocotb.test()
@cocotb.parametrize(config=CONFIGS_RANDOM)
async def test_receive_random(dut, config):
    await test_rx(dut, config)
