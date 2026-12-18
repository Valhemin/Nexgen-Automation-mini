import asyncio
import signal


def run_cli(coroutine):
    """Cancel just the application task and let its finally blocks run."""
    async def run():
        loop = asyncio.get_running_loop()
        task = asyncio.current_task()
        previous = {}

        def stop(signum, frame):
            if not task.cancelling():
                loop.call_soon_threadsafe(task.cancel)

        try:
            for signum in (signal.SIGINT, signal.SIGTERM):
                previous[signum] = signal.signal(signum, stop)
            await coroutine
        finally:
            for signum, handler in previous.items():
                signal.signal(signum, handler)

    try:
        asyncio.run(run())
    except (KeyboardInterrupt, asyncio.CancelledError):
        raise SystemExit(130) from None
