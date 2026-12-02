# -------------------------------------------------------------------
# Copyright 2025 by Heqing Huang (feipenghhq@gamil.com)
# -------------------------------------------------------------------
#
# Project: UART Controller
# Author: Heqing Huang
# Date Created: 06/26/2025
#
# -------------------------------------------------------------------
# UART BFM: Act as a UART Host device
# -------------------------------------------------------------------

from cocotb.triggers import FallingEdge, ReadWrite, RisingEdge, Timer


class UartBFM:

    def __init__(self, baud=115200, word=3, stop=0, parity=0, even_parity=0, stick_parity=0, break_enable=False, info=False):
        self.baud = baud
        self.stop = stop
        self.parity = parity
        self.even_parity = even_parity
        self.stick_parity = stick_parity
        self.break_enable = break_enable
        self.info = info

        # time interval for each uart transfer bit (in ns)
        self.interval = round(1e9 / baud)

        # data count
        self.data_cnt = 5 + word

        # stop count
        self.stop_cnt = 1 + stop
        if word == 0 and stop == 1:
            self.stop_cnt = 1.5

    def connect(self, clk, txd, rxd):
        """
        Connect the Uart signal to RTL
        """
        self.clk = clk
        self.txd = txd
        self.rxd = rxd

    async def _send_break(self):
        """
        Send a break
        """
        if self.info:
            self.txd._log.info("[UART BFM] Start sending break")

        await ReadWrite()
        self.rxd.value = 0
        total_cycle = 1 + self.data_cnt + self.parity + self.stop_cnt
        await Timer(self.interval * total_cycle, unit="ns")

    async def send(self, data, set_break=False, insert_parity=False, insert_frame=False):
        """
        Send a data through Uart
        """

        if set_break:
            await self._send_break()
            return

        data &= (1 << self.data_cnt) - 1 # Mask the data with corresponding width
        parity = (data.bit_count() & 1) ^ (1 - self.even_parity)

        timer_one_baud = Timer(self.interval, unit="ns")
        read_write = ReadWrite()
        if self.info:
            self.txd._log.info(f"[UART BFM] Start sending byte {hex(data)}")

        # start condition
        await read_write
        self.rxd.value = 0
        await timer_one_baud

        # send data, lsb is send first
        for _ in range(self.data_cnt):
            self.rxd.value = data & 0x1
            data = data >> 1
            await timer_one_baud

        # send parity
        if self.parity:
            if self.stick_parity:
                self.rxd.value = (1 - self.even_parity) ^ insert_parity
            else:
                self.rxd.value = parity ^ insert_parity
            await timer_one_baud

        # send stop
        self.rxd.value = 1 ^ insert_frame
        await Timer(self.interval * self.stop_cnt, unit="ns")

        if self.info:
            self.txd._log.info("[UART BFM] Complete sending byte")

    async def receive(self, data_list=None, expect_break = False, debug_data=False):
        """
        Receive a byte through Uart
        """
        timer_one_baud = Timer(self.interval, unit="ns")

        data = 0
        parity_bit = 0
        stop_bit = 0

        # wait for start condition
        await FallingEdge(self.txd)
        if self.info:
            self.rxd._log.info("[UartBFM] Start receiving data")
        # sample the start bit at the middle of the bit
        await Timer(self.interval/2, unit='ns')
        if int(self.txd.value) == 1:
            assert False, "Start condition failed. TXD goes low but when sampled at middle, it becomes high"

        # Receive the data, lsb is received first
        for _ in range(self.data_cnt):
            await timer_one_baud
            bit = int(self.txd.value)
            data = data | (bit << _)
            if debug_data:
                self.txd._log.info(f"[UartBFM] Received bit {_}: {bit}")

        # receive parity
        parity_bit = 0
        if self.parity:
            await timer_one_baud
            parity_bit = int(self.txd.value)
            # Calculate expected parity
            expected_parity = (
                1 - self.even_parity if self.stick_parity
                else (data.bit_count() & 1) ^ (1 - self.even_parity)
            )

        # Receive stop condition
        await timer_one_baud
        stop_bit = int(self.txd.value)  # Check the stop bit
        if (self.stop_cnt > 1):
            await Timer(self.interval * (self.stop_cnt - 1), unit='ns')

        # Check all the error in the end
        skip_check = False
        if data == 0 and parity_bit == 0 and stop_bit == 0:
            if self.break_enable:
                self.rxd._log.info("[UartBFM] Break detected and expected")
                skip_check = True
            else:
                raise ValueError("Break Detected")
        if not skip_check:
            if self.parity and parity_bit != expected_parity:
                raise ValueError("Parity Error")
            if stop_bit == 0:
                raise ValueError("Frame Error")

        if self.info:
            self.rxd._log.info(f"[UartBFM] Finished receiving data: {hex(data)}")
        if data_list != None:
            data_list.append(data)
        return data

    async def wait_half_stop(self):
        """
        The stop bit stops at the middle.
        So use this helper function to pass the last half stop bit before checking any register values
        """
        await Timer(self.interval/2, unit='ns')

    async def loopback(self, dut):
        """
        Loop back the Uart TX to RX
        """
        while True:
            await RisingEdge(dut.clk)
            self.rxd.value = self.txd.value

    async def receive_multiple(self, num):
        data = []
        for i in range(num):
            data.append(await self.receive())
        return data

    async def send_multiple(self, data):
        for d in data:
            await self.send(d)
