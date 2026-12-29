"""PUT THE UNIT BACK TO NORMAL after a test was stopped halfway: bass line off, grain effect off, all notes off, volumes 100, pan middle.   python fx_lab/quiet.py"""
import sys, asyncio, websockets; sys.path[:0] = ['tools', 'fx_lab']; import unit_link as U
async def main():
    async with websockets.connect(U.WS(), ping_interval=None) as ws:
        await ws.send('bstop'); await ws.send('grain off'); await asyncio.sleep(.3)
        for p in range(8):
            for c, v in ((120, 0), (123, 0), (1, 0), (10, 64), (7, 100)): await ws.send(bytes([0xB0 | p, c, v])); await asyncio.sleep(.01)
        await asyncio.sleep(.5)
asyncio.run(main()); print('bass line stopped, notes off, volumes 100')
