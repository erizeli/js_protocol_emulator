"""Short counter instance reaches saturation without millions of clock edges."""
import cocotb
from model.assertions import Count, Balance, Event
from test_assertions_rtl import exercise


@cocotb.test()
async def lock_until_boundary(d):
    req, resp, end = Event("marker", 0), Event("byte"), Event("marker", 1)
    await exercise(d, [Balance(req, resp, end, True), Count(req, 7, end)],
                   [(0, 0, 0, 0)]*7 + [(0, 0, 1, 0), (0, 0, 0, 0),
                   (0, None, 1, 0), (0, 1, 0, 0), (0, None, 1, 0)], width=3)
